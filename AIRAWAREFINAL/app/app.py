#!/usr/bin/env python3

import time
from sensors.pms7003 import PMS7003
from sensors.mq7 import MQ7
from sensors.mq135 import MQ135
from sensors.bme280 import BME280Sensor

def main():
    print("Starting AirAware system (MCP3008 version)...")

    pms = PMS7003()
    mq7 = MQ7(channel=0)
    mq135 = MQ135(channel=1)
    bme = BME280Sensor()

    while True:
        print("\n--- AirAware Sensor Readings ---")

        # PMS7003 Particle Sensor
        dust = pms.read()
        if dust:
            print("PM1.0:", dust["pm1_0"])
            print("PM2.5:", dust["pm2_5"])
            print("PM10:", dust["pm10"])
        else:
            print("PMS7003: No data")

        # MQ7 Carbon Monoxide
        print("MQ7 CO:", mq7.read_ppm(), "ppm")

        # MQ135 Air Quality
        print("MQ135 AQ:", mq135.read_ppm(), "ppm")

        # BME280 Climate Data
        climate = bme.read()
        print("Temperature:", climate["temperature"], "°C")
        print("Humidity:", climate["humidity"], "%")
        print("Pressure:", climate["pressure"], "hPa")

        time.sleep(2)

if __name__ == "__main__":
    main()
