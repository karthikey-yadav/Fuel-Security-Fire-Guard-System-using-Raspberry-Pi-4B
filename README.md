# Fuel Secure Fire Guard System

A Raspberry Pi 4B based system to detect fuel dispensing fraud (short-delivery /
adulteration at fuel pumps) by measuring actual dispensed volume in real time,
built as a low-cost embedded monitoring prototype.

## Problem

Fake/adulterated fuel and short-delivery at pumps is a widespread issue.
This project provides an independent, tamper-resistant way to verify how
much fuel actually passed through the nozzle, using hardware sensing rather
than trusting the pump's own display.

## How it works

1. A hall-effect flow sensor is fitted on the dispensing neck (prototyped
   here on a bottle to simulate a fuel container/nozzle path).
2. Each rotation of the sensor's internal turbine generates pulses,
   captured by the Raspberry Pi via a GPIO interrupt.
3. Pulses are converted to flow rate (L/min) and cumulative volume (L)
   using a calibration factor.
4. Live readings are:
   - Printed to the Pi's terminal/desktop for logging.
   - Displayed in real time on a 16x2 I2C LCD screen mounted on the unit.
5. The measured volume can be compared against the claimed/paid volume to
   flag discrepancies.

## Fire detection + suppression

The "Fire Guard" half of the system watches for flame near the dispensing
point and responds automatically:

1. A digital-out flame sensor is polled continuously (debounced over a few
   consecutive reads to avoid false triggers from reflections/glare).
2. On a confirmed flame, the Pi drives a relay module, which switches a
   water pump (or a solenoid valve on a pressurised line) ON.
3. The water system stays on for a fixed window (default 8s) and keeps
   extending that window as long as flame is still detected, then shuts off
   automatically once the flame clears.
4. The LCD switches to a `FIRE ALERT` screen for the duration, and every
   trigger/clear event is timestamped in the terminal log.

## Hardware

| Component | Role |
|---|---|
| Raspberry Pi 4B | Main controller |
| Hall-effect flow sensor (YF-S201 type) | Measures fuel flow via pulse output |
| 16x2 LCD (I2C / PCF8574 backpack) | Live on-device readout |
| Flame sensor (digital-out IR type) | Detects fire near dispensing point |
| Relay module (active-LOW) | Switches water pump/solenoid on flame detection |
| Water pump or solenoid valve | Fire suppression actuator |
| Jumper wires, power regulation module | Wiring + power delivery |

## Wiring

- Flow sensor signal -> GPIO 17 (BCM), pulled up internally
- Flow sensor VCC/GND -> 5V / GND
- LCD -> I2C bus 1 (SDA/SCL), default address `0x27` (confirm with `i2cdetect -y 1`)
- Flame sensor digital-out -> GPIO 27 (BCM), pulled up internally
- Relay IN pin -> GPIO 22 (BCM)
- Relay COM/NO -> water pump/solenoid power line (pump on its own supply, not the Pi's)

## Setup

```bash
sudo apt-get install -y i2c-tools python3-smbus
pip3 install -r requirements.txt
python3 main.py
```

## Calibration

The default calibration factor (7.5 pulses per second per L/min) is the
standard YF-S201 datasheet value. To verify it on your specific sensor,
dispense a known volume (e.g. exactly 1 litre) while running the
`calibrate()` helper in `main.py` and adjust `CALIBRATION_FACTOR`
accordingly.

## Status

Started as a fake-fuel/short-delivery detection tool; the same hardware and
monitoring loop is being extended to add fire/hazard safety monitoring
around the dispensing point.
