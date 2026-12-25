"""the checks. each one is a question a data coordinator would ask.

every function takes the trial and returns a list of queries.
a query never changes the data. the hospital answers it.
"""
import json
from pathlib import Path
from statistics import median

import pandas as pd

SETTINGS = json.loads((Path(__file__).parent / "settings.json").read_text())

# outside these, i would ask no matter who the patient is
HUMAN_LIMITS = {
    "SYSBP": (70, 220), "DIABP": (35, 130), "PULSE": (35, 160),
    "TEMP": (33, 42), "WEIGHT": (30, 200), "HEIGHT": (120, 210),
}

# the high dose group starts and finishes on 54 mg, so both doses are right for them
DOSES_FOR = {"Placebo": {0}, "Xanomeline Low Dose": {54}, "Xanomeline High Dose": {54, 81}}


def query(rule, row, addresses, question):
    return {"rule": rule, "patient": row["USUBJID"], "addresses": list(addresses), "question": question}


def day(value):
    """2013-05-18T11:45 becomes 2013-05-18. half dates like 2013 come back empty."""
    return value[:10] if len(value) >= 10 else ""


def event_ends_before_it_starts(trial):
    found = []
    for _, row in trial["ae"].iterrows():
        start, end = day(row["AESTDTC"]), day(row["AEENDTC"])
        if start and end and end < start:
            found.append(query("event ends before it starts", row, [row["address"]],
                f"{row['AETERM'].capitalize()} starts {start} and ends {end}. Please confirm both dates."))
    return found


def event_ends_after_last_contact(trial):
    """nobody can know an event ended after the last day anyone spoke to the patient."""
    found = []
    last_seen = trial["dm"].set_index("USUBJID")["RFPENDTC"]
    for _, row in trial["ae"].iterrows():
        end, last = day(row["AEENDTC"]), day(last_seen[row["USUBJID"]])
        if end and last and end > last:
            found.append(query("event ends after last contact", row, [row["address"]],
                f"{row['AETERM'].capitalize()} ends {end} and the last contact with the patient was {last}. Please confirm the end date."))
    return found


def recovered_without_end_date(trial):
    found = []
    for _, row in trial["ae"].iterrows():
        if row["AEOUT"] == "RECOVERED/RESOLVED" and not row["AEENDTC"]:
            found.append(query("recovered without an end date", row, [row["address"]],
                f"{row['AETERM'].capitalize()} is marked recovered with no end date. Please add the date it ended."))
    return found


def same_event_twice(trial):
    """same event, same dates, same severity, and also seen on the same day.

    one event followed over several visits gets one row per visit in this trial.
    those rows are updates and i leave them alone.
    """
    found = []
    events = trial["ae"]
    same = ["USUBJID", "AETERM", "AESTDTC", "AEENDTC", "AESEV", "AEOUT", "AEDTC"]
    for _, rows in events[events.duplicated(same, keep=False)].groupby(same):
        first = rows.iloc[0]
        found.append(query("same event twice", first, rows["address"],
            f"{first['AETERM'].capitalize()} starting {first['AESTDTC']} is entered {len(rows)} times. Is this one event?"))
    return found


def visits_out_of_order(trial):
    """planned visits only. extra visits get a number like 1.1 after the fact, so their order means nothing."""
    found = []
    visits = trial["sv"].sort_values(["USUBJID", "VISITNUM"])
    planned = visits[(visits["VISITNUM"] % 1 == 0) & (visits["VISITNUM"] < 200)]
    for _, rows in planned.groupby("USUBJID"):
        for (_, before), (_, after) in zip(rows.iloc[:-1].iterrows(), rows.iloc[1:].iterrows()):
            if day(after["SVSTDTC"]) < day(before["SVSTDTC"]):
                found.append(query("visits out of order", after, [before["address"], after["address"]],
                    f"{after['VISIT'].capitalize()} is dated {day(after['SVSTDTC'])}, before "
                    f"{before['VISIT'].capitalize()} on {day(before['SVSTDTC'])}. Please confirm both dates."))
    return found


def wrong_dose_for_group(trial):
    found = []
    group = trial["dm"].set_index("USUBJID")["ACTARM"]
    for _, row in trial["ex"].iterrows():
        allowed = DOSES_FOR.get(group[row["USUBJID"]], set())
        if row["EXDOSE"] not in allowed:
            found.append(query("dose does not match the group", row, [row["address"]],
                f"Dose is recorded as {row['EXDOSE']:g} mg and the group is {group[row['USUBJID']]}. Please confirm the dose given."))
    return found


def dose_after_leaving(trial):
    found = []
    left = trial["ds"][trial["ds"]["DSCAT"] == "DISPOSITION EVENT"].groupby("USUBJID")["DSSTDTC"].max()
    for _, row in trial["ex"].iterrows():
        end, out = day(row["EXENDTC"]), day(left.get(row["USUBJID"], ""))
        if end and out and end > out:
            found.append(query("dose after leaving the study", row, [row["address"]],
                f"Dosing ends {end} and the patient left the study on {out}. Please confirm the last dose date."))
    return found


def pressure_upside_down(trial):
    found = []
    vitals = trial["vs"]
    keys = ["USUBJID", "VISITNUM", "VSTPTNUM"]
    top = vitals[vitals["VSTESTCD"] == "SYSBP"]
    bottom = vitals[vitals["VSTESTCD"] == "DIABP"]
    pairs = top.merge(bottom, on=keys, suffixes=("", "_low"))
    for _, row in pairs[pairs["VSSTRESN"] <= pairs["VSSTRESN_low"]].iterrows():
        found.append(query("blood pressure upside down", row, [row["address"], row["address_low"]],
            f"Blood pressure at {row['VISIT'].capitalize()} is {row['VSSTRESN']:g} over {row['VSSTRESN_low']:g}. Are the two numbers swapped?"))
    return found


