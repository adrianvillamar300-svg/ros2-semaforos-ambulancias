from collections import deque
import os
import tempfile

import cv2
from make_demo_video import generate
import numpy as np
from traffic_control.vehicle_counter import classify, median_filter, VehicleCounter


def test_classify_umbrales():
    assert classify(9, 10, 20) == 'BAJA'
    assert classify(10, 10, 20) == 'MEDIA'
    assert classify(20, 10, 20) == 'ALTA'


def test_contador_cerca_de_la_verdad_en_video_sintetico():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'demo.avi')
        truth = generate(path)
        counter = VehicleCounter()
        cap = cv2.VideoCapture(path)
        hm, hc, errs, i = deque(maxlen=5), deque(maxlen=5), [], 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            m, c, _ = counter.process(frame)
            i += 1
            if counter.ready:
                hm.append(m)
                hc.append(c)
                errs.append(abs(median_filter(hm) - truth[i - 1][0]))
                errs.append(abs(median_filter(hc) - truth[i - 1][1]))
        cap.release()
    assert counter.ready
    assert np.mean(errs) < 3.0          # error medio menor a 3 vehiculos
