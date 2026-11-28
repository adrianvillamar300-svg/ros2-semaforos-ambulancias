"""Escena isometrica 3D del corredor vial (PyQt5, sin dependencias de ROS)."""
import math
import random
import time

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt5.QtWidgets import QWidget

# ------------------------- geometria del mundo -------------------------
INT_X = [0.0, 50.0, 100.0]      # centro de cada interseccion (INT_1..3)
HW = 4.4                        # semiancho de la calzada
LANE = 2.2                      # desplazamiento del carril respecto al eje
STOP = HW + 3.3                 # centro de interseccion -> linea de pare
X_MIN, X_MAX = -42.0, 142.0     # extremos de la avenida
Y_EXT = 36.0                    # extremo de las calles transversales
SIDE = 2.6                      # ancho de vereda
REF = 14.0                      # escala de referencia de los sprites
GK, ZK = 0.56, 0.84             # proyeccion: profundidad y altura
C30 = 0.866

THEMES = {
    'night': {'sky': ((6, 8, 24), (26, 30, 70)), 'ground': (20, 38, 40),
              'side': (58, 64, 82), 'road': (30, 32, 42), 'line': (236, 200, 80),
              'zebra': (200, 204, 214), 'mul': 0.50, 'win_on': (255, 212, 120),
              'win_off': (28, 40, 66), 'lawn': (24, 62, 44), 'night': True},
    'day': {'sky': ((110, 175, 235), (214, 234, 250)), 'ground': (120, 160, 105),
            'side': (200, 198, 190), 'road': (70, 74, 84), 'line': (240, 205, 80),
            'zebra': (244, 244, 244), 'mul': 1.0, 'win_on': (150, 196, 232),
            'win_off': (140, 186, 224), 'lawn': (112, 168, 92), 'night': False},
}

COLONIAL = [(232, 214, 170), (226, 184, 98), (214, 126, 96), (176, 198, 214),
            (206, 226, 190), (240, 238, 232), (196, 152, 112), (222, 168, 150)]
TOWERS = [(150, 165, 188), (190, 192, 204), (120, 142, 174), (205, 182, 154),
          (168, 150, 190)]
CAR_COLORS = [(236, 236, 242), (150, 156, 168), (34, 36, 44), (204, 44, 50),
              (44, 92, 204), (232, 132, 34), (44, 152, 92), (114, 62, 162)]
# (tipo, largo, ancho, alto cuerpo, alto cabina, fraccion cabina, peso)
CAR_TYPES = [('sedan', 4.3, 1.9, 1.05, 0.80, 0.55, 6),
             ('suv', 4.7, 2.0, 1.40, 0.80, 0.65, 3),
             ('taxi', 4.3, 1.9, 1.05, 0.80, 0.55, 3),
             ('bus', 9.6, 2.5, 3.10, 0.0, 0.0, 1)]


def pr(x, y, z, s):
    return QPointF((x - y) * C30 * s, (x + y) * GK * s - z * ZK * s)


def col(c, k=1.0, a=255):
    return QColor(min(255, int(c[0] * k)), min(255, int(c[1] * k)),
                  min(255, int(c[2] * k)), a)


def poly(p, pts):
    p.drawPolygon(QPolygonF(pts))


def draw_box(p, x0, y0, z0, dx, dy, dz, c, s=REF, top=None,
             kx=0.58, ky=0.80, edge=55):
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz

    def P(x, y, z):
        return pr(x, y, z, s)
    p.setPen(QPen(QColor(0, 0, 0, edge), max(0.5, s * 0.05)))
    p.setBrush(col(c, kx))
    poly(p, [P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)])
    p.setBrush(col(c, ky))
    poly(p, [P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)])
    p.setBrush(col(top, 1.0) if top else col(c, 1.12))
    poly(p, [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)])


def draw_gable(p, x0, y0, z, dx, dy, rh, roof, wall, s=REF):
    """Techo a dos aguas con la cumbrera a lo largo de x."""
    x1, y1, ym = x0 + dx, y0 + dy, y0 + dy / 2.0

    def P(x, yy, zz):
        return pr(x, yy, zz, s)
    ov = 0.5
    p.setPen(QPen(QColor(0, 0, 0, 55), max(0.5, s * 0.05)))
    p.setBrush(col(wall, 0.58))
    poly(p, [P(x1, y0, z), P(x1, y1, z), P(x1, ym, z + rh)])
    p.setBrush(col(roof, 0.78))
    poly(p, [P(x0 - ov, y0 - ov, z), P(x1 + ov, y0 - ov, z),
             P(x1 + ov, ym, z + rh), P(x0 - ov, ym, z + rh)])
    p.setBrush(col(roof, 1.0))
    poly(p, [P(x0 - ov, y1 + ov, z), P(x1 + ov, y1 + ov, z),
             P(x1 + ov, ym, z + rh), P(x0 - ov, ym, z + rh)])


def make_sprite(corners, draw, extra=12):
    pts = [pr(x, y, z, REF) for x, y, z in corners]
    minx = min(q.x() for q in pts)
    miny = min(q.y() for q in pts)
    maxx = max(q.x() for q in pts)
    maxy = max(q.y() for q in pts)
    w = int(maxx - minx) + 2 * extra
    h = int(maxy - miny) + 2 * extra
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.Antialiasing)
    q.translate(-minx + extra, -miny + extra)
    draw(q)
    q.end()
    return pm, QPointF(-minx + extra, -miny + extra)


