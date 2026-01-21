# sensors/mq7.py
"""
MQ7 helper aligned with AirAware (save_test.txt).

Matches logic in your main script:
  - VCC = 3.3V (MCP3008 reference)
  - AO = MCP_voltage / DIVIDER_SCALE
  - Rs from AO using RL=10k
  - Ratio = Rs/R0
  - Norm = Ratio / CLEAN_AIR_RATIO_MQ7
  - CO ppm = CO_A * (ratio ** CO_B)

Calibration:
  R0 = average(Rs) / CLEAN_AIR_RATIO_MQ7
  saved in data/mq_r0.json as "R0_MQ7"
"""
import json
import time
from pathlib import Path

class MQ7:
    # --- Constants from your save_test.txt ---
    RL_OHMS = 10000.0
    VREF = 3.3
    DIVIDER_SCALE = 2.0 / (1.0 + 2.0)      # 0.667
    CLEAN_AIR_RATIO_MQ7 = 27.0

    # PPM curve (your AirAware constants)
    CO_A = 1000
    CO_B = -1.5

    def __init__(self, voltage_func, r0=None, r0_path=None):
        if not callable(voltage_func):
            raise ValueError("voltage_func must be callable")
        self._voltage = voltage_func
        self._r0 = r0

        # Default path = project_root/data/mq_r0.json
        if r0_path is None:
            here = Path(__file__).resolve().parent.parent
            self._r0_path = here / "data" / "mq_r0.json"
        else:
            self._r0_path = Path(r0_path)

        self._load_r0()

    # ---------------- R0 Handling ----------------

    def _load_r0(self):
        try:
            if self._r0_path.exists():
                obj = json.loads(self._r0_path.read_text())
                v = obj.get("R0_MQ7")
                if v is not None:
                    self._r0 = float(v)
        except Exception:
            pass

    def _save_r0(self):
        try:
            d = {}
            if self._r0_path.exists():
                try:
                    d = json.loads(self._r0_path.read_text())
                except Exception:
                    d = {}

            d["R0_MQ7"] = float(self._r0)
            self._r0_path.parent.mkdir(parents=True, exist_ok=True)
            self._r0_path.write_text(json.dumps(d, indent=2))
        except Exception:
            pass

    # ---------------- Core Readings ----------------

    def read_voltage_mcp(self):
        """Raw MCP3008 voltage reading."""
        try:
            return float(self._voltage())
        except Exception:
            return None

    def compute_ao(self, v_mcp):
        """Upscale MCP voltage to AO voltage using divider."""
        if v_mcp is None:
            return None
        return v_mcp / self.DIVIDER_SCALE

    def compute_rs(self, v_ao):
        """Rs formula used in save_test.txt."""
        if v_ao is None or v_ao <= 0:
            return None
        v = max(0.001, min(v_ao, self.VREF - 0.001))
        return self.RL_OHMS * (self.VREF - v) / v

    def read_raw(self):
        v_mcp = self.read_voltage_mcp()
        v_ao  = self.compute_ao(v_mcp)
        rs    = self.compute_rs(v_ao)

        ratio = (rs / self._r0) if (rs and self._r0) else None
        norm  = (ratio / self.CLEAN_AIR_RATIO_MQ7) if ratio else None

        return {
            "v_mcp": v_mcp,
            "v_ao":  v_ao,
            "rs":    rs,
            "ratio": ratio,
            "norm":  norm,
            "co_ppm": None,
        }

    # ---------------- PPM Calculation ----------------

    def read_ppm(self):
        if not self._r0:
            return None
        r = self.read_raw()
        ratio = r.get("ratio")
        if ratio is None or ratio <= 0:
            return None
        return float(self.CO_A * (ratio ** self.CO_B))

    def read(self):
        r = self.read_raw()
        r["co_ppm"] = self.read_ppm()
        return r

    # ---------------- Calibration ----------------

    def calibrate(self, samples=40, delay=0.25):
        """
        Clean-air calibration matches save_test.txt:

        R0 = (average(Rs) / CLEAN_AIR_RATIO_MQ7)
        """
        rs_vals = []

        for _ in range(samples):
            v_mcp = self.read_voltage_mcp()
            v_ao  = self.compute_ao(v_mcp)
            rs    = self.compute_rs(v_ao)
            if rs:
                rs_vals.append(rs)
            time.sleep(delay)

        if not rs_vals:
            return None

        avg_rs = sum(rs_vals) / len(rs_vals)
        self._r0 = avg_rs / self.CLEAN_AIR_RATIO_MQ7
        self._save_r0()
        return self._r0

    @property
    def r0(self):
        return self._r0
