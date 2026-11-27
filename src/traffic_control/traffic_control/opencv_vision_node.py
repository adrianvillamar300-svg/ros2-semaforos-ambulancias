r"""
Camara REAL: cuenta vehiculos de un video (o webcam) con OpenCV.

Publica el mismo mensaje VehicleCount que el nodo simulado, asi que el resto
del sistema no cambia.

Ejemplo:
  ros2 run traffic_control opencv_vision_node --ros-args \\
      -p intersection_id:=INT_1 -p video_path:=/ruta/trafico.mp4
"""
from collections import deque

import cv2
from rcl_interfaces.msg import SetParametersResult
import rclpy
from rclpy.node import Node
from traffic_control.vehicle_counter import (
    classify,
    DEFAULT_CROSS_ROI,
    DEFAULT_MAIN_ROI,
    median_filter,
    VehicleCounter,
)
from traffic_interfaces.msg import VehicleCount

RANK = {'BAJA': 0, 'MEDIA': 1, 'ALTA': 2}


class OpenCVVisionNode(Node):

    def __init__(self):
        super().__init__('opencv_vision_node')
        self.declare_parameter('intersection_id', 'INT_1')
        self.declare_parameter('video_path', '')
        self.declare_parameter('camera_index', 0)
        self.declare_parameter('loop', True)
        self.declare_parameter('process_fps', 10.0)
        self.declare_parameter('publish_rate', 1.0)
        self.declare_parameter('car_area', 600)
        self.declare_parameter('bg_frames', 25)
        self.declare_parameter('bg_stride', 8)
        self.declare_parameter('min_area', 150)
        self.declare_parameter('smoothing', 5)
        self.declare_parameter('medium_threshold', 10)
        self.declare_parameter('high_threshold', 20)
        self.declare_parameter('main_roi', list(DEFAULT_MAIN_ROI))
        self.declare_parameter('cross_roi', list(DEFAULT_CROSS_ROI))
        self.declare_parameter('show_debug', False)

        g = lambda n: self.get_parameter(n).value  # noqa: E731
        self.intersection_id = g('intersection_id')
        self.medium, self.high = g('medium_threshold'), g('high_threshold')
        self.loop = g('loop')
        self.show_debug = g('show_debug')
        self.main_hist = deque(maxlen=int(g('smoothing')))
        self.cross_hist = deque(maxlen=int(g('smoothing')))

        path = g('video_path')
        self.cap = cv2.VideoCapture(path if path else int(g('camera_index')))
        if not self.cap.isOpened():
            raise RuntimeError(f'No se pudo abrir la fuente de video: {path or g("camera_index")}')
        self.counter = VehicleCounter(
            g('main_roi'), g('cross_roi'), g('min_area'), g('car_area'),
            bg_frames=g('bg_frames'), bg_stride=g('bg_stride'))

        self.pub = self.create_publisher(VehicleCount, 'vehicle_count', 10)
        self.create_timer(1.0 / g('process_fps'), self.process_frame)
        self.create_timer(1.0 / g('publish_rate'), self.publish_count)
        self.add_on_set_parameters_callback(self.on_param_change)
        self.get_logger().info(
            f'[{self.intersection_id}] Vision OpenCV iniciada ({path or "camara"}). '
            f'Umbrales: media>={self.medium}, alta>={self.high}')

    def on_param_change(self, params):
        new = {p.name: p.value for p in params}
        medium = new.get('medium_threshold', self.medium)
        high = new.get('high_threshold', self.high)
        if medium >= high:
            return SetParametersResult(
                successful=False,
                reason='medium_threshold debe ser menor que high_threshold')
        self.medium, self.high = medium, high
        return SetParametersResult(successful=True)

    def process_frame(self):
        ok, frame = self.cap.read()
        if not ok:
            if self.loop and self.cap.get(cv2.CAP_PROP_FRAME_COUNT) > 0:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                return
            self.get_logger().warn('Fin del video o camara sin imagen')
            return
        main_n, cross_n, _ = self.counter.process(frame)
        if self.counter.ready:
            self.main_hist.append(main_n)
            self.cross_hist.append(cross_n)
        if self.show_debug and self.counter.ready:
            view = self.counter.annotate(frame, main_n, cross_n)
            cv2.imshow(f'{self.intersection_id} vision', view)
            cv2.waitKey(1)

    def publish_count(self):
        if not self.main_hist:
            return                                    # aun aprendiendo el fondo
        main_n, cross_n = median_filter(self.main_hist), median_filter(self.cross_hist)
        ml = classify(main_n, self.medium, self.high)
        cl = classify(cross_n, self.medium, self.high)
        msg = VehicleCount()
        msg.intersection_id = self.intersection_id
        msg.main_count, msg.cross_count = main_n, cross_n
        msg.main_level, msg.cross_level = ml, cl
        msg.vehicle_count = main_n + cross_n
        msg.congestion_level = ml if RANK[ml] >= RANK[cl] else cl
        self.pub.publish(msg)

    def destroy_node(self):
        self.cap.release()
        cv2.destroyAllWindows()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = OpenCVVisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
