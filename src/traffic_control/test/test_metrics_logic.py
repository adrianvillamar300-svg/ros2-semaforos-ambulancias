import pytest
from traffic_control.metrics_logic import identify_phase, wait_without_priority, worst_case_wait
from traffic_control.signal_logic import PHASES


def test_identifica_fases_con_color():
    assert PHASES[identify_phase('GREEN', 'RED', 'main')] == 'MAIN_GREEN'
    assert PHASES[identify_phase('RED', 'YELLOW', 'cross')] == 'CROSS_YELLOW'


def test_todo_rojo_depende_de_la_ultima_via_activa():
    assert PHASES[identify_phase('RED', 'RED', 'main')] == 'ALL_RED_A'
    assert PHASES[identify_phase('RED', 'RED', 'cross')] == 'ALL_RED_B'


def test_espera_cero_si_ya_tiene_verde():
    assert wait_without_priority('main', PHASES.index('MAIN_GREEN'), 12, 20, 20) == 0.0


def test_espera_en_verde_de_la_otra_via():
    # calle en verde con 10 s restantes; la avenida espera 10 + 3 (amarillo) + 1 (rojo)
    idx = PHASES.index('CROSS_GREEN')
    assert wait_without_priority('main', idx, 10, 20, 20) == pytest.approx(14.0)


def test_espera_desde_verde_propio_recien_terminado():
    # avenida en amarillo con 3 s: 3 + 1 (rojo A) + verde calle 25 + 3 + 1
    idx = PHASES.index('MAIN_YELLOW')
    assert wait_without_priority('cross', idx, 3, 20, 25) == pytest.approx(4.0)
    assert wait_without_priority('main', idx, 3, 20, 25) == pytest.approx(3 + 1 + 25 + 3 + 1)


def test_nunca_supera_el_peor_caso():
    for idx in range(6):
        w = wait_without_priority('main', idx, 3.0, 30, 15)
        assert w <= worst_case_wait('main', 30, 15) + 3.0
