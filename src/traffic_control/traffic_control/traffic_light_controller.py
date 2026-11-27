import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from traffic_interfaces.msg import LightState, VehicleCount
from traffic_interfaces.srv import NegotiateCycle

PHASES = ['MAIN_GREEN', 'MAIN_YELLOW', 'ALL_RED_A',
          'CROSS_GREEN', 'CROSS_YELLOW', 'ALL_RED_B']
STATES = {                     # (avenida, calle) en cada fase
    'MAIN_GREEN': ('GREEN', 'RED'), 'MAIN_YELLOW': ('YELLOW', 'RED'),
    'ALL_RED_A': ('RED', 'RED'), 'CROSS_GREEN': ('RED', 'GREEN'),
    'CROSS_YELLOW': ('RED', 'YELLOW'), 'ALL_RED_B': ('RED', 'RED'),
}
FIXED = {'MAIN_YELLOW': 3.0, 'ALL_RED_A': 1.0, 'CROSS_YELLOW': 3.0, 'ALL_RED_B': 1.0}
LOST = 8.0                      # tiempo perdido por ciclo (amarillos + todo rojo)
WEIGHT = {'BAJA': 1, 'MEDIA': 2, 'ALTA': 4}


class TrafficLightController(Node):
    """Semaforo inteligente: reparte el verde segun la demanda de cada acceso,
    corta el verde si su acceso queda libre y negocia el ciclo con la vecina."""

    def __init__(self):
        super().__init__('traffic_light_controller')
        self.declare_parameter('intersection_id', 'INT_1')
        self.declare_parameter('neighbor_id', '')
        self.declare_parameter('max_cycle_diff', 20)
        self.declare_parameter('negotiation_period', 8.0)
        self.declare_parameter('min_green', 8)
        self.declare_parameter('max_green', 45)
        self.declare_parameter('gap_out', True)

        self.intersection_id = self.get_parameter('intersection_id').value
        self.neighbor_id = self.get_parameter('neighbor_id').value
        self.max_diff = self.get_parameter('max_cycle_diff').value
        period = self.get_parameter('negotiation_period').value

        self.main_n = self.cross_n = 0
        self.main_lv = self.cross_lv = 'MEDIA'
        self.agreed_cycle = None
        self.agreed_stamp = 0.0
        self.pending = False
        self.override = ''
        self.gm = self.gc = 20.0
        self.phase = 0
        self.phase_left = 0.0
        self.phase_elapsed = 0.0
        self.last = time.monotonic()
        self.enter_phase(0)

        self.create_subscription(VehicleCount, 'vehicle_count', self.on_count, 10)
        self.create_subscription(
            String, f'/{self.intersection_id}/priority_override', self.on_override, 10)
        self.light_pub = self.create_publisher(
            LightState, f'/{self.intersection_id}/light_state', 10)
        self.create_timer(0.1, self.tick)

        self.srv = self.create_service(
            NegotiateCycle, f'/{self.intersection_id}/negotiate_cycle',
            self.handle_negotiation)
        if self.neighbor_id:
            self.client = self.create_client(
                NegotiateCycle, f'/{self.neighbor_id}/negotiate_cycle')
            self.create_timer(period, self.propose_cycle)
        self.get_logger().info(
            f'[{self.intersection_id}] Controlador iniciado '
            f'(vecina: {self.neighbor_id or "ninguna"})')

    # ---------- reparto del verde segun la demanda ----------
    @property
    def cycle_time(self):
        """Ciclo que este semaforo quiere segun la demanda de sus dos accesos."""
        s = WEIGHT[self.main_lv] + WEIGHT[self.cross_lv]
        return int(max(40, min(90, 30 + 6 * s)))

    def effective_cycle(self):
        if self.agreed_cycle is not None and time.monotonic() - self.agreed_stamp < 25.0:
            return self.agreed_cycle
        return self.cycle_time

    def green_for(self, which):
        wm, wc = WEIGHT[self.main_lv], WEIGHT[self.cross_lv]
        w = wm if which == 'main' else wc
        g = (self.effective_cycle() - LOST) * w / (wm + wc)
        lo = self.get_parameter('min_green').value
        hi = self.get_parameter('max_green').value
        return float(max(lo, min(hi, g)))

    # ---------- maquina de fases ----------
    def enter_phase(self, idx):
        self.phase = idx
        self.phase_elapsed = 0.0
        name = PHASES[idx]
        if name == 'MAIN_GREEN':
            self.gm, self.gc = self.green_for('main'), self.green_for('cross')
            self.phase_left = self.gm
            self.get_logger().info(
                f'[{self.intersection_id}] Ciclo {self.effective_cycle()} s | '
                f'avenida {self.main_n} veh ({self.main_lv}) -> verde {int(self.gm)} s | '
                f'calle {self.cross_n} veh ({self.cross_lv}) -> verde {int(self.gc)} s')
        elif name == 'CROSS_GREEN':
            self.gc = self.green_for('cross')
            self.phase_left = self.gc
        else:
            self.phase_left = FIXED[name]

    def tick(self):
        now = time.monotonic()
        dt = now - self.last
        self.last = now
        msg = LightState()
        msg.intersection_id = self.intersection_id
        msg.cycle_time = int(self.effective_cycle())
        msg.main_green, msg.cross_green = int(self.gm), int(self.gc)

        if self.override:
            cross_first = self.override.upper().startswith(('ESTE', 'OESTE'))
            msg.main_state = 'RED' if cross_first else 'GREEN'
            msg.cross_state = 'GREEN' if cross_first else 'RED'
            msg.phase_remaining = 0.0
            msg.emergency = True
        else:
            self.phase_left -= dt
            self.phase_elapsed += dt
            name = PHASES[self.phase]
            if self.get_parameter('gap_out').value and name in ('MAIN_GREEN', 'CROSS_GREEN') \
                    and self.phase_elapsed >= self.get_parameter('min_green').value:
                mine, other = ((self.main_n, self.cross_n) if name == 'MAIN_GREEN'
                               else (self.cross_n, self.main_n))
                if mine <= 1 and other >= 4:
                    self.get_logger().info(
                        f'[{self.intersection_id}] Acceso libre: se corta el verde y se '
                        f'cede el paso a la otra via ({other} veh esperando)')
                    self.phase_left = 0.0
            while self.phase_left <= 0.0:
                carry = self.phase_left
                self.enter_phase((self.phase + 1) % len(PHASES))
                self.phase_left += carry
            msg.main_state, msg.cross_state = STATES[PHASES[self.phase]]
            msg.phase_remaining = float(self.phase_left)
            msg.emergency = False
        self.light_pub.publish(msg)

    # ---------- topicos ----------
    def on_count(self, msg):
        if msg.intersection_id != self.intersection_id:
            return
        self.main_n, self.cross_n = msg.main_count, msg.cross_count
        self.main_lv, self.cross_lv = msg.main_level, msg.cross_level

    def on_override(self, msg):
        was = bool(self.override)
        self.override = msg.data
        if self.override:
            self.get_logger().error(
                f'[{self.intersection_id}] EMERGENCIA: via {self.override} forzada a VERDE')
        elif was:
            self.enter_phase(PHASES.index('ALL_RED_B'))
            self.get_logger().info(
                f'[{self.intersection_id}] Emergencia finalizada, se retoma la operacion normal')

    # ---------- servicio (servidor) ----------
    def handle_negotiation(self, request, response):
        self.max_diff = self.get_parameter('max_cycle_diff').value
        own = self.cycle_time
        diff = abs(request.proposed_cycle_time - own)
        agreed = (request.proposed_cycle_time + own) // 2
        response.agreed_cycle_time = agreed
        if diff <= self.max_diff:
            response.accepted = True
            response.message = f'{self.intersection_id} acepta (dif={diff}s)'
            self.agreed_cycle, self.agreed_stamp = agreed, time.monotonic()
        else:
            response.accepted = False
            response.message = (f'{self.intersection_id} rechaza: dif={diff}s '
                                f'> max {self.max_diff}s. Contraoferta {agreed}s')
        self.get_logger().info(
            f'[{self.intersection_id}] Propuesta de {request.requester_id}: '
            f'{request.proposed_cycle_time}s vs propio {own}s -> {response.message}')
        return response

    # ---------- servicio (cliente) ----------
    def propose_cycle(self):
        if self.pending:
            return
        if not self.client.service_is_ready():
            self.get_logger().warn(
                f'[{self.intersection_id}] Servicio de {self.neighbor_id} no disponible')
            return
        req = NegotiateCycle.Request()
        req.requester_id = self.intersection_id
        req.proposed_cycle_time = self.cycle_time
        self.pending = True
        self.get_logger().info(
            f'[{self.intersection_id}] Proponiendo ciclo {req.proposed_cycle_time}s '
            f'a {self.neighbor_id}')
        self.client.call_async(req).add_done_callback(self.on_response)

    def on_response(self, future):
        self.pending = False
        res = future.result()
        if res.accepted:
            self.agreed_cycle, self.agreed_stamp = res.agreed_cycle_time, time.monotonic()
            self.get_logger().info(
                f'[{self.intersection_id}] ACORDADO ciclo coordinado = '
                f'{res.agreed_cycle_time}s ({res.message})')
        else:
            self.get_logger().warn(f'[{self.intersection_id}] RECHAZADO: {res.message}')


def main(args=None):
    rclpy.init(args=args)
    node = TrafficLightController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
