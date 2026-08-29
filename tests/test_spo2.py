import math

import pytest
from i2cdevice import MockSMBus

from max30105.spo2 import (
    BUFFER_SIZE,
    SPO2,
    SPO2_TABLE,
    _div,
    heart_rate_and_oxygen_saturation,
)


class MockSMBusNoTimeout(MockSMBus):
    def write_i2c_block_data(self, i2c_address, register, values):
        # Prevent the reset bit from being written
        # simulating an immediate soft reset success
        if register == 0x09:
            values[0] &= ~0b01000000
        MockSMBus.write_i2c_block_data(self, i2c_address, register, values)


def pulse(dc, ac, bpm, phase=0.0, length=BUFFER_SIZE, sample_rate=25):
    """Synthesise a PPG waveform: fundamental plus a dicrotic notch harmonic."""
    samples = []
    for i in range(length):
        theta = 2 * math.pi * (bpm / 60.0) * (i / sample_rate) + phase
        samples.append(max(0, int(dc - ac * (math.sin(theta) + 0.35 * math.sin(2 * theta + 1.1)))))
    return samples


# Expected values captured from the Maxim/SparkFun C reference compiled and run
# on the same inputs: (ir_dc, ir_ac, red_dc, red_ac, bpm, spo2, heart_rate)
REFERENCE_CASES = [
    (95000, 900, 61000, 380, 75, 95, 75),
    (95000, 900, 61000, 460, 75, 90, 75),
    (30000, 90, 22000, 40, 62, 96, 62),
    (80000, 1200, 52000, 520, 45, 95, 45),
    (80000, 1200, 52000, 520, 150, 95, 150),
]


@pytest.mark.parametrize(("ir_dc", "ir_ac", "red_dc", "red_ac", "bpm", "spo2", "heart_rate"), REFERENCE_CASES)
def test_matches_c_reference(ir_dc, ir_ac, red_dc, red_ac, bpm, spo2, heart_rate):
    reading = heart_rate_and_oxygen_saturation(
        pulse(ir_dc, ir_ac, bpm),
        pulse(red_dc, red_ac, bpm, phase=0.05)
    )

    assert reading.spo2 == spo2
    assert reading.heart_rate == heart_rate


def test_flat_signal_is_unreadable():
    reading = heart_rate_and_oxygen_saturation([50000] * BUFFER_SIZE, [30000] * BUFFER_SIZE)

    assert reading.spo2 is None
    assert reading.heart_rate is None


def test_zero_signal_is_unreadable():
    reading = heart_rate_and_oxygen_saturation([0] * BUFFER_SIZE, [0] * BUFFER_SIZE)

    assert reading.spo2 is None
    assert reading.heart_rate is None


def test_short_buffer_is_unreadable():
    reading = heart_rate_and_oxygen_saturation([50000] * 4, [30000] * 4)

    assert reading.spo2 is None
    assert reading.heart_rate is None


def test_spo2_table():
    assert len(SPO2_TABLE) == 184
    assert max(SPO2_TABLE) == 100
    assert all(0 <= value <= 100 for value in SPO2_TABLE)


def test_div_truncates_toward_zero():
    assert _div(7, 2) == 3
    assert _div(-7, 2) == -3
    assert _div(7, -2) == -3
    assert _div(-7, -2) == 3


def test_add_samples_deinterleaves():
    spo2 = SPO2(None, buffer_size=4)
    spo2.add_samples([1, 2, 3, 4, 5, 6])

    assert list(spo2.red_buffer) == [1, 3, 5]
    assert list(spo2.ir_buffer) == [2, 4, 6]


def test_add_samples_ignores_trailing_sample():
    spo2 = SPO2(None, buffer_size=4)
    spo2.add_samples([1, 2, 3])

    assert list(spo2.red_buffer) == [1]
    assert list(spo2.ir_buffer) == [2]


def test_buffer_keeps_most_recent_samples():
    spo2 = SPO2(None, buffer_size=2)
    spo2.add_samples([1, 2, 3, 4, 5, 6])

    assert list(spo2.red_buffer) == [3, 5]
    assert list(spo2.ir_buffer) == [4, 6]
    assert spo2.buffer_full()


def test_no_reading_until_buffer_full():
    spo2 = SPO2(None, buffer_size=4)
    assert spo2.get_reading() is None

    spo2.add_samples([1, 2, 3, 4, 5, 6, 7, 8])
    assert spo2.get_reading() is not None


def test_reading_from_sensor_samples():
    from max30105 import MAX30105
    max30105 = MAX30105(i2c_dev=MockSMBusNoTimeout(1, default_registers={0x09: 0b00000111}))
    max30105.setup(leds_enable=2, sample_rate=100, sample_average=4)

    spo2 = SPO2(max30105)
    ir = pulse(95000, 900, 75)
    red = pulse(61000, 380, 75, phase=0.05)
    for red_sample, ir_sample in zip(red, ir):
        spo2.add_samples([red_sample, ir_sample])

    reading = spo2.get_reading()

    assert reading.spo2 == 95
    assert reading.heart_rate == 75
