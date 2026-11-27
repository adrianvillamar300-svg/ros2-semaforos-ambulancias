import time

import rclpy
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String
from traffic_interfaces.action import EmergencyPriority


class EmergencyActionServer(Node):
    """Fuerza la apertura de la via principal y reporta el tiempo restante."""

    def __init__(self):
        super().__init__('emergency_action_server')
        self.declare_parameter('intersection_id', 'INT_1')
        self.declare_parameter('max_duration', 60)

        self.intersection_id = self.get_parameter('intersection_id').value
        self.active = False

        self.override_pub = self.create_publisher(
            String, f'/{self.intersection_id}/priority_override', 10)

        self._server = ActionServer(
            self, EmergencyPriority,
            f'/{self.intersection_id}/emergency_priority',
            execute_callback=self.execute,
            goal_callback=self.on_goal,
            cancel_callback=self.on_cancel,
            callback_group=ReentrantCallbackGroup())

        self.get_logger().info(
            f'[{self.intersection_id}] Servidor de prioridad de emergencia listo')

    def on_goal(self, goal_request):
        max_duration = self.get_parameter('max_duration').value
        if self.active:
            self.get_logger().warn(
                f'[{self.intersection_id}] Goal rechazado: ya hay una prioridad activa')
            return GoalResponse.REJECT
        if goal_request.duration_sec == 0 or goal_request.duration_sec > max_duration:
            self.get_logger().warn(
                f'[{self.intersection_id}] Goal rechazado: duracion '
                f'{goal_request.duration_sec}s fuera de rango (1-{max_duration})')
            return GoalResponse.REJECT
        self.get_logger().info(
            f'[{self.intersection_id}] Goal aceptado: via {goal_request.direction} '
            f'por {goal_request.duration_sec}s')
        return GoalResponse.ACCEPT

    def on_cancel(self, goal_handle):
        self.get_logger().warn(f'[{self.intersection_id}] Solicitud de cancelacion')
        return CancelResponse.ACCEPT

    def execute(self, goal_handle):
        self.active = True
        goal = goal_handle.request
        self.override_pub.publish(String(data=goal.direction))

        feedback = EmergencyPriority.Feedback()
        for remaining in range(goal.duration_sec, 0, -1):
            if goal_handle.is_cancel_requested:
                self.override_pub.publish(String(data=''))
                self.active = False
                goal_handle.canceled()
                return EmergencyPriority.Result(
                    success=False,
                    message=f'{self.intersection_id}: prioridad cancelada')
            feedback.remaining_time = remaining
            feedback.status = f'Via {goal.direction} en VERDE forzado'
            goal_handle.publish_feedback(feedback)
            time.sleep(1.0)

        self.override_pub.publish(String(data=''))
        self.active = False
        goal_handle.succeed()
        return EmergencyPriority.Result(
            success=True,
            message=f'{self.intersection_id}: ambulancia atendida')


def main(args=None):
    rclpy.init(args=args)
    node = EmergencyActionServer()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
