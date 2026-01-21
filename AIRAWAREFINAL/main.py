"""
Main runner for AirAware (final + diagnostic, room-aware, GPIO-based).

- Robust MQ reading (read_raw / read_ppm)
- Uses PMS7003 on /dev/ttyS0
- Logs clean CSV rows aligned with csv_logger.py
- Supports multi-room logging (classroom / laboratory)
- Uses physical GPIO selector (GPIO17)
- Uses physical calibration switch (GPIO27)
- Uses physical system ARM switch (GPIO22)
- Prints MQ raw values ONCE for debugging
"""

import time
import threading
from pathlib import Path
import atexit

import RPi.GPIO as GPIO

from data.csv_logger import CSVLogger
from web.api import app as flask_app

# ---------------------------------------------------------------------
# GPIO CONFIG
# ---------------------------------------------------------------------
ROOM_GPIO = 17     # Room selector
CAL_GPIO  = 27     # Calibration switch
ARM_GPIO  = 22     # System ON/OFF (ARM switch)

GPIO.setmode(GPIO.BCM)
GPIO.setup(ROOM_GPIO, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(CAL_GPIO, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(ARM_GPIO, GPIO.IN, pull_up_down=GPIO.PUD_UP)

def detect_room():
    return "classroom" if GPIO.input(ROOM_GPIO) == GPIO.HIGH else "laboratory"

ROOM_NAME = detect_room()

if ROOM_NAME not in ("classroom", "laboratory"):
    raise ValueError("Invalid room detected")

atexit.register(GPIO.cleanup)

# ---------------------------------------------------------------------
# Paths & config
# ---------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).parent
CSV_PATH = PROJECT_ROOT / f"air_log_{ROOM_NAME}.csv"
csv_logger = CSVLogger(str(CSV_PATH))

READ_PERIOD_S = 1.0

print(f"[INFO] Room selected via GPIO: {ROOM_NAME}", flush=True)
print(f"[INFO] Logging to: {CSV_PATH}", flush=True)

# ---------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------
def fmt(v):
    return "—" if v is None else f"{v:.1f}"

# ---------------------------------------------------------------------
# PMS7003 helper
# ---------------------------------------------------------------------
def _open_pms_forced(port="/dev/ttyS0", baud=9600):
    try:
        from sensors.pms7003 import PMS7003
        p = PMS7003(port, baud)
        try:
            r = p.read_frame()
            print(f"[PMS] Opened {port}. Initial read: {r}", flush=True)
        except Exception:
            print(f"[PMS] Opened {port} (initial read failed)", flush=True)
        return p
    except Exception as e:
        print(f"[PMS] Failed to open {port}: {e}", flush=True)
        return None

# ---------------------------------------------------------------------
# Sensor loop
# ---------------------------------------------------------------------
def start_sensor_loop():
    def _loop():
        try:
            import board, busio, digitalio
            from adafruit_mcp3xxx.mcp3008 import MCP3008
            from adafruit_mcp3xxx.analog_in import AnalogIn
            from sensors.bme280 import init_bme280
            from sensors.mq135 import MQ135
            from sensors.mq7 import MQ7
        except Exception as e:
            print("Sensor libraries unavailable:", e, flush=True)
            return

        # ADC
        try:
            spi = busio.SPI(board.SCK, board.MOSI, board.MISO)
            cs = digitalio.DigitalInOut(board.D8)
            mcp = MCP3008(spi, cs)
            ch_mq135 = AnalogIn(mcp, 0)
            ch_mq7 = AnalogIn(mcp, 1)
        except Exception as e:
            print("ADC / MCP3008 setup failed:", e, flush=True)
            return

        mq135 = MQ135(lambda: ch_mq135.voltage)
        mq7 = MQ7(lambda: ch_mq7.voltage)

        print(f"[DEBUG] MQ135 R0 = {mq135.r0}", flush=True)
        print(f"[DEBUG] MQ7   R0 = {mq7.r0}", flush=True)

        bme = init_bme280()
        pms = _open_pms_forced()

        print(f"[WAIT] System armed switch is OFF", flush=True)

        printed_debug = False
        calibrating = False
        system_active = False

        while True:
            # ---------------- SYSTEM ARM SWITCH ----------------
            if GPIO.input(ARM_GPIO) == GPIO.HIGH:
                if not system_active:
                    system_active = True
                    print("[START] System armed — sensors active", flush=True)
            else:
                if system_active:
                    system_active = False
                    print("[STOP] System disarmed — sensors paused", flush=True)
                time.sleep(0.5)
                continue

            ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

            # ---------------- CALIBRATION SWITCH ----------------
            if GPIO.input(CAL_GPIO) == GPIO.LOW and not calibrating:
                time.sleep(2)
                if GPIO.input(CAL_GPIO) == GPIO.LOW:
                    calibrating = True
                    print("[CAL] Calibration started", flush=True)
                    mq135.calibrate(samples=40)
                    mq7.calibrate(samples=40)
                    print("[CAL] Calibration completed", flush=True)

            if calibrating and GPIO.input(CAL_GPIO) == GPIO.HIGH:
                calibrating = False
                print("[CAL] Calibration switch released", flush=True)

            # ---------------- MQ135 ----------------
            mq135_raw = mq135.read_raw()
            mq135_ppm = mq135.read_ppm()

            # ---------------- MQ7 ----------------
            mq7_raw = mq7.read_raw()
            mq7_ppm = mq7.read_ppm()

            if not printed_debug:
                print(f"RAW MQ135 → V={mq135_raw.get('v_mcp')} Rs={mq135_raw.get('rs')} ratio={mq135_raw.get('ratio')}", flush=True)
                print(f"RAW MQ7   → V={mq7_raw.get('v_mcp')} Rs={mq7_raw.get('rs')} ratio={mq7_raw.get('ratio')}", flush=True)
                printed_debug = True

            # ---------------- BME280 ----------------
            temp = hum = pres = None
            if bme:
                try:
                    temp = bme.temperature
                    hum = bme.relative_humidity
                    pres = bme.pressure
                except Exception:
                    pass

            # ---------------- PMS7003 ----------------
            pm25 = pm10 = None
            if pms:
                try:
                    pm = pms.read_frame()
                    if pm:
                        pm25 = pm.get("pm2_5_atm") or pm.get("pm2_5")
                        pm10 = pm.get("pm10_atm") or pm.get("pm10")
                except Exception:
                    pass

            row = {
                "ts": ts,
                "v135_mcp": mq135_raw.get("v_mcp"),
                "v135_ao": mq135_raw.get("v_ao"),
                "rs135": mq135_raw.get("rs"),
                "ratio135": mq135_raw.get("ratio"),
                "norm135": mq135_raw.get("norm"),
                "ppm135": mq135_ppm,
                "v7_mcp": mq7_raw.get("v_mcp"),
                "v7_ao": mq7_raw.get("v_ao"),
                "rs7": mq7_raw.get("rs"),
                "ratio7": mq7_raw.get("ratio"),
                "norm7": mq7_raw.get("norm"),
                "co_ppm": mq7_ppm,
                "tempC": temp,
                "humidity": hum,
                "pressure_hPa": pres,
                "pm25": pm25,
                "pm10": pm10,
            }

            print(
                f"[{ts} | {ROOM_NAME}] "
                f"CO₂={fmt(mq135_ppm)} ppm  CO={fmt(mq7_ppm)} ppm  "
                f"T={fmt(temp)}°C  H={fmt(hum)}%  "
                f"PM2.5={pm25 if pm25 is not None else '—'}  PM10={pm10 if pm10 is not None else '—'}",
                flush=True
            )

            try:
                csv_logger.append(row)
            except Exception as e:
                print("CSV append error:", e, flush=True)

            time.sleep(READ_PERIOD_S)

    threading.Thread(target=_loop, daemon=True).start()

# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------
if __name__ == "__main__":
    print("MAIN: starting Flask app (system waits for ARM switch)", flush=True)
    start_sensor_loop()
    flask_app.run(host="0.0.0.0", port=5000, threaded=True)
