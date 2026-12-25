"""downloads the public pilot trial. run this once.

the data stays out of this repo. it comes from CDISC, and PHUSE hosts a copy.
the long code in the address is one fixed version, so the numbers in the README can be repeated.
"""
from pathlib import Path
from urllib.request import urlopen

import pandas as pd

VERSION = "398a6d33ced9359ffb58c46650a6d488811176b1"
SOURCE = f"https://raw.githubusercontent.com/phuse-org/phuse-scripts/{VERSION}/data/sdtm/cdiscpilot01/"
ROWS = {'dm': 306, 'ae': 1191, 'vs': 29643, 'ex': 591, 'ds': 596, 'sv': 3559}

folder = Path("data")
folder.mkdir(exist_ok=True)
for table, expected in ROWS.items():
    target = folder / f"{table}.xpt"
    if not target.exists():
        print("downloading", table)
        target.write_bytes(urlopen(SOURCE + f"{table}.xpt", timeout=120).read())
    rows = len(pd.read_sas(target, format="xport"))
    if rows != expected:
        target.unlink()
        raise SystemExit(f"{table} has {rows} rows and should have {expected}. run this again.")
print("done, the trial is in data/")