def outside_human_limits(trial):
    found = []
    for test, (low, high) in HUMAN_LIMITS.items():
        rows = trial["vs"][trial["vs"]["VSTESTCD"] == test]
        for _, row in rows[(rows["VSSTRESN"] < low) | (rows["VSSTRESN"] > high)].iterrows():
            found.append(query("outside human limits", row, [row["address"]],
                f"{row['VSTEST']} at {row['VISIT'].capitalize()} is {row['VSORRES']} {row['VSORRESU']}. Please confirm the reading."))
    return found


def blank_with_no_reason(trial):
    vitals = trial["vs"]
    rows = vitals[vitals["VSSTRESN"].isna() & (vitals["VSSTAT"] != "NOT DONE")]
    return [query("blank with no reason", row, [row["address"]],
                  f"{row['VSTEST']} at {row['VISIT'].capitalize()} is blank. Was it not done, or not entered?")
            for _, row in rows.iterrows()]


def same_reading_twice(trial):
    found = []
    same = ["USUBJID", "VSTESTCD", "VISITNUM", "VSTPTNUM"]
    vitals = trial["vs"].assign(VSTPTNUM=trial["vs"]["VSTPTNUM"].fillna(-1))
    for _, rows in vitals[vitals.duplicated(same, keep=False)].groupby(same):
        first = rows.iloc[0]
        found.append(query("same reading twice", first, rows["address"],
            f"{first['VSTEST']} at {first['VISIT'].capitalize()} is entered {len(rows)} times. Which one is right?"))
    return found


def distance_from_own_usual(trial, test):
    """how far each reading sits from the middle of that patient's other readings."""
    rows = trial["vs"][(trial["vs"]["VSTESTCD"] == test) & trial["vs"]["VSSTRESN"].notna()].copy()
    usual = {}
    for _, readings in rows.groupby("USUBJID")["VSSTRESN"]:
        if len(readings) < 4:
            continue  # three other readings is the least i would trust as a usual
        values = readings.tolist()
        for place, index in enumerate(readings.index):
            usual[index] = median(values[:place] + values[place + 1:])
    rows["usual"] = pd.Series(usual, dtype=float)
    rows["distance"] = (rows["VSSTRESN"] - rows["usual"]).abs()
    if test == "WEIGHT":  # 5 kg means more on a 45 kg patient, so weight is a share of the usual
        rows["distance"] = rows["distance"] / rows["usual"] * 100
    return rows


def unlike_this_patient(trial):
    """a weight of 44 kg is normal. it is not normal for someone who was 78 kg last week."""
    found = []
    for test, limit in SETTINGS["own_usual_limits"].items():
        rows = distance_from_own_usual(trial, test)
        for _, row in rows[rows["distance"] > limit].iterrows():
            found.append(query("unlike this patient", row, [row["address"]],
                f"{row['VSTEST']} at {row['VISIT'].capitalize()} is {row['VSSTRESN']:.1f} {row['VSSTRESU']}. "
                f"This patient is usually around {row['usual']:.1f}. Please check the original reading."))
    return found


def distance_from_nearby_visits(trial):
    """how far each weight sits from the closest of the two visits before and the two after, in percent.

    weight moves slowly, so a real change shows up at the next visit as well. a typing slip does not.
    """
    rows = trial["vs"][(trial["vs"]["VSTESTCD"] == "WEIGHT") & trial["vs"]["VSSTRESN"].notna()]
    rows = rows.sort_values(["USUBJID", "VISITNUM"]).copy()
    distance, closest = {}, {}
    for _, readings in rows.groupby("USUBJID")["VSSTRESN"]:
        values = readings.tolist()
        if len(values) < 4:
            continue
        for place, index in enumerate(readings.index):
            nearby = values[max(0, place - 2):place] + values[place + 1:place + 3]
            closest[index] = min(nearby, key=lambda other: abs(values[place] - other))
            distance[index] = abs(values[place] - closest[index]) / closest[index] * 100
    return rows.assign(distance=pd.Series(distance, dtype=float), closest=pd.Series(closest, dtype=float))


def weight_jumps(trial):
    rows = distance_from_nearby_visits(trial)
    return [query("weight jumps for one visit", row, [row["address"]],
                  f"Weight at {row['VISIT'].capitalize()} is {row['VSORRES'].lstrip('0')} {row['VSORRESU']} ({row['VSSTRESN']:.1f} kg). "
                  f"The closest of the visits around it is {row['closest']:.1f} kg. Please check the original reading.")
            for _, row in rows[rows["distance"] > SETTINGS["weight_jump_limit"]].iterrows()]


# what a basic data entry form already does. this is the score to beat.
FORM_CHECKS = [outside_human_limits, blank_with_no_reason]

ALL_CHECKS = [
    event_ends_before_it_starts, event_ends_after_last_contact, recovered_without_end_date, same_event_twice, visits_out_of_order,
    wrong_dose_for_group, dose_after_leaving, pressure_upside_down, outside_human_limits,
    blank_with_no_reason, same_reading_twice, unlike_this_patient, weight_jumps,
]


def run_checks(trial, checks=ALL_CHECKS):
    # two checks can notice the same record. the hospital only needs to hear about it once.
    asked = {}
    for check in checks:
        for q in check(trial):
            asked.setdefault(tuple(q["addresses"]), q)
    queries = list(asked.values())

    site = trial["dm"].set_index("USUBJID")["SITEID"]
    for q in queries:
        q["site"] = site[q["patient"]]
    return queries


def as_table(queries):
    table = pd.DataFrame(queries, columns=["site", "patient", "rule", "question", "addresses"])
    table["addresses"] = table["addresses"].map(" and ".join)
    return table
