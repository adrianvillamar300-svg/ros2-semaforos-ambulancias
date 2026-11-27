import random
import time

import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from traffic_interfaces.action import EmergencyPriority

IDS = ['INT_1', 'INT_2', 'INT_3']
MAIN_DIRS = ('NORTE-SUR', 'SUR-NORTE')       # recorre la avenida principal
CROSS_DIRS = ('ESTE-OESTE', 'OESTE-ESTE')    # cruza por una calle transversal


class AmbulanceClient(Node):
    """
    Ambulancia ECU 911: pide prioridad a las intersecciones de su ruta.

    Parametros: direction, route, duration, travel_delay, repeat, random, demo, period.
    """

    def __init__(self):
        super().__init__('ambulance_client')
        self.declare_parameter('direction', 'NORTE-SUR')
        self.declare_parameter('route', ['AUTO'])
        self.declare_parameter('duration', 15)
        self.declare_parameter('travel_delay', 5.0)
        self.declare_parameter('repeat', False)
        self.declare_parameter('random', False)
        self.declare_parameter('demo', False)
        self.declare_parameter('period', 12.0)

        self.action_clients = {
            i: ActionClient(self, EmergencyPriority, f'/{i}/emergency_priority')
            for i in IDS}
        self.trip = None
        self.finished_all = False
        self.next_trip_at = time.monotonic() + 1.0
        self.create_timer(0.25, self.loop)

    # ---------- planificacion de viajes ----------
    def begin_trip(self):
        demo = self.get_parameter('demo').value
        rnd = demo or self.get_parameter('random').value
        direction = self.get_parameter('direction').value
        route = list(self.get_parameter('route').value)
        if rnd:
            direction = random.choice(MAIN_DIRS + CROSS_DIRS)
            route = ['AUTO']
        if route == ['AUTO']:
            if direction == 'NORTE-SUR':
                route = IDS[:]
            elif direction == 'SUR-NORTE':
                route = IDS[::-1]
            else:
                route = [random.choice(IDS) if rnd else 'INT_2']
        self.trip = {'route': route, 'direction': direction, 'idx': 0,
                     'next_send': 0.0, 'finished': 0}
        via = 'avenida principal' if direction in MAIN_DIRS else 'calle transversal'
        self.get_logger().info(
            f'Ambulancia en ruta por {via} ({direction}): {" -> ".join(route)}')

    def loop(self):
        now = time.monotonic()
        t = self.trip
        if t is None:
            if now >= self.next_trip_at:
                self.begin_trip()
            return
        if t['idx'] < len(t['route']) and now >= t['next_send']:
            self.send_goal(t['route'][t['idx']], t['direction'])
            t['idx'] += 1
            t['next_send'] = now + self.get_parameter('travel_delay').value
        if t['finished'] >= len(t['route']):
            self.trip = None
            if self.get_parameter('repeat').value or self.get_parameter('demo').value:
                self.next_trip_at = now + self.get_parameter('period').value
            else:
                self.finished_all = True

    # ---------- accion ----------
    def send_goal(self, iid, direction):
        client = self.action_clients[iid]
        if not client.server_is_ready():
            self.get_logger().error(f'Servidor de {iid} no disponible')
            self.trip['finished'] += 1
            return
        goal = EmergencyPriority.Goal()
        goal.intersection_id = iid
        goal.direction = direction
        goal.duration_sec = int(self.get_parameter('duration').value)
        self.get_logger().info(f'Solicitando prioridad en {iid}...')
        client.send_goal_async(
            goal, feedback_callback=lambda fb, i=iid: self.on_feedback(i, fb)
        ).add_done_callback(lambda f, i=iid: self.on_goal_response(f, i))

    def on_goal_response(self, future, iid):
        handle = future.result()
        if not handle.accepted:
            self.get_logger().warn(f'{iid} rechazo la solicitud')
            self.trip['finished'] += 1
            return
        handle.get_result_async().add_done_callback(
            lambda f, i=iid: self.on_result(f, i))

    def on_feedback(self, iid, feedback_msg):
        fb = feedback_msg.feedback
        self.get_logger().info(
            f'[{iid}] Prioridad restante: {fb.remaining_time:2d} s | {fb.status}')

    def on_result(self, future, iid):
        res = future.result().result
        self.get_logger().info(f'[{iid}] RESULTADO: {res.message}')
        if self.trip is not None:
            self.trip['finished'] += 1


def main(args=None):
    rclpy.init(args=args)
    node = AmbulanceClient()
    try:
        while rclpy.ok() and not node.finished_all:
            rclpy.spin_once(node, timeout_sec=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
