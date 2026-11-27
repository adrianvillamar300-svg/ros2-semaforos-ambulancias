import random
import time

from rcl_interfaces.msg import SetParametersResult
import rclpy
from rclpy.node import Node
from traffic_interfaces.msg import VehicleCount

RANK = {'BAJA': 0, 'MEDIA': 1, 'ALTA': 2}


class VisionNode(Node):
    """
    Simula la camara de una interseccion.

    Cuenta vehiculos en cada acceso (avenida y calle transversal) y publica
    el conteo con su nivel.
    """

    TARGETS = [3, 8, 14, 24]    # demanda tipica: libre, baja, media, alta

    def __init__(self):
        super().__init__('vision_node')
        self.declare_parameter('intersection_id', 'INT_1')
        self.declare_parameter('medium_threshold', 10)
        self.declare_parameter('high_threshold', 20)
        self.declare_parameter('max_vehicles', 30)
        self.declare_parameter('publish_rate', 1.0)

        self.intersection_id = self.get_parameter('intersection_id').value
        self.medium = self.get_parameter('medium_threshold').value
        self.high = self.get_parameter('high_threshold').value
        self.max_vehicles = self.get_parameter('max_vehicles').value
        rate = self.get_parameter('publish_rate').value

        now = time.monotonic()
        self.count = {'main': random.randint(3, 15), 'cross': random.randint(3, 15)}
        self.target = {'main': random.choice(self.TARGETS), 'cross': random.choice(self.TARGETS)}
        self.change_at = {'main': now + random.uniform(8, 20),
                          'cross': now + random.uniform(8, 20)}

        self.pub = self.create_publisher(VehicleCount, 'vehicle_count', 10)
        self.create_timer(1.0 / rate, self.publish_count)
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
        self.medium, self.high = medium, high
        self.get_logger().warn(
            f'[{self.intersection_id}] Umbrales actualizados: '
            f'media>={self.medium}, alta>={self.high}')
        return SetParametersResult(successful=True)

    def classify(self, n):
        if n >= self.high:
            return 'ALTA'
        if n >= self.medium:
            return 'MEDIA'
        return 'BAJA'

    def walk(self, key, now):
        """El trafico de cada acceso oscila hacia una demanda que cambia sola."""
        if now >= self.change_at[key]:
            self.target[key] = random.choice(self.TARGETS)
            self.change_at[key] = now + random.uniform(15, 30)
        drift = 0.25 * (self.target[key] - self.count[key])
        self.count[key] += int(round(drift + random.randint(-2, 2)))
        self.count[key] = max(0, min(self.max_vehicles, self.count[key]))

    def publish_count(self):
        now = time.monotonic()
        self.walk('main', now)
        self.walk('cross', now)
        ml, cl = self.classify(self.count['main']), self.classify(self.count['cross'])
        msg = VehicleCount()
        msg.intersection_id = self.intersection_id
        msg.main_count = self.count['main']
        msg.cross_count = self.count['cross']
        msg.main_level, msg.cross_level = ml, cl
        msg.vehicle_count = msg.main_count + msg.cross_count
        msg.congestion_level = ml if RANK[ml] >= RANK[cl] else cl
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
