"""
Genera un video sintetico de una interseccion (vista cenital) para probar la vision.

Uso: python3 make_demo_video.py salida.avi
La cantidad de carros en la avenida (horizontal) y en la calle (vertical) cambia
cada 10 s para ver niveles BAJA / MEDIA / ALTA.
"""
import random
import sys

import cv2
import numpy as np

W, H, FPS, SECONDS = 640, 360, 20, 60
PLAN = [(3, 2), (12, 4), (6, 14), (16, 16)]       # (avenida, calle) por tramo de 10 s
MAIN_ROI = (0.0, 0.42, 1.0, 0.20)
CROSS_ROI = (0.42, 0.0, 0.16, 1.0)


def _inside(cx, cy, roi):
    x, y, w, h = roi
    return x * W <= cx <= (x + w) * W and y * H <= cy <= (y + h) * H


def generate(out):
    """Crea el video y devuelve la verdad de referencia [(avenida, calle) por cuadro]."""
    random.seed(1)
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*'MJPG'), FPS, (W, H))
    road = np.full((H, W, 3), 60, np.uint8)
    cv2.rectangle(road, (0, 160), (W, 215), (90, 90, 90), -1)     # avenida
    cv2.rectangle(road, (275, 0), (365, H), (90, 90, 90), -1)     # calle
    lanes_main, lanes_cross = (168, 190), (283, 325)
    truth = []
    cars_m = [[i / 16 * (W + 80), lanes_main[i % 2], 3.0] for i in range(16)]
    cars_c = [[lanes_cross[i % 2], i / 16 * (H + 80), 3.0] for i in range(16)]
    for f in range(FPS * SECONDS):
        n_main, n_cross = PLAN[(f // (FPS * 10)) % len(PLAN)]
        frame = road.copy()
        tm = tc = 0
        for k, c in enumerate(cars_m):
            c[0] = (c[0] + c[2]) % (W + 80)
            if k < n_main:
                x, y = int(c[0]) - 40, int(c[1])
                cv2.rectangle(frame, (x, y), (x + 34, y + 18), (30, 30, 200), -1)
                tm += _inside(x + 17, y + 9, MAIN_ROI)
        for k, c in enumerate(cars_c):
            c[1] = (c[1] + c[2]) % (H + 80)
            if k < n_cross:
                x, y = int(c[0]), int(c[1]) - 40
                cv2.rectangle(frame, (x, y), (x + 18, y + 34), (200, 120, 30), -1)
                tc += _inside(x + 9, y + 17, CROSS_ROI)
        truth.append((tm, tc))
        vw.write(frame)
    vw.release()
    return truth


if __name__ == '__main__':
    generate(sys.argv[1] if len(sys.argv) > 1 else 'demo_traffic.avi')
    print('Video creado')
