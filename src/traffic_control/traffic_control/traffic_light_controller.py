import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from traffic_interfaces.msg import VehicleCount
from traffic_interfaces.srv import NegotiateCycle


class TrafficLightController(Node):
    """Controla el semaforo y negocia el ciclo con la interseccion vecina."""

    GREEN_TIMES = {'BAJA': 15, 'MEDIA': 25, 'ALTA': 40}
    FIXED_TIME = 20  # rojo + amarillo fijos (s)

    def __init__(self):
        super().__init__('traffic_light_controller')
        self.declare_parameter('intersection_id', 'INT_1')
        self.declare_parameter('neighbor_id', '')
        self.declare_parameter('max_cycle_diff', 20)
        self.declare_parameter('negotiation_period', 8.0)

        self.intersection_id = self.get_parameter('intersection_id').value
        self.neighbor_id = self.get_parameter('neighbor_id').value
        self.max_diff = self.get_parameter('max_cycle_diff').value
        period = self.get_parameter('negotiation_period').value

        self.level = 'BAJA'
        self.green_time = self.GREEN_TIMES[self.level]
        self.agreed_cycle = None
        self.pending = False
        self.override = ''

        # Topico: prioridad de emergencia
        self.create_subscription(
            String, f'/{self.intersection_id}/priority_override',
            self.on_override, 10)

        # Topico: conteos de la camara
        self.sub = self.create_subscription(
            VehicleCount, 'vehicle_count', self.on_count, 10)

        # Servicio: atiende propuestas de ciclo de las vecinas
        self.srv = self.create_service(
            NegotiateCycle, f'/{self.intersection_id}/negotiate_cycle',
            self.handle_negotiation)

        # Cliente: propone ciclo a la vecina aguas abajo
        if self.neighbor_id:
            self.client = self.create_client(
                NegotiateCycle, f'/{self.neighbor_id}/negotiate_cycle')
            self.timer = self.create_timer(period, self.propose_cycle)

        self.get_logger().info(
            f'[{self.intersection_id}] Controlador iniciado '
            f'(vecina: {self.neighbor_id or "ninguna"})')

    @property
    def cycle_time(self):
        return self.green_time + self.FIXED_TIME

    def on_count(self, msg):
        if msg.intersection_id != self.intersection_id:
            return
        if self.override:
            return  # prioridad de emergencia activa
        self.green_time = self.GREEN_TIMES[msg.congestion_level]
        # Solo se imprime cuando cambia la congestion (menos ruido en consola)
        if msg.congestion_level != self.level:
            self.level = msg.congestion_level
            self.get_logger().info(
                f'[{self.intersection_id}] {msg.vehicle_count} vehiculos | '
                f'congestion {self.level} -> verde {self.green_time} s')

    def on_override(self, msg):
        self.override = msg.data
        if self.override:
            self.get_logger().error(
                f'[{self.intersection_id}] EMERGENCIA: via {self.override} '
                f'forzada a VERDE')
        else:
            self.level = ''
            self.get_logger().info(
                f'[{self.intersection_id}] Emergencia finalizada, '
                f'se retoma la operacion normal')

    # ---------- Servicio (lado servidor) ----------
    def handle_negotiation(self, request, response):
        self.max_diff = self.get_parameter('max_cycle_diff').value
        own = self.cycle_time
        diff = abs(request.proposed_cycle_time - own)
        agreed = (request.proposed_cycle_time + own) // 2

        response.agreed_cycle_time = agreed
        if diff <= self.max_diff:
            response.accepted = True
            response.message = f'{self.intersection_id} acepta (dif={diff}s)'
            self.agreed_cycle = agreed
        else:
            response.accepted = False
            response.message = (f'{self.intersection_id} rechaza: dif={diff}s '
                                f'> max {self.max_diff}s. Contraoferta {agreed}s')
        self.get_logger().info(
            f'[{self.intersection_id}] Propuesta de {request.requester_id}: '
            f'{request.proposed_cycle_time}s vs propio {own}s -> {response.message}')
        return response

    # ---------- Servicio (lado cliente) ----------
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
            self.agreed_cycle = res.agreed_cycle_time
            self.get_logger().info(
                f'[{self.intersection_id}] ACORDADO ciclo coordinado = '
                f'{res.agreed_cycle_time}s ({res.message})')
        else:
            self.get_logger().warn(
                f'[{self.intersection_id}] RECHAZADO: {res.message}')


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
