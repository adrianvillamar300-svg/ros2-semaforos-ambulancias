"""Logica pura del semaforo (sin ROS) para poder probarla con pytest."""

PHASES = ['MAIN_GREEN', 'MAIN_YELLOW', 'ALL_RED_A',
          'CROSS_GREEN', 'CROSS_YELLOW', 'ALL_RED_B']
STATES = {                     # (avenida, calle) en cada fase
    'MAIN_GREEN': ('GREEN', 'RED'), 'MAIN_YELLOW': ('YELLOW', 'RED'),
    'ALL_RED_A': ('RED', 'RED'), 'CROSS_GREEN': ('RED', 'GREEN'),
    'CROSS_YELLOW': ('RED', 'YELLOW'), 'ALL_RED_B': ('RED', 'RED'),
}
FIXED = {'MAIN_YELLOW': 3.0, 'ALL_RED_A': 1.0, 'CROSS_YELLOW': 3.0, 'ALL_RED_B': 1.0}
LOST = 8.0                      # tiempo perdido por ciclo (amarillos + todo rojo)
WEIGHT = {'BAJA': 1, 'MEDIA': 2, 'ALTA': 4}


def desired_cycle(main_level, cross_level):
    """Ciclo (s) que la interseccion quiere segun la demanda de sus dos accesos."""
    s = WEIGHT[main_level] + WEIGHT[cross_level]
    return int(max(40, min(90, 30 + 6 * s)))


def green_time(which, main_level, cross_level, cycle, min_green, max_green):
    """Verde (s) de 'main' o 'cross': reparto proporcional a los pesos, acotado."""
    wm, wc = WEIGHT[main_level], WEIGHT[cross_level]
    w = wm if which == 'main' else wc
    g = (cycle - LOST) * w / (wm + wc)
    return float(max(min_green, min(max_green, g)))


def next_phase_index(idx):
    """Devuelve el indice de la siguiente fase en el ciclo."""
    return (idx + 1) % len(PHASES)


def phase_duration(name, main_green, cross_green):
    """Devuelve la duracion en segundos de la fase indicada."""
    if name == 'MAIN_GREEN':
        return float(main_green)
    if name == 'CROSS_GREEN':
        return float(cross_green)
    return FIXED[name]


def should_gap_out(phase_name, elapsed, min_green, main_n, cross_n,
                   enabled=True, mine_max=1, other_min=4):
    """
    Decide si hay que cortar el verde.

    Se corta si la via con verde quedo libre (<= mine_max), la otra acumula
    >= other_min vehiculos y ya paso min_green.
    """
    if not enabled or phase_name not in ('MAIN_GREEN', 'CROSS_GREEN'):
        return False
    if elapsed < min_green:
        return False
    mine, other = ((main_n, cross_n) if phase_name == 'MAIN_GREEN'
                   else (cross_n, main_n))
    return mine <= mine_max and other >= other_min


def emergency_states(target_access, was_green, elapsed, yellow_duration=1.25):
    """
    Calcula (main_state, cross_state, remaining) durante prioridad de ambulancia.

    Si la via solicitada estaba en ROJO, pasa por AMARILLO (1.25 s) antes de VERDE.
    """
    in_yellow = (not was_green) and (elapsed < yellow_duration)
    active = 'YELLOW' if in_yellow else 'GREEN'
    rem = float(max(0.0, yellow_duration - elapsed)) if in_yellow else 0.0
    if target_access == 'cross':
        return ('RED', active, rem)
    return (active, 'RED', rem)
