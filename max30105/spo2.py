"""SpO2 and heart rate estimation for the MAX30105.

Ported from the Maxim MAXREFDES117# reference algorithm, by way of
https://github.com/sparkfun/SparkFun_MAX3010x_Sensor_Library/blob/master/src/spo2_algorithm.cpp

Copyright (C) 2015 Maxim Integrated Products, Inc., All Rights Reserved. (spo2_algorithm.h)
Copyright (C) 2016 Maxim Integrated Products, Inc., All Rights Reserved. (spo2_algorithm.cpp)

Permission is hereby granted, free of charge, to any person obtaining a
copy of this software and associated documentation files (the "Software"),
to deal in the Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included
in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL MAXIM INTEGRATED BE LIABLE FOR ANY CLAIM, DAMAGES
OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR
OTHER DEALINGS IN THE SOFTWARE.

Except as contained in this notice, the name of Maxim Integrated
Products, Inc. shall not be used except as stated in the Maxim Integrated
Products, Inc. Branding Policy.

The mere transfer of this software does not imply any licenses
of trade secrets, proprietary technology, copyrights, patents,
trademarks, maskwork rights, or any other form of intellectual
property whatsoever. Maxim Integrated Products, Inc. retains all
ownership rights.
"""
import time
from collections import deque, namedtuple

SAMPLE_RATE_HZ = 25
BUFFER_SIZE = SAMPLE_RATE_HZ * 4
MOVING_AVERAGE_SIZE = 4

MIN_THRESHOLD = 30
MAX_THRESHOLD = 60
MIN_PEAK_DISTANCE = 4
MAX_PEAKS = 15
MAX_RATIOS = 5

# SpO2 against the red/IR ratio x100, approximating
# -45.060 * ratio^2 / 10000 + 30.354 * ratio / 100 + 94.845
SPO2_TABLE = (
    95, 95, 95, 96, 96, 96, 97, 97, 97, 97, 97, 98, 98, 98, 98, 98, 99, 99, 99, 99, 99, 99, 99, 99, 100,
    100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 99,
    99, 99, 99, 99, 99, 99, 99, 98, 98, 98, 98, 98, 98, 97, 97, 97, 97, 96, 96, 96, 96, 95, 95, 95, 94,
    94, 94, 93, 93, 93, 92, 92, 92, 91, 91, 90, 90, 89, 89, 89, 88, 88, 87, 87, 86, 86, 85, 85, 84, 84,
    83, 82, 82, 81, 81, 80, 80, 79, 78, 78, 77, 76, 76, 75, 74, 74, 73, 72, 72, 71, 70, 69, 69, 68, 67,
    66, 66, 65, 64, 63, 62, 62, 61, 60, 59, 58, 57, 56, 56, 55, 54, 53, 52, 51, 50, 49, 48, 47, 46, 45,
    44, 43, 42, 41, 40, 39, 38, 37, 36, 35, 34, 33, 31, 30, 29, 28, 27, 26, 25, 23, 22, 21, 20, 19, 17,
    16, 15, 14, 12, 11, 10, 9, 7, 6, 5, 3, 2, 1, 0
)

Reading = namedtuple("Reading", ("spo2", "heart_rate"))


def _div(numerator, denominator):
    """Integer division truncating toward zero, as the C reference does."""
    quotient = abs(numerator) // abs(denominator)
    return -quotient if (numerator < 0) != (denominator < 0) else quotient


def _peaks_above_min_height(signal, min_height, max_peaks=MAX_PEAKS):
    """Locate up to max_peaks local maxima above min_height.

    Flat peaks are reported at their left edge.

    """
    locations = []
    size = len(signal)
    i = 1

    while i < size - 1:
        if signal[i] > min_height and signal[i] > signal[i - 1]:
            width = 1
            while i + width < size and signal[i] == signal[i + width]:
                width += 1
            # The reference reads one past the buffer here. Require a right edge.
            if i + width < size and signal[i] > signal[i + width] and len(locations) < max_peaks:
                locations.append(i)
                i += width + 1
            else:
                i += width
        else:
            i += 1

    return locations


def _remove_close_peaks(locations, signal, min_distance):
    """Drop the smaller of any pair of peaks closer together than min_distance."""
    locations = sorted(locations, key=lambda location: signal[location], reverse=True)

    kept = len(locations)
    i = -1
    while i < kept:
        previous_count = kept
        kept = i + 1
        for j in range(i + 1, previous_count):
            distance = locations[j] - (-1 if i == -1 else locations[i])
            if distance > min_distance or distance < -min_distance:
                locations[kept] = locations[j]
                kept += 1
        i += 1

    return sorted(locations[:kept])


def _find_peaks(signal, min_height, min_distance, max_peaks):
    locations = _peaks_above_min_height(signal, min_height, max_peaks)
    locations = _remove_close_peaks(locations, signal, min_distance)
    return locations[:max_peaks]


