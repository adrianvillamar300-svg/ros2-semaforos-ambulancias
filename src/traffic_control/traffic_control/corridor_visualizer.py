import signal
import sys
import threading

import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.utilities import remove_ros_args
from std_msgs.msg import String
from traffic_interfaces.action import EmergencyPriority
from traffic_interfaces.msg import LightState, VehicleCount

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication

from traffic_control.city_scene import CityScene


class VisualizerNode(Node):
    """Se suscribe a los topicos del sistema y alimenta la escena 3D."""

    def __init__(self, scene):
        super().__init__('corridor_visualizer')
        self.declare_parameter('ambulance_speed', 10.0)
        self.declare_parameter('theme', 'night')
        scene.amb_speed = float(self.get_parameter('ambulance_speed').value)
        scene.theme = self.get_parameter('theme').value
        self.scene = scene
        self.ids = ['INT_1', 'INT_2', 'INT_3']

        self.create_subscription(VehicleCount, 'vehicle_count', self.on_count, 10)
        for i, iid in enumerate(self.ids):
            self.create_subscription(
                LightState, f'/{iid}/light_state',
                lambda m, i=i: scene.set_light(
                    i, m.main_state, m.cross_state, m.phase_remaining,
                    m.cycle_time, m.emergency, m.main_green, m.cross_green), 10)
            self.create_subscription(
                String, f'/{iid}/priority_override',
                lambda m, i=i: scene.set_override(i, m.data), 10)
            self.create_subscription(
                EmergencyPriority.Impl.FeedbackMessage,
                f'/{iid}/emergency_priority/_action/feedback',
                lambda m, i=i: scene.set_prio_remaining(
                    i, m.feedback.remaining_time), 10)
        self.get_logger().info('Visualizador 3D iniciado')

    def on_count(self, msg):
        if msg.intersection_id in self.ids:
            self.scene.set_count(self.ids.index(msg.intersection_id),
                                 msg.vehicle_count, msg.congestion_level,
                                 msg.main_count, msg.main_level,
                                 msg.cross_count, msg.cross_level)


def main(args=None):
    rclpy.init(args=args)
    app = QApplication(remove_ros_args(sys.argv))
    scene = CityScene()
    node = VisualizerNode(scene)
    scene.resize(1280, 760)
    scene.show()

    executor = SingleThreadedExecutor()
    executor.add_node(node)
    threading.Thread(target=executor.spin, daemon=True).start()

    signal.signal(signal.SIGINT, lambda *a: app.quit())
    keepalive = QTimer()
    keepalive.start(200)
    keepalive.timeout.connect(lambda: None)

    code = app.exec_()
    executor.shutdown()
    node.destroy_node()
    rclpy.try_shutdown()
    sys.exit(code)


if __name__ == '__main__':
    main()
