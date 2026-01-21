# sensors/bme280.py
"""
BME280 helper: tries I2C addresses 0x76 and 0x77 and returns an Adafruit BME280 object or None.
"""
try:
    import busio, board
    from adafruit_bme280 import basic as adafruit_bme280
except Exception:
    # If imports fail, we'll return None from init_bme280; callers should handle that.
    adafruit_bme280 = None

def init_bme280():
    if adafruit_bme280 is None:
        return None
    try:
        i2c = busio.I2C(board.SCL, board.SDA)
    except Exception:
        return None
    for addr in (0x76, 0x77):
        try:
            sensor = adafruit_bme280.Adafruit_BME280_I2C(i2c, address=addr)
            return sensor
        except Exception:
            continue
    return None
