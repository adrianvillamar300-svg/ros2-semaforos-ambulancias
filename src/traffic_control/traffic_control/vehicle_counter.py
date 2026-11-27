"""Conteo de vehiculos con OpenCV (sin ROS): sustraccion de fondo + contornos por zona."""
import cv2
import numpy as np

# Zonas en fracciones de la imagen: [x, y, ancho, alto]
DEFAULT_MAIN_ROI = (0.0, 0.42, 1.0, 0.20)    # franja horizontal = avenida
DEFAULT_CROSS_ROI = (0.42, 0.0, 0.16, 1.0)   # franja vertical = calle transversal


def roi_to_pixels(roi, width, height):
    x, y, w, h = roi
    x0, y0 = int(x * width), int(y * height)
    x1, y1 = int((x + w) * width), int((y + h) * height)
    return max(0, x0), max(0, y0), min(width, x1), min(height, y1)


class VehicleCounter:
    """
    Cuenta vehiculos presentes en dos zonas (avenida y calle) de un video.

    1) Calibracion: toma `bg_frames` cuadros espaciados `bg_stride` y calcula el fondo
       como la MEDIANA por pixel (funciona aunque haya trafico, porque cada pixel esta
       libre la mayor parte del tiempo).
    2) Cada cuadro: |cuadro - fondo| > umbral -> mascara -> contornos por zona.
    3) Un contorno grande (varios carros pegados) cuenta round(area / car_area).
    El fondo se actualiza lentamente solo donde no hay vehiculos (cambios de luz).
    """

    def __init__(self, main_roi=DEFAULT_MAIN_ROI, cross_roi=DEFAULT_CROSS_ROI,
                 min_area=150, car_area=600, diff_threshold=30,
                 bg_frames=25, bg_stride=8, bg_alpha=0.005):
        self.main_roi, self.cross_roi = tuple(main_roi), tuple(cross_roi)
        self.min_area, self.car_area = min_area, car_area
        self.diff_threshold = diff_threshold
        self.bg_frames, self.bg_stride, self.bg_alpha = bg_frames, bg_stride, bg_alpha
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        self._samples, self._seen, self.bg = [], 0, None

    @property
    def ready(self):
        return self.bg is not None

    @staticmethod
    def _smooth(frame):
        # (nombre historico) imagen suavizada EN COLOR: detecta mejor vehiculos
        # cuyo gris se parece al del asfalto
        return cv2.GaussianBlur(frame, (5, 5), 0)

    def _calibrate(self, frame):
        if self._seen % self.bg_stride == 0:
            self._samples.append(self._smooth(frame))
        self._seen += 1
        if len(self._samples) >= self.bg_frames:
            self.bg = np.median(np.stack(self._samples), axis=0).astype(np.float32)
            self._samples = []

    def foreground_mask(self, frame):
        gray = self._smooth(frame)
        diff = cv2.absdiff(gray, cv2.convertScaleAbs(self.bg)).max(axis=2)
        _, mask = cv2.threshold(diff, self.diff_threshold, 255, cv2.THRESH_BINARY)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel, iterations=2)
        free = mask == 0
        self.bg[free] = (1 - self.bg_alpha) * self.bg[free] + self.bg_alpha * gray[free]  # (N,3)
        return mask

    def _count(self, mask, roi):
        h, w = mask.shape[:2]
        x0, y0, x1, y1 = roi_to_pixels(roi, w, h)
        contours, _ = cv2.findContours(
            mask[y0:y1, x0:x1], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        total = 0
        for c in contours:
            area = cv2.contourArea(c)
            if area >= self.min_area:
                total += max(1, int(round(area / self.car_area)))
        return total

    def process(self, frame):
        """Devuelve (conteo_avenida, conteo_calle, mascara). Mientras calibra: (0, 0, None)."""
        if self.bg is None:
            self._calibrate(frame)
            return 0, 0, None
        mask = self.foreground_mask(frame)
        return self._count(mask, self.main_roi), self._count(mask, self.cross_roi), mask

    def annotate(self, frame, main_n, cross_n):
        out = frame.copy()
        h, w = out.shape[:2]
        for roi, color, label, n in ((self.main_roi, (0, 255, 0), 'AVENIDA', main_n),
                                     (self.cross_roi, (0, 165, 255), 'CALLE', cross_n)):
            x0, y0, x1, y1 = roi_to_pixels(roi, w, h)
            cv2.rectangle(out, (x0, y0), (x1, y1), color, 2)
            cv2.putText(out, f'{label}: {n}', (x0 + 4, y0 + 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        return out


def classify(n, medium, high):
    if n >= high:
        return 'ALTA'
    if n >= medium:
        return 'MEDIA'
    return 'BAJA'


def median_filter(history):
    """Mediana de las ultimas lecturas: evita parpadeos del conteo."""
    return int(np.median(history)) if history else 0
