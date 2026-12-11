"""Step 3: simulated smart meter (no hardware needed).
Replays the Kaggle hourly data into the database, one new reading every few seconds,
stamped with the CURRENT time. Keep this running in its own terminal.

Usage:  python simulator.py            (new reading every 5 seconds)
        python simulator.py 2          (every 2 seconds)"""
import os, random, sqlite3, sys, time
from datetime import datetime

import pandas as pd

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")
INTERVAL = float(sys.argv[1]) if len(sys.argv) > 1 else 5
KEEP_LAST = 2000     # keep the table small

data = pd.read_csv("data/hourly.csv", index_col=0, parse_dates=True)
rows = list(zip(data.index.strftime("%Y-%m-%d %H:%M:%S"), data["power_kw"]))

conn = sqlite3.connect(DB_PATH)
conn.execute("CREATE TABLE IF NOT EXISTS readings (id INTEGER PRIMARY KEY AUTOINCREMENT, "
             "ts TEXT, data_ts TEXT, power_kw REAL)")
conn.commit()

i = random.randrange(len(rows) - 5000)       # random starting point
print("Simulator running. Press Ctrl+C to stop.")
while True:
    data_ts, power = rows[i]
    conn.execute("INSERT INTO readings (ts, data_ts, power_kw) VALUES (?, ?, ?)",
                 (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), data_ts, float(power)))
    conn.execute("DELETE FROM readings WHERE id <= (SELECT MAX(id) FROM readings) - ?", (KEEP_LAST,))
    conn.commit()
    print(f"{datetime.now():%H:%M:%S}  new reading: {power:.3f} kW")
    i = (i + 1) % len(rows)
    time.sleep(INTERVAL)