def heart_rate_and_oxygen_saturation(ir_buffer, red_buffer, sample_rate=SAMPLE_RATE_HZ):
    """Estimate SpO2 and heart rate from a window of red and IR samples.

    Returns a Reading, with either member None where the signal was too poor
    to produce a result.

    The thresholds and lookup table are tuned for BUFFER_SIZE samples at
    SAMPLE_RATE_HZ.

    Results match the C reference exactly. The one exception is strongly
    perfused signals, where that reference overflows int32 in the ratio
    calculation and this does not.

    :param ir_buffer: sequence of raw IR samples
    :param red_buffer: sequence of raw red samples, aligned with ir_buffer
    :param sample_rate: rate the samples were captured at, in Hz

    """
    buffer_length = min(len(ir_buffer), len(red_buffer))
    if buffer_length < MOVING_AVERAGE_SIZE + 2:
        return Reading(None, None)

    ir_mean = _div(sum(ir_buffer[:buffer_length]), buffer_length)

    # Invert so the peak finder locates the valleys of the pulse waveform
    signal = [-(sample - ir_mean) for sample in ir_buffer[:buffer_length]]

    for k in range(buffer_length - MOVING_AVERAGE_SIZE):
        signal[k] = _div(signal[k] + signal[k + 1] + signal[k + 2] + signal[k + 3], MOVING_AVERAGE_SIZE)

    threshold = _div(sum(signal), buffer_length)
    threshold = min(max(threshold, MIN_THRESHOLD), MAX_THRESHOLD)

    valleys = _find_peaks(signal, threshold, MIN_PEAK_DISTANCE, MAX_PEAKS)

    heart_rate = None
    if len(valleys) >= 2:
        peak_interval = _div(valleys[-1] - valleys[0], len(valleys) - 1)
        if peak_interval > 0:
            heart_rate = _div(sample_rate * 60, peak_interval)

    ratios = []
    for k in range(len(valleys) - 1):
        start, end = valleys[k], valleys[k + 1]
        if end - start <= 3:
            continue

        ir_dc_max = red_dc_max = -16777216
        ir_dc_max_index = red_dc_max_index = 0
        for i in range(start, end):
            if ir_buffer[i] > ir_dc_max:
                ir_dc_max, ir_dc_max_index = ir_buffer[i], i
            if red_buffer[i] > red_dc_max:
                red_dc_max, red_dc_max_index = red_buffer[i], i

        red_baseline = red_buffer[start] + _div((red_buffer[end] - red_buffer[start]) * (red_dc_max_index - start), end - start)
        red_ac = red_buffer[red_dc_max_index] - red_baseline

        ir_baseline = ir_buffer[start] + _div((ir_buffer[end] - ir_buffer[start]) * (ir_dc_max_index - start), end - start)
        # The reference samples IR at the red peak index here, not the IR one
        ir_ac = ir_buffer[red_dc_max_index] - ir_baseline

        numerator = (red_ac * ir_dc_max) >> 7
        denominator = (ir_ac * red_dc_max) >> 7

        if denominator > 0 and numerator != 0 and len(ratios) < MAX_RATIOS:
            ratios.append(_div(numerator * 100, denominator))

    ratio_average = 0
    if ratios:
        ratios.sort()
        middle = len(ratios) // 2
        ratio_average = _div(ratios[middle - 1] + ratios[middle], 2) if middle > 1 else ratios[middle]

    spo2 = None
    if 2 < ratio_average < len(SPO2_TABLE):
        spo2 = SPO2_TABLE[ratio_average]

    return Reading(spo2, heart_rate)


class SPO2:
    def __init__(self, max30105, buffer_size=BUFFER_SIZE, sample_rate=SAMPLE_RATE_HZ):
        """Initialise SpO2 estimation.

        The sensor should be set up for red and IR only, at an effective rate
        of sample_rate samples per second.

        :param max30105: Instance of a max30105 sensor to read from
        :param buffer_size: Number of samples to estimate from
        :param sample_rate: Effective sample rate of the sensor, in Hz

        """
        self.max30105 = max30105
        self.buffer_size = buffer_size
        self.sample_rate = sample_rate
        self.red_buffer = deque(maxlen=buffer_size)
        self.ir_buffer = deque(maxlen=buffer_size)

    def add_samples(self, samples):
        """Add interleaved red and IR samples, as returned by get_samples()."""
        for index in range(0, len(samples) - 1, 2):
            self.red_buffer.append(samples[index])
            self.ir_buffer.append(samples[index + 1])

    def buffer_full(self):
        """Return True once enough samples have been collected to estimate from."""
        return len(self.ir_buffer) == self.buffer_size

    def get_reading(self):
        """Return a Reading, or None until the buffer has filled."""
        if not self.buffer_full():
            return None

        return heart_rate_and_oxygen_saturation(
            list(self.ir_buffer),
            list(self.red_buffer),
            sample_rate=self.sample_rate
        )

    def on_reading(self, handler, delay=1.0):
        """Estimate SpO2 continuously and call a function with each result.

        :param handler: Function to call, should accept spo2 and heart_rate arguments
        :param delay: Seconds between calls to handler

        """
        last_update = time.time()

        while True:
            samples = self.max30105.get_samples()
            if samples is not None:
                self.add_samples(samples)

            t = time.time()
            if t - last_update >= delay:
                last_update = t
                reading = self.get_reading()
                if reading is not None and handler(reading.spo2, reading.heart_rate):
                    return

            time.sleep(1.0 / self.sample_rate)
