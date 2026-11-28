"""Pruebas de la maquina de fases y del reparto de verde (sin ROS)."""
import itertools

import pytest
from traffic_control.signal_logic import (
    desired_cycle,
    emergency_states,
    FIXED,
    green_time,
    LOST,
    next_phase_index,
    phase_duration,
    PHASES,
    should_gap_out,
    STATES,
    WEIGHT,
)

LEVELS = list(WEIGHT)


def test_fase_secuencia_es_ciclica():
    idx = 0
    visited = []
    for _ in range(len(PHASES)):
        visited.append(PHASES[idx])
        idx = next_phase_index(idx)
    assert visited == PHASES
    assert idx == 0


def test_nunca_hay_dos_verdes_a_la_vez():
    for name, (main, cross) in STATES.items():
        assert not (main == 'GREEN' and cross == 'GREEN'), name


def test_amarillo_y_todo_rojo_separan_los_verdes():
    # despues de MAIN_GREEN debe venir amarillo y luego todo rojo antes del verde de la calle
    i = PHASES.index('MAIN_GREEN')
    assert PHASES[i + 1] == 'MAIN_YELLOW'
    assert PHASES[i + 2] == 'ALL_RED_A'
    assert PHASES[i + 3] == 'CROSS_GREEN'
    j = PHASES.index('CROSS_GREEN')
    assert PHASES[(j + 1) % 6] == 'CROSS_YELLOW'
    assert PHASES[(j + 2) % 6] == 'ALL_RED_B'


def test_tiempo_perdido_coincide_con_fases_fijas():
    assert sum(FIXED.values()) == LOST


@pytest.mark.parametrize('ml,cl', list(itertools.product(LEVELS, LEVELS)))
def test_ciclo_dentro_de_limites(ml, cl):
    assert 40 <= desired_cycle(ml, cl) <= 90


@pytest.mark.parametrize('ml,cl', list(itertools.product(LEVELS, LEVELS)))
def test_verdes_respetan_min_y_max(ml, cl):
    cycle = desired_cycle(ml, cl)
    for which in ('main', 'cross'):
        g = green_time(which, ml, cl, cycle, 8, 45)
        assert 8 <= g <= 45


def test_via_mas_cargada_recibe_mas_verde():
    cycle = desired_cycle('ALTA', 'BAJA')
    gm = green_time('main', 'ALTA', 'BAJA', cycle, 8, 45)
    gc = green_time('cross', 'ALTA', 'BAJA', cycle, 8, 45)
    assert gm > gc


def test_demanda_igual_reparte_igual():
    cycle = desired_cycle('MEDIA', 'MEDIA')
    assert green_time('main', 'MEDIA', 'MEDIA', cycle, 8, 45) == \
        green_time('cross', 'MEDIA', 'MEDIA', cycle, 8, 45)


def test_valores_conocidos_del_reparto():
    # ALTA/BAJA: ciclo 60 -> (60-8)*4/5 = 41.6 y (60-8)*1/5 = 10.4
    cycle = desired_cycle('ALTA', 'BAJA')
    assert cycle == 60
    assert green_time('main', 'ALTA', 'BAJA', cycle, 8, 45) == pytest.approx(41.6)
    assert green_time('cross', 'ALTA', 'BAJA', cycle, 8, 45) == pytest.approx(10.4)


def test_suma_de_fases_igual_al_ciclo_sin_recortes():
    cycle = desired_cycle('MEDIA', 'MEDIA')            # 54 s
    gm = green_time('main', 'MEDIA', 'MEDIA', cycle, 8, 45)
    gc = green_time('cross', 'MEDIA', 'MEDIA', cycle, 8, 45)
    total = sum(phase_duration(p, gm, gc) for p in PHASES)
    assert total == pytest.approx(cycle)


def test_min_green_se_aplica_aunque_el_reparto_sea_menor():
    cycle = desired_cycle('ALTA', 'BAJA')
    assert green_time('cross', 'ALTA', 'BAJA', cycle, 12, 45) == 12.0


def test_max_green_recorta_el_verde():
    cycle = desired_cycle('ALTA', 'BAJA')
    assert green_time('main', 'ALTA', 'BAJA', cycle, 8, 30) == 30.0


# ---------- gap-out ----------
def test_gap_out_corta_si_via_libre_y_otra_espera():
    assert should_gap_out('MAIN_GREEN', 10, 8, main_n=0, cross_n=6)
    assert should_gap_out('CROSS_GREEN', 10, 8, main_n=6, cross_n=1)


def test_gap_out_no_corta_antes_del_verde_minimo():
    assert not should_gap_out('MAIN_GREEN', 5, 8, main_n=0, cross_n=10)


def test_gap_out_no_corta_si_la_otra_via_tiene_pocos():
    assert not should_gap_out('MAIN_GREEN', 20, 8, main_n=0, cross_n=3)


def test_gap_out_no_corta_si_la_via_con_verde_sigue_ocupada():
    assert not should_gap_out('MAIN_GREEN', 20, 8, main_n=5, cross_n=10)


def test_gap_out_solo_en_fases_verdes():
    for name in ('MAIN_YELLOW', 'ALL_RED_A', 'CROSS_YELLOW', 'ALL_RED_B'):
        assert not should_gap_out(name, 50, 8, 0, 20)


def test_gap_out_deshabilitado():
    assert not should_gap_out('MAIN_GREEN', 20, 8, 0, 20, enabled=False)


def test_gap_out_umbrales_configurables():
    assert should_gap_out('MAIN_GREEN', 20, 8, 2, 3, mine_max=2, other_min=3)
    assert not should_gap_out('MAIN_GREEN', 20, 8, 2, 3, mine_max=1, other_min=3)


def test_emergencia_pasa_por_amarillo_si_via_solicitada_estaba_en_rojo():
    assert emergency_states('main', was_green=False, elapsed=0.5, yellow_duration=1.25) == \
        ('YELLOW', 'RED', 0.75)
    assert emergency_states('cross', was_green=False, elapsed=0.25, yellow_duration=1.25) == \
        ('RED', 'YELLOW', 1.0)


def test_emergencia_pasa_a_verde_tras_completar_amarillo():
    assert emergency_states('main', was_green=False, elapsed=1.25, yellow_duration=1.25) == \
        ('GREEN', 'RED', 0.0)


def test_emergencia_mantiene_verde_si_via_ya_estaba_en_verde():
    assert emergency_states('main', was_green=True, elapsed=0.0) == ('GREEN', 'RED', 0.0)
