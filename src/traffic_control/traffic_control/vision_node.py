import random

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import SetParametersResult
from traffic_interfaces.msg import VehicleCount


class VisionNode(Node):
    """Simula la camara de una interseccion y publica el conteo vehicular."""

    def __init__(self):
        super().__init__('vision_node')
        self.declare_parameter('intersection_id', 'INT_1')
        self.declare_parameter('medium_threshold', 10)
        self.declare_parameter('high_threshold', 25)
        self.declare_parameter('max_vehicles', 40)
        self.declare_parameter('publish_rate', 1.0)

        self.intersection_id = self.get_parameter('intersection_id').value
        self.medium = self.get_parameter('medium_threshold').value
        self.high = self.get_parameter('high_threshold').value
        self.max_vehicles = self.get_parameter('max_vehicles').value
        rate = self.get_parameter('publish_rate').value

        self.count = random.randint(0, 15)
        self.pub = self.create_publisher(VehicleCount, 'vehicle_count', 10)
        self.timer = self.create_timer(1.0 / rate, self.publish_count)
        self.add_on_set_parameters_callback(self.on_param_change)

        self.get_logger().info(
            f'[{self.intersection_id}] Vision iniciada. '
            f'Umbrales: media>={self.medium}, alta>={self.high}')

    def on_param_change(self, params):
        """Permite cambiar los umbrales en ejecucion, validando que sean coherentes."""
        new = {p.name: p.value for p in params}
        medium = new.get('medium_threshold', self.medium)
        high = new.get('high_threshold', self.high)
        if medium >= high:
            return SetParametersResult(
                successful=False,
                reason='medium_threshold debe ser menor que high_threshold')
        self.medium = medium
        self.high = high
        self.get_logger().warn(
            f'[{self.intersection_id}] Umbrales actualizados: '
            f'media>={self.medium}, alta>={self.high}')
        return SetParametersResult(successful=True)

    def classify(self, count):
        if count >= self.high:
            return 'ALTA'
        if count >= self.medium:
            return 'MEDIA'
        return 'BAJA'

    def publish_count(self):
        # Caminata aleatoria con tendencia al valor medio (trafico realista)
        target = self.max_vehicles / 2
        drift = 0.15 * (target - self.count)
        self.count += int(round(drift + random.randint(-6, 6)))
        self.count = max(0, min(self.max_vehicles, self.count))

        msg = VehicleCount()
        msg.intersection_id = self.intersection_id
        msg.vehicle_count = self.count
        msg.congestion_level = self.classify(self.count)
        self.pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = VisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
