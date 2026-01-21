#!/usr/bin/env python3
import time, json
from pathlib import Path

import board, busio, digitalio
from adafruit_mcp3xxx.mcp3008 import MCP3008
from adafruit_mcp3xxx.analog_in import AnalogIn

from sensors.mq135 import MQ135
from sensors.mq7 import MQ7

def main():
    spi = busio.SPI(clock=board.SCK, MISO=board.MISO, MOSI=board.MOSI)
    cs  = digitalio.DigitalInOut(board.D8)
    mcp = MCP3008(spi, cs)

    ch0 = AnalogIn(mcp, 0)
    ch1 = AnalogIn(mcp, 1)

    mq135 = MQ135(lambda: ch0.voltage)
    mq7   = MQ7(lambda: ch1.voltage)

    print("Calibrating MQ135 (keep sensor in clean air)...")
    r0_135 = mq135.calibrate(samples=80, delay=0.25)
    print("MQ135 R0 =", r0_135)

    print("Calibrating MQ7 (keep sensor in clean air)...")
    r0_7 = mq7.calibrate(samples=80, delay=0.25)
    print("MQ7 R0 =", r0_7)

    try:
        p = Path(__file__).resolve().parent / "data" / "mq_r0.json"
        print("Saved R0 file contents:")
        print(p.read_text())
    except Exception as e:
        print("Could not read saved R0 file:", e)

if __name__ == "__main__":
    main()
