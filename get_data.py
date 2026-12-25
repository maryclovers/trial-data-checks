"""downloads the public pilot trial. run this once.

the data stays out of this repo. it belongs to CDISC, and PHUSE hosts a copy.
"""
from pathlib import Path
from urllib.request import urlopen

SOURCE = "https://raw.githubusercontent.com/phuse-org/phuse-scripts/master/data/sdtm/cdiscpilot01/"
TABLES = ["dm", "ae", "vs", "ex", "ds", "sv"]

folder = Path("data")
folder.mkdir(exist_ok=True)
for table in TABLES:
    target = folder / f"{table}.xpt"
    if not target.exists():
        print("downloading", table)
        target.write_bytes(urlopen(SOURCE + f"{table}.xpt").read())
print("done, the trial is in data/")
