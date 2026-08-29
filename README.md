# MAX30105 - Heart Rate, Oximeter, Smoke Sensor

[![Build Status](https://img.shields.io/github/actions/workflow/status/pimoroni/max30105-python/test.yml?branch=main)](https://github.com/pimoroni/max30105-python/actions/workflows/test.yml)
[![Coverage Status](https://coveralls.io/repos/github/pimoroni/max30105-python/badge.svg?branch=main)](https://coveralls.io/github/pimoroni/max30105-python?branch=main)
[![PyPi Package](https://img.shields.io/pypi/v/max30105.svg)](https://pypi.python.org/pypi/max30105)
[![Python Versions](https://img.shields.io/pypi/pyversions/max30105.svg)](https://pypi.python.org/pypi/max30105)

The MAX30105 is a precision optical sensor that can be used to measure heart rate, pulse oximetry (SPO2 / blood oxygen saturation), and smoke (and other particles).

## Installing

### Full install (recommended):

We've created an easy installation script that will install all pre-requisites and get your MAX30105
up and running with minimal efforts. To run it, fire up Terminal which you'll find in Menu -> Accessories -> Terminal
on your Raspberry Pi desktop, as illustrated below:

![Finding the terminal](http://get.pimoroni.com/resources/github-repo-terminal.png)

In the new terminal window type the command exactly as it appears below (check for typos) and follow the on-screen instructions:

```bash
git clone https://github.com/pimoroni/max30105-python
cd max30105-python
./install.sh
```

**Note** Libraries will be installed in the "pimoroni" virtual environment, you will need to activate it to run examples:

```
source ~/.virtualenvs/pimoroni/bin/activate
```

### Development:

If you want to contribute, or like living on the edge of your seat by having the latest code, you can install the development version like so:

```bash
git clone https://github.com/pimoroni/max30105-python
cd max30105-python
./install.sh --unstable
```

The install script should do it for you, but in some cases you might have to enable the i2c bus.

On a Raspberry Pi you can do that like so:

```
sudo raspi-config nonint do_i2c 0
```

## Usage

### Heart rate

```python
from max30105 import MAX30105, HeartRate

max30105 = MAX30105()
max30105.setup(leds_enable=2)

hr = HeartRate(max30105)
hr.on_beat(lambda beat, bpm, bpm_avg: print(bpm_avg))
```

### SpO2

SpO2 is estimated from a four second window of red and IR samples, using the
Maxim MAXREFDES117# algorithm. The sensor should be set up for red and IR at an
effective 25 samples per second:

```python
from max30105 import MAX30105, SPO2

max30105 = MAX30105()
max30105.setup(leds_enable=2, sample_rate=100, sample_average=4)

spo2 = SPO2(max30105)
spo2.on_reading(lambda spo2, heart_rate: print(spo2, heart_rate))
```

Either value is `None` where the signal was too poor to estimate from. To drive
the buffer yourself, feed `get_samples()` output to `add_samples()` and call
`get_reading()`.

See [examples](examples/) for more.

## Important!

**This code should not be used for medical diagnosis, as the basis for a real smoke or fire detector, or in life-critical situations. It's for fun/novelty use only, so bear that in mind while using it.**

The SpO2 figure is uncalibrated and not a medical measurement.
