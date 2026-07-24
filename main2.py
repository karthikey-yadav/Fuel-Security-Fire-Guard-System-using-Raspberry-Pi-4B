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

Fire suppression:
- A flame sensor (IR flame detector, digital-out, e.g. KY-026 / generic
  LM393-based module) watches for flame near the dispensing point.
- On detection, the Pi drives a relay module (active-LOW, common 1/2/4
  channel boards) which switches a 5V/12V water pump (or a solenoid valve
  feeding a fixed water line) ON for a fixed suppression window, then OFF.
- All fire events are timestamped and logged to the terminal, and the LCD
  switches to a FIRE ALERT screen for the duration of the response.

Hardware:
- Raspberry Pi 4B
- YF-S201 hall-effect flow sensor  -> signal wire on GPIO 17 (BCM)
- 16x2 LCD with PCF8574 I2C backpack -> I2C bus 1 (SDA/SCL), addr 0x27
- Flame sensor (digital out)       -> GPIO 27 (BCM)
- Relay module (IN pin, active-LOW) -> GPIO 22 (BCM), driving a water pump/solenoid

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

# --- Fire detection / suppression -------------------------------------------------
FLAME_SENSOR_PIN = 27         # BCM numbering, digital-out flame sensor
RELAY_PIN = 22                # BCM numbering, drives the pump/solenoid relay
RELAY_ACTIVE_LOW = True       # most cheap relay boards trigger on LOW
FLAME_ACTIVE_LOW = True       # most flame sensor modules pull LOW when flame detected
WATER_RUN_SECONDS = 8         # how long the pump/solenoid stays on per trigger
FLAME_CONFIRM_READS = 3       # consecutive LOW reads required before triggering (debounce)
FLAME_POLL_INTERVAL = 0.1     # seconds between flame sensor polls

# ---------------------------------------------------------------------------
# STATE
# ---------------------------------------------------------------------------
pulse_count = 0
total_volume_l = 0.0
flow_rate_lpm = 0.0
last_update_time = time.time()
lcd = None
fire_active = False
water_off_at = 0.0


def pulse_callback(channel):
    """ISR: fires once per turbine pulse from the flow sensor."""
    global pulse_count
    pulse_count += 1


def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(FLOW_SENSOR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    GPIO.add_event_detect(FLOW_SENSOR_PIN, GPIO.FALLING, callback=pulse_callback)

    GPIO.setup(FLAME_SENSOR_PIN, GPIO.IN,
               pull_up_down=GPIO.PUD_UP if FLAME_ACTIVE_LOW else GPIO.PUD_DOWN)

    GPIO.setup(RELAY_PIN, GPIO.OUT)
    water_off()  # ensure pump/solenoid starts OFF


def water_on():
    GPIO.output(RELAY_PIN, GPIO.LOW if RELAY_ACTIVE_LOW else GPIO.HIGH)


def water_off():
    GPIO.output(RELAY_PIN, GPIO.HIGH if RELAY_ACTIVE_LOW else GPIO.LOW)


def flame_detected():
    """True if the flame sensor is currently reporting a flame."""
    state = GPIO.input(FLAME_SENSOR_PIN)
    return (state == GPIO.LOW) if FLAME_ACTIVE_LOW else (state == GPIO.HIGH)


def check_fire_and_respond():
    """
    Debounced flame check. If flame is confirmed, trigger the water
    system immediately and keep it on for WATER_RUN_SECONDS, extending
    the window if flame is still present when it would otherwise switch off.
    Returns True if a fire event is currently active (for LCD/terminal use).
    """
    global fire_active, water_off_at

    confirmed = True
    for _ in range(FLAME_CONFIRM_READS):
        if not flame_detected():
            confirmed = False
            break
        time.sleep(FLAME_POLL_INTERVAL)

    now = time.time()

    if confirmed:
        if not fire_active:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] !!! FLAME DETECTED - activating water system !!!")
            fire_active = True
        water_on()
        water_off_at = now + WATER_RUN_SECONDS  # keep extending while flame persists
        return True

    if fire_active and now >= water_off_at:
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] Flame cleared - water system OFF")
        water_off()
        fire_active = False

    return fire_active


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


def update_lcd_fire_alert():
    lcd.cursor_pos = (0, 0)
    lcd.write_string("!! FIRE ALERT !!")
    lcd.cursor_pos = (1, 0)
    lcd.write_string("Water System ON ")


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
    water_off()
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
    print(f"Fire response: water system runs {WATER_RUN_SECONDS}s per trigger")
    print("Press Ctrl+C to stop.")
    print("=" * 60)

    last_update_time = time.time()

    while True:
        # Flame check happens every loop tick (fast, debounced) so response
        # time isn't tied to the slower flow-display refresh interval.
        fire = check_fire_and_respond()

        time.sleep(DISPLAY_UPDATE_INTERVAL)
        now = time.time()
        elapsed = now - last_update_time
        last_update_time = now

        rate, total = calculate_flow(elapsed)
        print_terminal_readout(rate, total)

        if fire:
            update_lcd_fire_alert()
        else:
            update_lcd(rate, total)


if __name__ == "__main__":
    main()