class Building:

    def __init__(self, x, y, dx, dy, h, color, gable, rng):
        self.x, self.y, self.dx, self.dy, self.h = x, y, dx, dy, h
        self.color, self.gable = color, gable
        self.key = x + dx / 2 + y + dy / 2
        self.acs = [(rng.uniform(0.8, max(0.9, dx - 2.6)),
                     rng.uniform(0.8, max(0.9, dy - 2.6)))
                    for _ in range(rng.randint(1, 2))]
        self.windows = []
        for face, length in (('x', dy), ('y', dx)):
            cols = max(2, int(length // 3.0))
            rows = max(1, int((h - 2.4) // 3.1))
            cw = length / cols
            for i in range(cols):
                for j in range(rows + 1):
                    v0 = 0.45 if j == 0 else 2.7 + (j - 1) * 3.1
                    v1 = v0 + (1.9 if j == 0 else 1.7)
                    if v1 > h - 0.5:
                        continue
                    self.windows.append((face, i * cw + cw * 0.2,
                                         (i + 1) * cw - cw * 0.2, v0, v1,
                                         rng.random() < 0.55))

    def sprite(self, th):
        T = THEMES[th]
        mul = T['mul']
        base = tuple(v * mul for v in self.color)
        dx, dy, h = self.dx, self.dy, self.h
        extra_h = 4.5 if self.gable else 2.0
        corners = [(x, y, z) for x in (-0.8, dx + 0.8) for y in (-0.8, dy + 0.8)
                   for z in (0, h + extra_h)]

        def draw(p):
            draw_box(p, 0, 0, 0, dx, dy, h, base)
            for face, u0, u1, v0, v1, lit in self.windows:
                c = T['win_on'] if (lit and T['night']) else T['win_off']
                k = 0.75 if face == 'x' else 1.0
                if not T['night']:
                    k *= 0.85 if face == 'x' else 1.0
                p.setPen(Qt.NoPen)
                p.setBrush(col(c, k if not (lit and T['night']) else 1.0))
                if face == 'x':
                    pts = [pr(dx, u0, v0, REF), pr(dx, u1, v0, REF),
                           pr(dx, u1, v1, REF), pr(dx, u0, v1, REF)]
                else:
                    pts = [pr(u0, dy, v0, REF), pr(u1, dy, v0, REF),
                           pr(u1, dy, v1, REF), pr(u0, dy, v1, REF)]
                poly(p, pts)
            if self.gable:
                draw_gable(p, 0, 0, h, dx, dy, 3.2,
                           tuple(v * mul for v in (176, 84, 54)), base)
            else:
                draw_box(p, -0.3, -0.3, h, dx + 0.6, dy + 0.6, 0.55,
                         tuple(min(255, v * 1.15) for v in base))
                for ax, ay in self.acs:
                    draw_box(p, ax, ay, h + 0.55, 1.7, 1.7, 1.0,
                             tuple(v * mul for v in (150, 154, 160)))
        return make_sprite(corners, draw)


class Car:
    __slots__ = ('axis', 'sgn', 'ik', 'pos', 'speed', 'vmax', 'L', 'W',
                 'kind', 'cidx')


def parse_dir(text):
    """Texto de la accion -> (eje, sentido). Avenida = 'x', calle = 'y'."""
    t = (text or '').upper()
    if t.startswith('SUR'):
        return 'x', -1
    if t.startswith('ESTE'):
        return 'y', 1
    if t.startswith('OESTE'):
        return 'y', -1
    return 'x', 1


def approaches(xi):
    """(x, y, acceso) de los 4 postes de semaforo de una interseccion."""
    return [(xi - STOP - 0.5, HW + 0.9, 'main'),
            (xi + STOP + 0.5, -HW - 0.9, 'main'),
            (xi - HW - 0.9, -STOP - 0.5, 'cross'),
            (xi + HW + 0.9, STOP + 0.5, 'cross')]


class CityScene(QWidget):

    def __init__(self, theme='night'):
        super().__init__()
        self.setWindowTitle('Corredor semaforico inteligente - ECU 911')
        self.setMinimumSize(900, 560)
        self.setFocusPolicy(Qt.StrongFocus)
        self.theme = theme
        self.names = ['INT_1', 'INT_2', 'INT_3']
        self.counts = [0, 0, 0]
        self.levels = ['BAJA'] * 3
        self.main_n, self.cross_n = [0] * 3, [0] * 3
        self.main_lv, self.cross_lv = ['BAJA'] * 3, ['BAJA'] * 3
        self.lights = [{'main': 'GREEN', 'cross': 'RED', 'rem': 0.0, 'cycle': 0,
                        'emerg': False, 'gm': 0, 'gc': 0} for _ in range(3)]
        self.override = [''] * 3
        self._prev_ov = [''] * 3
        self.prio_rem = [0] * 3
        self.ambs = []
        self.amb_speed = 10.0
        self.cars = []
        self.rng = random.Random(11)
        self.sprites = {}
        self.build_city()
        self.cam = [50.0, 0.0]
        self.cam_t = [50.0, 0.0]
        self.scale = 5.0
        self.scale_t = 5.0
        self.overview = True
        self.follow = False
        self.fps = 0.0
        self._last = time.monotonic()
        self._clock = 0.0
        self._drag = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(20)

    # ----------------------- datos desde ROS -----------------------
    def set_count(self, i, total, level, mn, ml, cn, cl):
        self.counts[i], self.levels[i] = total, level
        self.main_n[i], self.main_lv[i] = mn, ml
        self.cross_n[i], self.cross_lv[i] = cn, cl

    def set_light(self, i, main, cross, rem, cycle, emerg, gm=0, gc=0):
        self.lights[i] = {'main': main, 'cross': cross, 'rem': rem, 'cycle': cycle,
                          'emerg': emerg, 'gm': gm, 'gc': gc}

    def set_override(self, i, text):
        self.override[i] = text

    def set_prio_remaining(self, i, rem):
        self.prio_rem[i] = rem

    # ----------------------- construccion de la ciudad -----------------------
    def build_city(self):
        self.buildings, self.trees, self.lamps, self.slabs = [], [], [], []
        segs = [(X_MIN, INT_X[0] - HW), (INT_X[0] + HW, INT_X[1] - HW),
                (INT_X[1] + HW, INT_X[2] - HW), (INT_X[2] + HW, X_MAX)]
        for side in (-1, 1):
            for xa, xb in segs:
                self.slabs.append((xa, xb, side))
                self._fill_block(xa, xb, side)

    def _fill_block(self, xa, xb, side):
        r = self.rng
        xs = xa + (SIDE if xa > X_MIN else 1.0)
        xe = xb - (SIDE if xb < X_MAX else 1.0)
        for row in (0, 1):
            x = xs
            while xe - x > 6.5:
                w = min(r.uniform(8, 13), xe - x)
                if xe - (x + w) < 6.5:
                    w = xe - x
                d = r.uniform(8, 11)
                y0 = HW + SIDE + (0 if row == 0 else 12.5)
                if y0 + d > Y_EXT - 1.0:
                    break
                if side > 0:
                    h, gable, color = r.uniform(3.0, 4.6), True, r.choice(COLONIAL)
                else:
                    gable = r.random() < 0.3
                    h = r.uniform(3.4, 4.8) if gable else r.uniform(7, 17 if row else 13)
                    color = r.choice(COLONIAL if (gable or r.random() < 0.5) else TOWERS)
                yy = y0 if side > 0 else -(y0 + d)
                self.buildings.append(Building(x, yy, w, d, h, color, gable, r))
                x += w + r.uniform(0.0, 0.6)
        x = xs + 4.0
        while x < xe - 2:
            if all(abs(x - xi) > STOP + 2 for xi in INT_X):
                self.trees.append((x, side * (HW + 1.5), r.uniform(0.9, 1.15)))
                self.lamps.append((x + 4.5, side * (HW + 0.8)))
            x += 9.0

    # ----------------------- simulacion -----------------------
    def tick(self):
        now = time.monotonic()
        dt = min(now - self._last, 0.1)
        self._last = now
        self._clock += dt
        if dt > 0:
            self.fps = 0.9 * self.fps + 0.1 * (1.0 / dt)
        self.step(dt)
        self.update_camera(dt)
        self.update()

    def step(self, dt):
        self._emergency_events()
        avg_main = sum(self.main_n) / 3.0
        for sgn in (1, -1):
            self._spawn('x', sgn, None, 0.030 * avg_main + 0.06, dt)
            for k in range(3):
                self._spawn('y', sgn, k, 0.030 * self.cross_n[k] + 0.05, dt)
        lanes = {}
        for c in self.cars:
            lanes.setdefault((c.axis, c.sgn, c.ik), []).append(c)
        for lane in lanes.values():
            lane.sort(key=lambda c: -c.pos * c.sgn)
            lead = None
            for c in lane:
                d = None
                if lead is not None:
                    d = (lead.pos * lead.sgn - lead.L / 2) - \
                        (c.pos * c.sgn + c.L / 2) - 1.3
                sd = self._stop_dist(c)
                if sd is not None:
                    d = sd if d is None else min(d, sd)
                vt = c.vmax
                if d is not None:
                    vt = min(vt, math.sqrt(max(0.0, 2 * 7.0 * max(0.0, d - 0.15))))
                if c.speed < vt:
                    c.speed = min(vt, c.speed + 5.0 * dt)
                else:
                    c.speed = max(vt, c.speed - 16.0 * dt)
                c.pos += c.sgn * c.speed * dt
                lead = c
        lim = X_MAX + 6
        self.cars = [c for c in self.cars if
                     (-lim - 12 < c.pos < lim + 12 if c.axis == 'x'
                      else -Y_EXT - 12 < c.pos < Y_EXT + 12)]
        for a in self.ambs:
            a['pos'] += a['sgn'] * self.amb_speed * dt
        self.ambs = [a for a in self.ambs if self._amb_alive(a)]

    def _amb_alive(self, a):
        lim = (X_MAX + 8, X_MIN - 8) if a['axis'] == 'x' else (Y_EXT + 8, -Y_EXT - 8)
        if (a['pos'] > lim[0]) if a['sgn'] > 0 else (a['pos'] < lim[1]):
            return False
        center = INT_X[a['last']] if a['axis'] == 'x' else 0.0
        passed = (a['pos'] - center) * a['sgn'] > 16
        return not (passed and all(o == '' for o in self.override))

    def amb_xy(self, a):
        return (a['pos'], 0.0) if a['axis'] == 'x' else (INT_X[a['k']], a['pos'])

    def _emergency_events(self):
        for k in range(3):
            if self.override[k] and not self._prev_ov[k]:
                axis, sgn = parse_dir(self.override[k])
                target = INT_X[k] if axis == 'x' else 0.0
                found = None
                for c in self.ambs:
                    if c['axis'] == axis and c['sgn'] == sgn and \
                            (axis == 'x' or c['k'] == k) and \
                            (c['pos'] - target) * sgn < 2.0:
                        found = c
                        break
                if found is None:
                    start = target - sgn * 34.0
                    self.ambs.append({
                        'axis': axis, 'sgn': sgn, 'k': k, 'pos': start,
                        'born': start, 'last': k, 'car': self._amb_car(axis, sgn)})
                elif axis == 'x' and (INT_X[k] - INT_X[found['last']]) * sgn > 0:
                    found['last'] = k
        self._prev_ov = list(self.override)

    @staticmethod
    def _amb_car(axis, sgn):
        c = Car()
        c.axis, c.sgn, c.kind, c.cidx, c.L, c.W = axis, sgn, 'amb', 0, 6.4, 2.4
        c.ik, c.pos, c.speed, c.vmax = None, 0.0, 0.0, 0.0
        return c

    def _spawn(self, axis, sgn, ik, rate, dt):
        if len(self.cars) > 110 or self.rng.random() > rate * dt:
            return
        start = (X_MIN - 3 if sgn > 0 else X_MAX + 3) if axis == 'x' \
            else (-Y_EXT - 3 if sgn > 0 else Y_EXT + 3)
        for c in self.cars:
            if c.axis == axis and c.sgn == sgn and c.ik == ik and \
                    abs(c.pos - start) < 14:
                return
        t = self.rng.choices(CAR_TYPES, weights=[k[6] for k in CAR_TYPES])[0]
        c = Car()
        c.axis, c.sgn, c.ik, c.pos = axis, sgn, ik, start
        c.kind, c.L, c.W = t[0], t[1], t[2]
        c.cidx = self.rng.randrange(len(CAR_COLORS))
        c.vmax = self.rng.uniform(7.0, 10.0) if c.kind != 'bus' else 6.5
        c.speed = c.vmax
        self.cars.append(c)

    def _stop_dist(self, c):
        best = None
        ks = range(3) if c.axis == 'x' else [c.ik]
        for k in ks:
            st = self.lights[k]['main' if c.axis == 'x' else 'cross']
            if st == 'GREEN':
                continue
            xi = INT_X[k] if c.axis == 'x' else 0.0
            front = c.pos + c.sgn * c.L / 2
            dist = (xi - c.sgn * STOP - front) * c.sgn
            if dist < -0.6:
                continue
            if st == 'YELLOW' and dist < c.speed ** 2 / 16.0 + 1.0:
                continue
            best = dist if best is None else min(best, dist)
        return best

    # ----------------------- camara -----------------------
    def fit_scale(self):
        w, h = max(self.width(), 1), max(self.height(), 1)
        sx = (X_MAX + Y_EXT + 42) * C30 + 12
        sy = ((X_MAX - X_MIN + 2 * Y_EXT) * GK) + 22
        return min(w / sx, (h - 60) / sy) * 0.94

    def update_camera(self, dt):
        if self.follow and self.ambs:
            x, y = self.amb_xy(self.ambs[0])
            self.cam_t = [x, y]
            self.scale_t = max(self.fit_scale() * 3.0, 12.0)
        elif self.follow:
            self.follow = False
            self.set_overview()
        k = 1 - math.exp(-dt * 5.0)
        self.cam[0] += (self.cam_t[0] - self.cam[0]) * k
        self.cam[1] += (self.cam_t[1] - self.cam[1]) * k
        self.scale += (self.scale_t - self.scale) * k

    def set_overview(self):
        self.overview, self.follow = True, False
        self.cam_t = [50.0, 0.0]
        self.scale_t = self.fit_scale()

    def focus_on(self, k):
        self.overview, self.follow = False, False
        self.cam_t = [INT_X[k], 0.0]
        self.scale_t = max(self.fit_scale() * 2.6, 11.0)

    def resizeEvent(self, ev):
        if self.overview:
            self.scale_t = self.scale = self.fit_scale()
        super().resizeEvent(ev)

    def showEvent(self, ev):
        self.scale = self.scale_t = self.fit_scale()
        super().showEvent(ev)

    def wheelEvent(self, ev):
        self.scale_t = max(2.5, min(40.0, self.scale_t * 1.12 ** (ev.angleDelta().y() / 120.0)))
        self.overview = False

    def mousePressEvent(self, ev):
        self._drag = ev.pos()
        self.follow = False

    def mouseMoveEvent(self, ev):
        if self._drag is None:
            return
        d = ev.pos() - self._drag
        self._drag = ev.pos()
        s = self.scale
        a, b = d.x() / (C30 * s), d.y() / (GK * s)
        for cam in (self.cam, self.cam_t):
            cam[0] -= (a + b) / 2.0
            cam[1] -= (b - a) / 2.0
        self.overview = False

    def mouseReleaseEvent(self, ev):
        self._drag = None

    def keyPressEvent(self, ev):
        k = ev.key()
        if k == Qt.Key_0:
            self.set_overview()
        elif k in (Qt.Key_1, Qt.Key_2, Qt.Key_3):
            self.focus_on(k - Qt.Key_1)
        elif k == Qt.Key_A:
            self.follow = not self.follow
            self.overview = False
        elif k == Qt.Key_N:
            self.theme = 'day' if self.theme == 'night' else 'night'
        elif k == Qt.Key_F:
            self.setWindowState(self.windowState() ^ Qt.WindowFullScreen)
        elif k == Qt.Key_Escape:
            self.setWindowState(Qt.WindowNoState)

    # ----------------------- proyeccion y dibujo -----------------------
    def P(self, x, y, z=0.0):
        s = self.scale
        return QPointF((x - self.cam[0] - (y - self.cam[1])) * C30 * s + self.width() / 2,
                       ((x - self.cam[0]) + (y - self.cam[1])) * GK * s
                       - z * ZK * s + self.height() / 2 + 14)

    def blit(self, p, sprite, X, Y, Z=0.0, alpha=1.0):
        pm, anc = sprite
        o = self.P(X, Y, Z)
        k = self.scale / REF
        r = QRectF(o.x() - anc.x() * k, o.y() - anc.y() * k, pm.width() * k, pm.height() * k)
        if r.right() < 0 or r.left() > self.width() or r.bottom() < 0 or r.top() > self.height():
            return
        if alpha < 1.0:
            p.setOpacity(alpha)
        p.drawPixmap(r, pm, QRectF(pm.rect()))
        if alpha < 1.0:
            p.setOpacity(1.0)

    def sprite_for(self, key, corners, draw):
        k = (self.theme,) + key
        if k not in self.sprites:
            self.sprites[k] = make_sprite(corners, draw)
        return self.sprites[k]

    def paintEvent(self, ev):
        T = THEMES[self.theme]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, col(T['sky'][0]))
        g.setColorAt(1, col(T['sky'][1]))
        p.fillRect(self.rect(), g)
        self.draw_ground(p, T)
        self.draw_markings(p, T)
        self.draw_stopbars(p, T)
        self.draw_dynamic(p, T)
        self.draw_labels(p)
        self.draw_hud(p, T)
        p.end()

    def quad(self, p, x0, y0, x1, y1, z=0.0):
        poly(p, [self.P(x0, y0, z), self.P(x1, y0, z), self.P(x1, y1, z), self.P(x0, y1, z)])

    def draw_ground(self, p, T):
        x0, x1, y0, y1 = X_MIN, X_MAX, -Y_EXT, Y_EXT
        p.setPen(Qt.NoPen)
        p.setBrush(col(T['ground'], 0.45))
        poly(p, [self.P(x1, y0, -4), self.P(x1, y1, -4), self.P(x1, y1, 0), self.P(x1, y0, 0)])
        p.setBrush(col(T['ground'], 0.65))
        poly(p, [self.P(x0, y1, -4), self.P(x1, y1, -4), self.P(x1, y1, 0), self.P(x0, y1, 0)])
        p.setBrush(col(T['ground']))
        self.quad(p, x0, y0, x1, y1)
        for xa, xb, side in self.slabs:
            ya, yb = (HW, Y_EXT) if side > 0 else (-Y_EXT, -HW)
            self._slab(p, T, xa, ya, xb - xa, yb - ya)
        p.setPen(Qt.NoPen)
        p.setBrush(col(T['road']))
        self.quad(p, X_MIN, -HW, X_MAX, HW, 0.02)
        for xi in INT_X:
            self.quad(p, xi - HW, -Y_EXT, xi + HW, Y_EXT, 0.02)

    def _slab(self, p, T, x, y, dx, dy):
        h = 0.35
        p.setPen(Qt.NoPen)
        p.setBrush(col(T['side'], 0.62))
        poly(p, [self.P(x + dx, y, 0), self.P(x + dx, y + dy, 0),
                 self.P(x + dx, y + dy, h), self.P(x + dx, y, h)])
        p.setBrush(col(T['side'], 0.8))
        poly(p, [self.P(x, y + dy, 0), self.P(x + dx, y + dy, 0),
                 self.P(x + dx, y + dy, h), self.P(x, y + dy, h)])
        p.setBrush(col(T['side']))
        self.quad(p, x, y, x + dx, y + dy, h)
        xa = x + (SIDE if x > X_MIN else 0.0)
        xb = x + dx - (SIDE if x + dx < X_MAX else 0.0)
        ya = y + (SIDE if y > -Y_EXT else 0.0)
        yb = y + dy - (SIDE if y + dy < Y_EXT else 0.0)
        p.setBrush(col(T['lawn']))
        self.quad(p, xa, ya, xb, yb, h + 0.01)

    def draw_markings(self, p, T):
        yel, wht = QPainterPath(), QPainterPath()

        def add(path, x0, y0, x1, y1):
            path.addPolygon(QPolygonF([self.P(x0, y0, 0.03), self.P(x1, y0, 0.03),
                                       self.P(x1, y1, 0.03), self.P(x0, y1, 0.03)]))
        x = X_MIN + 1
        while x < X_MAX - 3:
            if not any(abs(x + 1.5 - xi) < STOP + 0.5 for xi in INT_X):
                add(yel, x, -0.12, x + 3.0, 0.12)
            x += 6.0
        for xi in INT_X:
            y = -Y_EXT + 1
            while y < Y_EXT - 3:
                if abs(y + 1.5) >= STOP + 0.5:
                    add(yel, xi - 0.12, y, xi + 0.12, y + 3.0)
                y += 6.0
            a, b = HW + 0.6, HW + 3.0
            yy = -HW + 0.6
            while yy < HW - 0.5:                       # cebras sobre la avenida
                add(wht, xi + a, yy, xi + b, yy + 0.6)
                add(wht, xi - b, yy, xi - a, yy + 0.6)
                yy += 1.15
            xx = xi - HW + 0.6
            while xx < xi + HW - 0.5:                  # cebras sobre la calle
                add(wht, xx, a, xx + 0.6, b)
                add(wht, xx, -b, xx + 0.6, -a)
                xx += 1.15
        p.setPen(Qt.NoPen)
        p.setBrush(col(T['line']))
        p.drawPath(yel)
        p.setBrush(col(T['zebra'], 0.92))
        p.drawPath(wht)

    def draw_stopbars(self, p, T):
        """
        Dibuja la barra de pare y la alfombra de color de cada acceso.

        Muestra a que via corresponde cada luz (rojo = detenerse, verde = avanzar).
        """
        cols = {'RED': (255, 52, 52), 'YELLOW': (255, 196, 40), 'GREEN': (46, 230, 110)}
        p.setPen(Qt.NoPen)
        for k, xi in enumerate(INT_X):
            L = self.lights[k]
            zones = [('main', (xi - STOP - 0.9, 0.0, xi - STOP, HW),
                      (xi - STOP - 8.0, 0.0, xi - STOP - 0.9, HW)),
                     ('main', (xi + STOP, -HW, xi + STOP + 0.9, 0.0),
                      (xi + STOP + 0.9, -HW, xi + STOP + 8.0, 0.0)),
                     ('cross', (xi - HW, -STOP - 0.9, xi, -STOP),
                      (xi - HW, -STOP - 8.0, xi, -STOP - 0.9)),
                     ('cross', (xi, STOP, xi + HW, STOP + 0.9),
                      (xi, STOP + 0.9, xi + HW, STOP + 8.0))]
            for which, bar, carpet in zones:
                c = cols[L[which]]
                p.setBrush(col(c, 1.0, 46))
                self.quad(p, *carpet, z=0.04)
                p.setBrush(col(c, 1.0, 235))
                self.quad(p, *bar, z=0.05)

    def draw_dynamic(self, p, T):
        night = T['night']
        items = [(b.key, 'b', b) for b in self.buildings]
        items += [(x + y, 't', (x, y)) for x, y, _ in self.trees]
        items += [(x + y, 'l', (x, y)) for x, y in self.lamps]
        for k, xi in enumerate(INT_X):
            for px, py, which in approaches(xi):
                items.append((px + py, 'p', (px, py, k, which)))
        for c in self.cars:
            x, y = self.car_xy(c)
            items.append((x + y, 'c', (c, x, y)))
        for a in self.ambs:
            x, y = self.amb_xy(a)
            items.append((x + y, 'a', a))
        items.sort(key=lambda it: it[0])
        ph = int(self._clock * 4) % 2
        for k in range(3):
            if self.override[k]:
                c = (255, 60, 60) if ph == 0 else (70, 120, 255)
                p.setPen(Qt.NoPen)
                p.setBrush(col(c, 1.0, 70))
                self.quad(p, INT_X[k] - HW, -HW, INT_X[k] + HW, HW, 0.06)
        if night:
            for x, y in self.lamps:
                self._pool(p, x, y)
        for _, kind, o in items:
            if kind == 'b':
                self.blit(p, self._bsprite(o), o.x, o.y)
            elif kind == 't':
                self.blit(p, self._tree_sprite(), o[0], o[1])
            elif kind == 'l':
                self._lamp(p, o, night)
            elif kind == 'p':
                self._signal(p, *o)
            elif kind == 'c':
                self._car(p, *o)
            else:
                self._ambulance(p, o, night)

    def _bsprite(self, b):
        k = (self.theme, 'b', id(b))
        if k not in self.sprites:
            self.sprites[k] = b.sprite(self.theme)
        return self.sprites[k]

    def _tree_sprite(self):
        mul = THEMES[self.theme]['mul']

        def draw(p):
            draw_box(p, -0.2, -0.2, 0, 0.4, 0.4, 1.8, tuple(v * mul for v in (96, 66, 40)))
            for dx, dy, dz, r, c in ((0, 0, 3.0, 1.9, (40, 128, 62)),
                                     (-0.5, 0.3, 3.7, 1.5, (52, 150, 72)),
                                     (0.4, -0.2, 4.3, 1.3, (66, 168, 84))):
                o = pr(dx, dy, dz, REF)
                g = QRadialGradient(o.x() - r * REF * 0.25, o.y() - r * REF * 0.35, r * REF)
                g.setColorAt(0, col(c, 1.25 * mul))
                g.setColorAt(1, col(c, 0.7 * mul))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                p.drawEllipse(o, r * REF * 0.9, r * REF * 0.85)
        corners = [(x, y, z) for x in (-2, 2) for y in (-2, 2) for z in (0, 6)]
        return self.sprite_for(('tree',), corners, draw)

    def _pool(self, p, x, y):
        o = self.P(x, y, 0)
        r = 6.5 * self.scale
        p.save()
        p.translate(o)
        p.scale(1.0, 0.62)
        g = QRadialGradient(0, 0, r)
        g.setColorAt(0, QColor(255, 214, 130, 90))
        g.setColorAt(1, QColor(255, 214, 130, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(0, 0), r, r)
        p.restore()

    def _lamp(self, p, o, night):
        a, b = self.P(o[0], o[1], 0), self.P(o[0], o[1], 7.0)
        s = self.scale
        p.setPen(QPen(QColor(70, 74, 86), max(1.0, s * 0.14)))
        p.drawLine(a, b)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 226, 150) if night else QColor(170, 174, 184))
        p.drawEllipse(b, max(1.6, s * 0.34), max(1.6, s * 0.34))
        if night:
            g = QRadialGradient(b, s * 2.4)
            g.setColorAt(0, QColor(255, 220, 140, 120))
            g.setColorAt(1, QColor(255, 220, 140, 0))
            p.setBrush(g)
            p.drawEllipse(b, s * 2.4, s * 2.4)

    def _signal(self, p, x, y, k, which):
        state = self.lights[k][which]
        ls = max(self.scale, 8.0)
        a, b = self.P(x, y, 0), self.P(x, y, 6.2)
        p.setPen(QPen(QColor(46, 48, 56), max(1.2, ls * 0.16)))
        p.drawLine(a, b)
        w, h = ls * 1.0, ls * 2.9
        r = QRectF(b.x() - w / 2, b.y() - h, w, h)
        p.setPen(QPen(QColor(10, 10, 12), 1))
        p.setBrush(QColor(24, 26, 32))
        p.drawRoundedRect(r, w * 0.3, w * 0.3)
        cols = {'RED': (255, 52, 52), 'YELLOW': (255, 196, 40), 'GREEN': (46, 230, 110)}
        for i, name in enumerate(('RED', 'YELLOW', 'GREEN')):
            c = QPointF(b.x(), r.top() + h * (0.2 + 0.3 * i))
            on = state == name
            p.setPen(Qt.NoPen)
            if on:
                gl = QRadialGradient(c, ls * 2.4)
                gl.setColorAt(0, col(cols[name], 1.0, 150))
                gl.setColorAt(1, col(cols[name], 1.0, 0))
                p.setBrush(gl)
                p.drawEllipse(c, ls * 2.4, ls * 2.4)
                p.setBrush(col(cols[name]))
            else:
                p.setBrush(col(cols[name], 0.18))
            p.drawEllipse(c, ls * 0.31, ls * 0.31)

    def car_xy(self, c):
        if c.axis == 'x':
            return c.pos, LANE * c.sgn
        return INT_X[c.ik] - LANE * c.sgn, c.pos

    def _car_sprite(self, c):
        k = (self.theme, 'car', c.kind, c.cidx, c.axis, c.sgn)
        if k in self.sprites:
            return self.sprites[k]
        T = THEMES[self.theme]
        mul, night = T['mul'], T['night']
        L, W = c.L, c.W
        if c.kind == 'amb':
            H, ch, frac = 2.5, 0.0, 0.0
            body = (246, 246, 250)
        else:
            tp = [t for t in CAR_TYPES if t[0] == c.kind][0]
            H, ch, frac = tp[3], tp[4], tp[5]
            if c.kind == 'taxi':
                body = (238, 196, 38)
            elif c.kind == 'bus':
                body = (40, 112, 196) if c.cidx % 2 else (206, 64, 52)
            else:
                body = CAR_COLORS[c.cidx]
        body = tuple(v * (0.8 + 0.2 * mul) for v in body)
        dx, dy = (L, W) if c.axis == 'x' else (W, L)
        f = c.sgn

        def lf(u0, u1, v0, v1):          # cara lateral larga visible
            if c.axis == 'x':
                return [pr(u0, dy / 2, v0, REF), pr(u1, dy / 2, v0, REF),
                        pr(u1, dy / 2, v1, REF), pr(u0, dy / 2, v1, REF)]
            return [pr(dx / 2, u0, v0, REF), pr(dx / 2, u1, v0, REF),
                    pr(dx / 2, u1, v1, REF), pr(dx / 2, u0, v1, REF)]

        def ef(u0, u1, v0, v1):          # cara de extremo visible (+x o +y)
            if c.axis == 'x':
                return [pr(dx / 2 + 0.01, u0, v0, REF), pr(dx / 2 + 0.01, u1, v0, REF),
                        pr(dx / 2 + 0.01, u1, v1, REF), pr(dx / 2 + 0.01, u0, v1, REF)]
            return [pr(u0, dy / 2 + 0.01, v0, REF), pr(u1, dy / 2 + 0.01, v0, REF),
                    pr(u1, dy / 2 + 0.01, v1, REF), pr(u0, dy / 2 + 0.01, v1, REF)]

        def draw(p):
            if night:
                if c.axis == 'x':
                    a0, a1 = pr(f * L / 2, 0, 0, REF), pr(f * (L / 2 + 10), 0, 0, REF)
                    pts = [pr(f * L / 2, -0.7, 0, REF), pr(f * (L / 2 + 10), -2.6, 0, REF),
                           pr(f * (L / 2 + 10), 2.6, 0, REF), pr(f * L / 2, 0.7, 0, REF)]
                else:
                    a0, a1 = pr(0, f * L / 2, 0, REF), pr(0, f * (L / 2 + 10), 0, REF)
                    pts = [pr(-0.7, f * L / 2, 0, REF), pr(-2.6, f * (L / 2 + 10), 0, REF),
                           pr(2.6, f * (L / 2 + 10), 0, REF), pr(0.7, f * L / 2, 0, REF)]
                g = QLinearGradient(a0, a1)
                g.setColorAt(0, QColor(255, 244, 200, 120))
                g.setColorAt(1, QColor(255, 244, 200, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                poly(p, pts)
            draw_box(p, -dx / 2, -dy / 2, 0.3, dx, dy, H, body)
            p.setPen(Qt.NoPen)
            if c.kind == 'bus':
                p.setBrush(col((30, 44, 70)))
                n = 6
                for i in range(n):
                    u0 = -L / 2 + 0.8 + i * (L - 1.6) / n
                    poly(p, lf(u0, u0 + (L - 1.6) / n - 0.35, 1.6, 2.6))
            elif c.kind == 'amb':
                p.setBrush(QColor(220, 40, 46))
                poly(p, lf(-L / 2, L / 2, 1.0, 1.45))
                poly(p, lf(0.6, 1.0, 1.7, 2.5))
                poly(p, lf(0.2, 1.4, 1.95, 2.25))
                if f > 0:
                    p.setBrush(QColor(30, 46, 72))
                    poly(p, ef(-W / 2 + 0.3, W / 2 - 0.3, 1.5, 2.5))
                bx = f * 1.2
                if c.axis == 'x':
                    draw_box(p, bx - 0.3, -0.9, 0.3 + H, 0.6, 1.8, 0.35, (60, 64, 72))
                else:
                    draw_box(p, -0.9, bx - 0.3, 0.3 + H, 1.8, 0.6, 0.35, (60, 64, 72))
            else:
                cl, cw = L * frac * 0.62, W * 0.84
                shift = -f * L * 0.07
                if c.axis == 'x':
                    cb = (shift - cl / 2, -cw / 2, cl, cw)
                else:
                    cb = (-cw / 2, shift - cl / 2, cw, cl)
                draw_box(p, cb[0], cb[1], 0.3 + H, cb[2], cb[3], ch, (36, 52, 78), top=body)
            lc = (255, 246, 205) if f > 0 else (236, 34, 34)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(*lc))
            for off in (-W * 0.3, W * 0.3):
                poly(p, ef(off - 0.2, off + 0.2, 0.55 if c.kind != 'amb' else 0.6, 0.95))
        ex = 16
        corners = [(x, y, z) for x in (-dx / 2 - ex, dx / 2 + ex)
                   for y in (-dy / 2 - ex, dy / 2 + ex) for z in (0, H + ch + 2)]
        self.sprites[k] = make_sprite(corners, draw)
        return self.sprites[k]

    def _car(self, p, c, x, y):
        a = 1.0
        if c.axis == 'x':
            d = min(c.pos - (X_MIN - 3), X_MAX + 3 - c.pos)
        else:
            d = min(c.pos + Y_EXT + 3, Y_EXT + 3 - c.pos)
        if d < 7:
            a = max(0.0, d / 7.0)
        self.blit(p, self._car_sprite(c), x, y, 0.0, a)

    def _ambulance(self, p, a, night):
        x, y = self.amb_xy(a)
        lo = (X_MIN - 3) if a['axis'] == 'x' else (-Y_EXT - 3)
        hi = (X_MAX + 3) if a['axis'] == 'x' else (Y_EXT + 3)
        al = min(1.0, abs(a['pos'] - a['born']) / 8.0, (a['pos'] - lo) / 8.0,
                 (hi - a['pos']) / 8.0)
        al = max(0.0, al)
        self.blit(p, self._car_sprite(a['car']), x, y, 0.0, al)
        s = self.scale
        ph = int(self._clock * 5) % 2
        f = a['sgn']
        for sign, c, on in ((-1, (255, 40, 40), ph == 0), (1, (60, 120, 255), ph == 1)):
            if a['axis'] == 'x':
                o = self.P(x + f * 1.2, y + sign * 0.7, 3.3)
            else:
                o = self.P(x + sign * 0.7, y + f * 1.2, 3.3)
            r = s * (4.2 if night else 2.6)
            g = QRadialGradient(o, r)
            g.setColorAt(0, col(c, 1.0, int((230 if on else 40) * al)))
            g.setColorAt(1, col(c, 1.0, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(o, r, r)
            p.setBrush(col(c, 1.0 if on else 0.3, int(255 * al)))
            p.drawEllipse(o, max(2.0, s * 0.3), max(2.0, s * 0.3))
        if night:
            c = (255, 60, 60) if ph == 0 else (70, 120, 255)
            p.save()
            p.translate(self.P(x, y, 0))
            p.scale(1.0, 0.6)
            g = QRadialGradient(0, 0, s * 9)
            g.setColorAt(0, col(c, 1.0, int(90 * al)))
            g.setColorAt(1, col(c, 1.0, 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(0, 0), s * 9, s * 9)
            p.restore()

    # ----------------------- etiquetas y HUD -----------------------
    def _pill(self, p, text, pt, bg=(10, 14, 28), size=8, bold=True):
        f = QFont('DejaVu Sans')
        f.setPointSize(size)
        f.setBold(bold)
        p.setFont(f)
        w = p.fontMetrics().horizontalAdvance(text) + 14
        r = QRectF(pt.x() - w / 2, pt.y() - 10, w, 20)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(col(bg, 1.0, 175))
        p.drawRoundedRect(r, 9, 9)
        p.setPen(QColor(255, 255, 255, 235))
        p.drawText(r, Qt.AlignCenter, text)

    def draw_labels(self, p):
        for k, xi in enumerate(INT_X):
            self._pill(p, self.names[k], self.P(xi, 0, 12), (30, 60, 140), 9)
            self._pill(p, 'CALLE %d' % (k + 1), self.P(xi, -Y_EXT + 5, 2.5), (40, 40, 56))
        self._pill(p, 'AVENIDA PRINCIPAL', self.P(X_MIN + 14, 0, 2.5), (40, 40, 56))

    def draw_hud(self, p, T):
        W, H = self.width(), self.height()
        f = QFont('DejaVu Sans')
        pill = {'BAJA': (46, 190, 110), 'MEDIA': (240, 170, 40), 'ALTA': (232, 66, 66)}
        cols = {'RED': (255, 60, 60), 'YELLOW': (255, 196, 40), 'GREEN': (50, 224, 110)}
        f.setPointSize(13)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 235))
        p.drawText(QRectF(0, 8, W, 26), Qt.AlignHCenter,
                   'Red semaforica inteligente  -  Corredor vial')
        y = 44
        for i in range(3):
            L = self.lights[i]
            r = QRectF(12, y, 292, 112)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
            p.setBrush(QColor(10, 14, 28, 195))
            p.drawRoundedRect(r, 10, 10)
            f.setPointSize(11)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255))
            p.drawText(QPointF(24, y + 24), self.names[i])
            f.setPointSize(8)
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor(170, 180, 200))
            p.drawText(QPointF(96, y + 23),
                       'ciclo %d s  -  fase %d s' % (L['cycle'], int(L['rem'])))
            rows = (('Avenida', 'main', self.main_n[i], self.main_lv[i], L['gm']),
                    ('Calle', 'cross', self.cross_n[i], self.cross_lv[i], L['gc']))
            for j, (lab, key, n, lv, g) in enumerate(rows):
                yy = y + 52 + j * 28
                p.setPen(QColor(215, 222, 238))
                f.setPointSize(9)
                f.setBold(True)
                p.setFont(f)
                p.drawText(QPointF(24, yy + 5), lab)
                for q, nm in enumerate(('RED', 'YELLOW', 'GREEN')):
                    p.setPen(Qt.NoPen)
                    p.setBrush(col(cols[nm], 1.0 if L[key] == nm else 0.2))
                    p.drawEllipse(QPointF(106 + q * 15, yy), 5.5, 5.5)
                p.setBrush(col(pill.get(lv, (120, 120, 120))))
                p.drawRoundedRect(QRectF(158, yy - 9, 60, 18), 9, 9)
                f.setPointSize(8)
                p.setFont(f)
                p.setPen(QColor(10, 14, 28))
                p.drawText(QRectF(158, yy - 9, 60, 18), Qt.AlignCenter, lv)
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor(215, 222, 238))
                p.drawText(QPointF(226, yy + 4), '%d veh | %d s' % (n, g))
            y += 120
        f.setPointSize(8)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(220, 228, 245, 190))
        p.drawText(QRectF(12, H - 44, 300, 38), Qt.AlignLeft | Qt.AlignBottom,
                   'Rueda: zoom  -  Arrastrar: mover  -  1/2/3: interseccion\n'
                   '0: general  -  A: ambulancia  -  N: dia/noche  -  F: pantalla')
        p.drawText(QRectF(W - 100, 8, 88, 16), Qt.AlignRight, '%d FPS' % int(self.fps))
        if any(self.override) or self.ambs:
            pulse = 0.5 + 0.5 * math.sin(self._clock * 8)
            r = QRectF(W / 2 - 330, H - 70, 660, 50)
            p.setPen(QPen(QColor(255, 255, 255, 120), 1.5))
            p.setBrush(QColor(200, 30, 40, int(170 + 70 * pulse)))
            p.drawRoundedRect(r, 12, 12)
            f.setPointSize(12)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255))
            txt = 'AMBULANCIA ECU 911  -  PRIORIDAD ACTIVA'
            act = [i for i in range(3) if self.override[i]]
            if act:
                i = act[-1]
                txt += '  -  %s  (%d s)' % (self.names[i], self.prio_rem[i])
            p.drawText(QRectF(r.left() + 50, r.top(), r.width() - 60, r.height()),
                       Qt.AlignCenter, txt)
            cx, cy = r.left() + 28, r.center().y()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255))
            p.drawRect(QRectF(cx - 3, cy - 11, 6, 22))
            p.drawRect(QRectF(cx - 11, cy - 3, 22, 6))
