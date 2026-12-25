"""reads the trial tables and gives every row an address."""
from pathlib import Path

import pandas as pd

TABLES = ["dm", "ae", "vs", "ex", "ds", "sv"]


def load_trial(folder="data"):
    trial = {}
    for name in TABLES:
        path = Path(folder) / f"{name}.xpt"
        if not path.exists():
            raise SystemExit("no data yet. run python get_data.py first.")
        table = pd.read_sas(path, format="xport", encoding="latin-1")

        # blanks come in as a mix of nan and empty text. i want one kind of blank.
        for column in table.columns:
            if not pd.api.types.is_numeric_dtype(table[column]):
                table[column] = table[column].astype(object).where(table[column].notna(), "")
        trial[name] = table

    # zero comes out of this file format as 0.000...5, so round it back to zero
    trial["ex"]["EXDOSE"] = trial["ex"]["EXDOSE"].round(3)

    # the address says which table, which patient and which row.
    # a query is useless if nobody can find the record it is about.
    for name, number in [("ae", "AESEQ"), ("vs", "VSSEQ"), ("ex", "EXSEQ"), ("sv", "VISITNUM")]:
        table = trial[name]
        table["address"] = name.upper() + ":" + table["USUBJID"] + ":" + table[number].map("{:g}".format, na_action="ignore").fillna("no number")
    return trial


def pick_sites(trial, sites):
    """keeps only the patients at these hospitals."""
    keep = trial["dm"].loc[trial["dm"]["SITEID"].isin(sites), "USUBJID"]
    return {name: table[table["USUBJID"].isin(keep)].reset_index(drop=True) for name, table in trial.items()}
