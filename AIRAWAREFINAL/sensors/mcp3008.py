import spidev
import time

class MCP3008:
    def __init__(self, bus=0, device=0):
        # Open SPI bus
        self.spi = spidev.SpiDev()
        self.spi.open(bus, device)
        self.spi.max_speed_hz = 1350000  # 1.35MHz (safe and stable)

    def read(self, channel):
        """
        Reads raw ADC value from channel (0-7)
        """
        if channel < 0 or channel > 7:
            raise ValueError("MCP3008 channel must be 0-7")

        r = self.spi.xfer2([1, (8 + channel) << 4, 0])
        adc_value = ((r[1] & 3) << 8) + r[2]
        return adc_value  # 0–1023
