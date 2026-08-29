0.1.0
-----

* New: SpO2 estimation, ported from the Maxim MAXREFDES117# algorithm
* New: read-spo2.py example
* Repackage to hatch/pyproject.toml
* Bugfix: fix typo in LEDModeAdapter decode

0.0.5
-----

* Bugfix: fix off-by-one error in sample average bitmask

0.0.4
-----

* Bugfix: fix timeout bug in get_temperature(), requires i2cdevice>=0.0.7

0.0.3
-----

* Bugfix: support 0 init value of MODE_CONFIG register

0.0.2
-----

* Port to i2cdevice>=0.0.6 set/get API

0.0.1
-----

* Initial Release
