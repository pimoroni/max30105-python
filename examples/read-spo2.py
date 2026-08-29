#!/usr/bin/env python

# NOTE! This code should not be used for medical diagnosis. It's
# for fun/novelty use only, so bear that in mind while using it.

import contextlib
import time

from max30105 import MAX30105, SPO2

max30105 = MAX30105()

# 100sps with 4x averaging gives the 25sps the algorithm expects
max30105.setup(leds_enable=2, sample_rate=100, sample_average=4)

max30105.set_led_pulse_amplitude(1, 12.5)
max30105.set_led_pulse_amplitude(2, 12.5)
max30105.set_led_pulse_amplitude(3, 0)

max30105.set_slot_mode(1, "red")
max30105.set_slot_mode(2, "ir")
max30105.set_slot_mode(3, "off")
max30105.set_slot_mode(4, "off")


def display_spo2(spo2, heart_rate):
    print("SpO2: {}  BPM: {}".format(
        "--" if spo2 is None else f"{spo2}%",
        "--" if heart_rate is None else heart_rate))


spo2 = SPO2(max30105)

print("""
NOTE! This code should not be used for medical diagnosis. It's
for fun/novelty use only, so bear that in mind while using it.

This example shows an estimate of your blood oxygen saturation
(SpO2) as a percentage, alongside your heart rate in BPM. Readings
are estimated from a 4 second window, so keep still and give it a
few seconds to settle. "--" means the signal was too poor to use.

It's best to hold the sensor against your fingertip (the fleshy side)
using a piece of wire or a rubber band looped through the mounting
holes on the breakout, as the sensor is very sensitive to small
movements and it's hard to hold your finger against the sensor with
even pressure.

If you're using your MAX30105 Breakout with Breakout Garden, then
we'd recommend using one of our Breakout Garden Extender Kits with
some female-to-female jumper jerky.

https://shop.pimoroni.com/products/breakout-garden-extender-kit
""")

delay = 10

print(f"Starting readings in {delay} seconds...\n")
time.sleep(delay)

with contextlib.suppress(KeyboardInterrupt):
    spo2.on_reading(display_spo2)
