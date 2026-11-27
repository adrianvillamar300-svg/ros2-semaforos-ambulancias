"""Calculo (sin ROS) de cuanto habria esperado la ambulancia sin prioridad."""
from traffic_control.signal_logic import FIXED, phase_duration, PHASES


def identify_phase(main_state, cross_state, last_active):
    """
    Devuelve el indice de fase a partir de los colores publicados.

    En (RED, RED) el mensaje no distingue ALL_RED_A de ALL_RED_B, asi que se usa
    la ultima via que tuvo luz verde/amarilla ('main' o 'cross').
    """
    table = {('GREEN', 'RED'): 'MAIN_GREEN', ('YELLOW', 'RED'): 'MAIN_YELLOW',
             ('RED', 'GREEN'): 'CROSS_GREEN', ('RED', 'YELLOW'): 'CROSS_YELLOW'}
    name = table.get((main_state, cross_state))
    if name is None:
        name = 'ALL_RED_A' if last_active == 'main' else 'ALL_RED_B'
    return PHASES.index(name)


def wait_without_priority(axis, phase_idx, phase_remaining, main_green, cross_green):
    """
    Calcula la espera de la ambulancia si NO hubiera prioridad.

    Segundos que esperaria en 'main' o 'cross', a partir de la fase en curso
    y su tiempo restante.
    """
    target = PHASES.index('MAIN_GREEN' if axis == 'main' else 'CROSS_GREEN')
    if phase_idx == target:
        return 0.0
    wait = max(0.0, float(phase_remaining))
    i = (phase_idx + 1) % len(PHASES)
    while i != target:
        wait += phase_duration(PHASES[i], main_green, cross_green)
        i = (i + 1) % len(PHASES)
    return wait


def worst_case_wait(axis, main_green, cross_green):
    """Espera maxima posible: la ambulancia llega justo cuando su via acaba de ponerse en rojo."""
    other_green = cross_green if axis == 'main' else main_green
    return other_green + sum(FIXED.values())
