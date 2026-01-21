# data/csv_logger.py
import os
import csv

# ---------------------------------------------------------------------
# CSV HEADER (MUST MATCH main.py + api.py + forecast scripts)
# ---------------------------------------------------------------------
CSV_HEADER = [
    "ts",

    # Room identifier (NEW)
    "room",

    # MQ-135 (CO₂ equivalent)
    "v135_mcp",
    "v135_ao",
    "rs135",
    "ratio135",
    "norm135",
    "ppm135",

    # MQ-7 (CO)
    "v7_mcp",
    "v7_ao",
    "rs7",
    "ratio7",
    "norm7",
    "co_ppm",

    # Environment (BME280)
    "tempC",
    "humidity",
    "pressure_hPa",

    # PMS7003
    "pm25",
    "pm10",
]


class CSVLogger:
    """
    CSV logger with multi-room support.
    """

    def __init__(self, path: str):
        self.path = path

        # Ensure directory exists
        d = os.path.dirname(self.path)
        if d:
            os.makedirs(d, exist_ok=True)

        self._ensure_header()

    # ---------------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------------
    def _ensure_header(self):
        """
        Create CSV with correct header if file does not exist
        or is empty.
        """
        if not os.path.exists(self.path) or os.path.getsize(self.path) == 0:
            with open(self.path, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADER)

    # ---------------------------------------------------------------
    # Write
    # ---------------------------------------------------------------
    def append(self, row_dict: dict):
        """
        Append a single row using CSV_HEADER order.
        Missing keys are written as empty strings.
        """
        row = [row_dict.get(col, "") for col in CSV_HEADER]

        with open(self.path, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(row)

    # ---------------------------------------------------------------
    # Read helpers
    # ---------------------------------------------------------------
    def latest(self, room: str | None = None):
        """
        Return the latest CSV row as a dict.
        If room is specified, returns the latest row for that room only.
        """
        if not os.path.exists(self.path):
            return None

        last = None
        with open(self.path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if room and row.get("room") != room:
                    continue
                last = row
        return last

    def read_all(self, room: str | None = None):
        """
        Read all rows.
        If room is specified, only rows for that room are returned.
        """
        if not os.path.exists(self.path):
            return []

        rows = []
        with open(self.path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if room and row.get("room") != room:
                    continue
                rows.append(row)
        return rows
