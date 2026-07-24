"""
Fuel Secure Fire Guard System
------------------------------
Raspberry Pi 4B based fuel dispensing monitor.

Concept:
- A hall-effect flow sensor (YF-S201 type) is mounted on the fuel dispensing
  neck. Every rotation of the internal turbine generates a fixed number of
  pulses per litre (calibration factor).
- The Pi counts pulses on a GPIO interrupt, converts them to flow rate
  (L/min) and cumulative volume (L), and:
    1. Prints live calibration + reading data to the terminal / desktop.
    2. Pushes the same values to a 16x2 I2C LCD in real time.
- This live volume reading is what allows comparison against the
  claimed/paid volume to flag under-delivery or fuel adulteration.

Hardware:
- Raspberry Pi 4B
- YF-S201 hall-effect flow sensor  -> signal wire on GPIO 17 (BCM)
- 16x2 LCD with PCF8574 I2C backpack -> I2C bus 1 (SDA/SCL), addr 0x27

Author: Karthik
"""

import time
import signal
import sys
from datetime import datetime

import RPi.GPIO as GPIO
from RPLCD.i2c import CharLCD

# ---------------------------------------------------------------------------
# CONFIGURATION / CALIBRATION
# ---------------------------------------------------------------------------
FLOW_SENSOR_PIN = 17          # BCM numbering, change to match your wiring
LCD_I2C_ADDRESS = 0x27        # run `i2cdetect -y 1` to confirm, some boards use 0x3F
LCD_COLS = 16
LCD_ROWS = 2

# YF-S201 datasheet calibration factor: pulses per second / 7.5 = flow rate in L/min
# If your readings look off, recalibrate this using a measured-volume test
# (see calibrate() function below).
CALIBRATION_FACTOR = 7.5

DISPLAY_UPDATE_INTERVAL = 1.0   # seconds between LCD/terminal refreshes

# ---------------------------------------------------------------------------
# STATE
# ---------------------------------------------------------------------------
pulse_count = 0
total_volume_l = 0.0
flow_rate_lpm = 0.0
last_update_time = time.time()
lcd = None


def pulse_callback(channel):
    """ISR: fires once per turbine pulse from the flow sensor."""
    global pulse_count
    pulse_count += 1


def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(FLOW_SENSOR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    GPIO.add_event_detect(FLOW_SENSOR_PIN, GPIO.FALLING, callback=pulse_callback)


def setup_lcd():
    global lcd
    lcd = CharLCD(i2c_expander='PCF8574', address=LCD_I2C_ADDRESS,
                  port=1, cols=LCD_COLS, rows=LCD_ROWS,
                  charmap='A00', auto_linebreaks=True)
    lcd.clear()
    lcd.write_string("Fuel Guard v1.0")
    time.sleep(1.5)
    lcd.clear()


def calculate_flow(elapsed_seconds):
    """Convert pulses accumulated in `elapsed_seconds` into rate + volume."""
    global pulse_count, total_volume_l, flow_rate_lpm

    pulses = pulse_count
    pulse_count = 0  # reset for next window

    pulses_per_sec = pulses / elapsed_seconds if elapsed_seconds > 0 else 0
    flow_rate_lpm = pulses_per_sec / CALIBRATION_FACTOR  # L/min

    volume_this_interval = (flow_rate_lpm / 60.0) * elapsed_seconds
    total_volume_l += volume_this_interval

    return flow_rate_lpm, total_volume_l


def print_terminal_readout(flow_rate, total_volume):
    """Live readout on the Pi desktop terminal, similar to what the LCD shows."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] Flow Rate: {flow_rate:6.2f} L/min | "
          f"Total Dispensed: {total_volume:7.3f} L | "
          f"Calibration: {CALIBRATION_FACTOR} pulses/L/s")


def update_lcd(flow_rate, total_volume):
    lcd.cursor_pos = (0, 0)
    lcd.write_string(f"Rate:{flow_rate:5.2f}L/m ")
    lcd.cursor_pos = (1, 0)
    lcd.write_string(f"Vol: {total_volume:6.3f}L ")


def calibrate(measure_seconds=30):
    """
    Optional helper: run this once with a known container (e.g. exactly 1L)
    to verify/derive your real CALIBRATION_FACTOR.
    Dispense exactly 1 litre through the sensor while this runs, then compare
    pulse_count to CALIBRATION_FACTOR * 60 (approx) to correct the constant.
    """
    global pulse_count
    print(f"Calibration mode: dispense a KNOWN volume for {measure_seconds}s...")
    pulse_count = 0
    time.sleep(measure_seconds)
    print(f"Pulses counted: {pulse_count}")
    print("Compute your factor as: pulses_counted / known_volume_litres")


def cleanup(*_):
    print("\nShutting down Fuel Secure Fire Guard System...")
    if lcd:
        lcd.clear()
        lcd.write_string("System Off")
    GPIO.cleanup()
    sys.exit(0)


def main():
    global last_update_time

    setup_gpio()
    setup_lcd()
    signal.signal(signal.SIGINT, cleanup)

    print("=" * 60)
    print("Fuel Secure Fire Guard System - Live Monitoring")
    print(f"Calibration factor: {CALIBRATION_FACTOR} pulses/(L/s)")
    print("Press Ctrl+C to stop.")
    print("=" * 60)

    last_update_time = time.time()

    while True:
        time.sleep(DISPLAY_UPDATE_INTERVAL)
        now = time.time()
        elapsed = now - last_update_time
        last_update_time = now

        rate, total = calculate_flow(elapsed)
        print_terminal_readout(rate, total)
        update_lcd(rate, total)


if __name__ == "__main__":
    main()
