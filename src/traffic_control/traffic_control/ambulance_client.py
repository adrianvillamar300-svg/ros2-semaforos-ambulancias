import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from traffic_interfaces.action import EmergencyPriority


class AmbulanceClient(Node):
    """Simula una ambulancia ECU 911 que recorre el corredor pidiendo prioridad."""

    def __init__(self):
        super().__init__('ambulance_client')
        self.declare_parameter('route', ['INT_1', 'INT_2', 'INT_3'])
        self.declare_parameter('direction', 'NORTE-SUR')
        self.declare_parameter('duration', 15)
        self.declare_parameter('travel_delay', 5.0)

        self.route = list(self.get_parameter('route').value)
        self.direction = self.get_parameter('direction').value
        self.duration = self.get_parameter('duration').value
        delay = self.get_parameter('travel_delay').value

        self.action_clients = {
            iid: ActionClient(self, EmergencyPriority, f'/{iid}/emergency_priority')
            for iid in self.route}
        self.idx = 0
        self.finished = 0
        self.timer = self.create_timer(delay, self.send_next)
        self._first = self.create_timer(1.0, self.first_call)
        self.get_logger().info(
            f'Ambulancia en ruta: {" -> ".join(self.route)} ({self.direction})')

    def first_call(self):
        # Primera solicitud 1 s despues de iniciar, una sola vez
        self.destroy_timer(self._first)
        self.send_next()

    def send_next(self):
        if self.idx >= len(self.route):
            self.timer.cancel()
            return
        iid = self.route[self.idx]
        self.idx += 1
        client = self.action_clients[iid]
        if not client.wait_for_server(timeout_sec=5.0):
            self.get_logger().error(f'Servidor de {iid} no disponible')
            self.finished += 1
            return

        goal = EmergencyPriority.Goal()
        goal.intersection_id = iid
        goal.direction = self.direction
        goal.duration_sec = self.duration
        self.get_logger().info(f'Solicitando prioridad en {iid}...')
        client.send_goal_async(
            goal, feedback_callback=lambda fb, i=iid: self.on_feedback(i, fb)
        ).add_done_callback(lambda f, i=iid: self.on_goal_response(f, i))

    def on_goal_response(self, future, iid):
        handle = future.result()
        if not handle.accepted:
            self.get_logger().warn(f'{iid} rechazo la solicitud')
            self.finished += 1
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
        self.finished += 1


def main(args=None):
    rclpy.init(args=args)
    node = AmbulanceClient()
    try:
        while rclpy.ok() and node.finished < len(node.route):
            rclpy.spin_once(node, timeout_sec=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
