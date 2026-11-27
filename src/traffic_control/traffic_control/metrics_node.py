"""
Compara el tiempo de la ambulancia CON prioridad contra el estimado SIN prioridad.

Escucha /INT_X/light_state (no modifica nada del sistema). Cuando una interseccion
pasa a emergency=True registra un evento:
  * sin_prioridad_s : espera estimada si el semaforo hubiera seguido su ciclo normal,
                      calculada con la ultima fase normal observada antes de la emergencia.
  * con_prioridad_s : latencia real entre el ultimo mensaje normal y el primer mensaje
                      de emergencia con la via pedida en verde.
  * ahorro_s        : sin_prioridad_s - con_prioridad_s
  * costo_cruce_s   : cuanto duro la emergencia (tiempo que la otra via quedo en rojo).
Guarda un CSV, publica cada evento en /traffic_metrics (JSON en std_msgs/String) y
muestra el resumen acumulado en el log.
"""
import csv
import json
import os

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from traffic_control.metrics_logic import identify_phase, wait_without_priority
from traffic_interfaces.msg import LightState

IDS = ['INT_1', 'INT_2', 'INT_3']
FIELDS = ['stamp_s', 'intersection', 'axis', 'sin_prioridad_s', 'con_prioridad_s',
          'ahorro_s', 'costo_cruce_s']


class MetricsNode(Node):

    def __init__(self):
        super().__init__('metrics_node')
        self.declare_parameter('csv_path', os.path.expanduser('~/traffic_metrics.csv'))
        self.csv_path = self.get_parameter('csv_path').value

        self.last_normal = {}      # iid -> (msg, t)
        self.last_active = dict.fromkeys(IDS, 'main')
        self.open_event = {}       # iid -> dict
        self.events = []

        for iid in IDS:
            self.create_subscription(
                LightState, f'/{iid}/light_state',
                lambda m, i=iid: self.on_light(i, m), 10)
        self.pub = self.create_publisher(String, '/traffic_metrics', 10)

        with open(self.csv_path, 'w', newline='') as f:
            csv.writer(f).writerow(FIELDS)
        self.get_logger().info(f'Metricas activas. CSV: {self.csv_path}')

    def now_s(self):
        return self.get_clock().now().nanoseconds / 1e9

    def on_light(self, iid, msg):
        t = self.now_s()
        if not msg.emergency:
            if msg.main_state != 'RED':
                self.last_active[iid] = 'main'
            elif msg.cross_state != 'RED':
                self.last_active[iid] = 'cross'
            self.last_normal[iid] = (msg, t)
            if iid in self.open_event:
                self.close_event(iid, t)
            return

        if iid in self.open_event:
            return                                   # emergencia en curso
        axis = 'main' if msg.main_state == 'GREEN' else 'cross'
        prev = self.last_normal.get(iid)
        if prev is None:
            return                                   # no hay referencia previa
        pmsg, pt = prev
        idx = identify_phase(pmsg.main_state, pmsg.cross_state, self.last_active[iid])
        sin = wait_without_priority(axis, idx, pmsg.phase_remaining,
                                    pmsg.main_green, pmsg.cross_green)
        self.open_event[iid] = {'t0': t, 'axis': axis, 'sin': sin, 'con': max(0.0, t - pt)}

    def close_event(self, iid, t):
        ev = self.open_event.pop(iid)
        row = {'stamp_s': round(ev['t0'], 2), 'intersection': iid, 'axis': ev['axis'],
               'sin_prioridad_s': round(ev['sin'], 2),
               'con_prioridad_s': round(ev['con'], 2),
               'ahorro_s': round(ev['sin'] - ev['con'], 2),
               'costo_cruce_s': round(t - ev['t0'], 2)}
        self.events.append(row)
        with open(self.csv_path, 'a', newline='') as f:
            csv.DictWriter(f, fieldnames=FIELDS).writerow(row)
        self.pub.publish(String(data=json.dumps(row)))
        n = len(self.events)
        tot_sin = sum(e['sin_prioridad_s'] for e in self.events)
        tot_con = sum(e['con_prioridad_s'] for e in self.events)
        self.get_logger().info(
            f'[{iid}] via {row["axis"]}: sin prioridad {row["sin_prioridad_s"]} s, '
            f'con prioridad {row["con_prioridad_s"]} s, ahorro {row["ahorro_s"]} s, '
            f'cruce bloqueado {row["costo_cruce_s"]} s | '
            f'ACUMULADO ({n} eventos): sin {tot_sin:.1f} s vs con {tot_con:.1f} s '
            f'-> ahorro promedio {(tot_sin - tot_con) / n:.1f} s por interseccion')


def main(args=None):
    rclpy.init(args=args)
    node = MetricsNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
