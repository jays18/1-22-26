# sensors/pms7003.py
import serial, struct

class PMS7003:
    FRAME_LEN = 32

    def __init__(self, port="/dev/ttyS0", baud=9600, timeout=1.0):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.ser = serial.Serial(port, baudrate=baud, timeout=timeout)

    def read_frame(self):
        # read until header 0x42 0x4d
        hdr = self.ser.read(1)
        if not hdr:
            return None
        if hdr != b'\x42':
            return None
        b2 = self.ser.read(1)
        if b2 != b'\x4d':
            return None

        rest = self.ser.read(self.FRAME_LEN - 2)
        if len(rest) != (self.FRAME_LEN - 2):
            return None

        frame = b'\x42\x4d' + rest
        # bytes 4..31 contain 28 bytes of data we can unpack
        try:
            data = struct.unpack(">HHHHHHHHHHHHHH", frame[4:4+28])
            return {
                "pm1_cf1": data[0],
                "pm2_5_cf1": data[1],
                "pm10_cf1": data[2],
                "pm1_atm": data[3],
                "pm2_5_atm": data[4],
                "pm10_atm": data[5],
                "particles_0_3": data[6],
                "particles_0_5": data[7],
                "particles_1_0": data[8],
                "particles_2_5": data[9],
                "particles_5_0": data[10],
                "particles_10": data[11]
            }
        except Exception:
            return None
