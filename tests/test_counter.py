from custom_components.varta_pulse_neo_local.counter import CONFIRM_READINGS, CounterGuard


def test_accepts_plausible_increase():
    guard = CounterGuard()
    assert guard.update(1000, 0) == 1000
    assert guard.update(1010, 10) == 1010


def test_ignores_drop_to_zero():
    guard = CounterGuard()
    guard.update(2_097_018, 0)
    assert guard.update(0, 10) == 2_097_018
    assert guard.update(2_097_020, 20) == 2_097_020


def test_ignores_jump():
    guard = CounterGuard()
    guard.update(1000, 0)
    # 10 kWh in 10 s would be 3.6 MW
    assert guard.update(11_000, 10) == 1000


def test_accepts_new_baseline_after_confirmation():
    guard = CounterGuard()
    guard.update(2_097_018, 0)
    for i in range(CONFIRM_READINGS - 1):
        assert guard.update(5 + i, 10 * (i + 1)) == 2_097_018
    assert guard.update(5 + CONFIRM_READINGS - 1, 10 * CONFIRM_READINGS) == 5 + CONFIRM_READINGS - 1


def test_none_keeps_last_value():
    guard = CounterGuard()
    assert guard.update(None, 0) is None
    guard.update(5, 1)
    assert guard.update(None, 2) == 5
