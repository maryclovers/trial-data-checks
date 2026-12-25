"""the checks. each one is a question a data coordinator would ask.

every function takes the trial and returns a list of queries.
a query never changes the data. the hospital answers it.
"""
import json
from datetime import date
from pathlib import Path
from statistics import median

import pandas as pd

SETTINGS = json.loads((Path(__file__).parent / "settings.json").read_text())

# what a living adult can have, with plenty of room either side.
# my first limits sat just outside this trial's own highest and lowest numbers. that was peeking.
HUMAN_LIMITS = {
    "SYSBP": (60, 250), "DIABP": (30, 150), "PULSE": (30, 200),
    "TEMP": (32, 43), "WEIGHT": (30, 200), "HEIGHT": (120, 210),
}

# the high dose group starts and finishes on 54 mg, so both doses are right for them
DOSES_FOR = {"Placebo": {0}, "Xanomeline Low Dose": {54}, "Xanomeline High Dose": {54, 81}}


def query(rule, row, addresses, question):
    return {"rule": rule, "patient": row["USUBJID"], "addresses": list(addresses), "question": question}


def is_before(first, second):
    """is the first date earlier? some dates are only a year or a month, so i compare the part both have."""
    if not first or not second:
        return False
    shared = min(len(first), len(second), 10)
    return first[:shared] < second[:shared]


def is_real_date(value):
    if len(value) < 10:
        return True  # part of a date is allowed in a trial
    try:
        date.fromisoformat(value[:10])
        return True
    except ValueError:
        return False


def visit_name(row):
    return row["VISIT"].capitalize().replace("ecg", "ECG")


def in_words(rows):
    """116, 112 and 112 beats/min"""
    numbers = [f"{round(value, 1):g}" for value in rows["VSSTRESN"]]
    listed = numbers[0] if len(numbers) == 1 else ", ".join(numbers[:-1]) + " and " + numbers[-1]
    unit = rows.iloc[0]["VSSTRESU"]
    return f"{listed} {unit.lower() if unit == 'BEATS/MIN' else unit}"


def patient_not_on_the_list(trial):
    """a record with no owner. everything else about it is a waste of time until this is settled."""
    known = set(trial["dm"]["USUBJID"])
    return [query("patient not on the list", row, [row["address"]],
                  f"This record belongs to patient {row['USUBJID']}, who is not on the patient list. Whose record is it?")
            for name in ["ae", "vs", "ex", "sv"] for _, row in trial[name].iterrows() if row["USUBJID"] not in known]


def date_missing_or_impossible(trial):
    found = []
    for name, column, what in [("ae", "AESTDTC", "start date"), ("ae", "AEENDTC", "end date"), ("sv", "SVSTDTC", "visit date")]:
        for _, row in trial[name].iterrows():
            subject = row["AETERM"].capitalize() if name == "ae" else visit_name(row)
            if not row[column] and column != "AEENDTC":  # no end date can just mean it is still going on
                found.append(query("date missing", row, [row["address"]], f"{subject} has no {what}. Please add it."))
            elif row[column] and not is_real_date(row[column]):
                found.append(query("date does not exist", row, [row["address"]],
                    f"{subject} has the {what} {row[column][:10]}, which does not exist. Please correct it."))
    return found


def event_ends_before_it_starts(trial):
    return [query("event ends before it starts", row, [row["address"]],
                  f"{row['AETERM'].capitalize()} starts {row['AESTDTC']} and ends {row['AEENDTC']}. Please confirm both dates.")
            for _, row in trial["ae"].iterrows() if is_before(row["AEENDTC"], row["AESTDTC"])]


def event_ends_after_last_contact(trial):
    """nobody can know an event ended after the last day anyone spoke to the patient."""
    found = []
    last_seen = trial["dm"].set_index("USUBJID")["RFPENDTC"]
    for _, row in trial["ae"].iterrows():
        last = last_seen.get(row["USUBJID"], "")
        if is_before(last, row["AEENDTC"]):
            found.append(query("event ends after last contact", row, [row["address"]],
                f"{row['AETERM'].capitalize()} ends {row['AEENDTC']} and the last contact with the patient was {last[:10]}. Please confirm the end date."))
    return found


def recovered_without_end_date(trial):
    return [query("recovered without an end date", row, [row["address"]],
                  f"{row['AETERM'].capitalize()} is marked recovered with no end date. Please add the date it ended.")
            for _, row in trial["ae"].iterrows() if row["AEOUT"] == "RECOVERED/RESOLVED" and not row["AEENDTC"]]


def same_event_twice(trial):
    """same event, dates and severity, under a different reference number.

    one event followed over several visits gets a new row each time and keeps its reference number.
    those are updates, so i leave them alone. a new number means someone entered it again.
    """
    found = []
    same = ["USUBJID", "AETERM", "AESTDTC", "AEENDTC", "AESEV"]
    for _, rows in trial["ae"].groupby(same):
        numbers = rows["AESPID"].unique()
        if len(numbers) > 1:
            first = rows.iloc[0]
            found.append(query("same event twice", first, rows["address"],
                f"{first['AETERM'].capitalize()} starting {first['AESTDTC']} is entered under {' and '.join(numbers)}. Is this one event?"))
    return found


def visits_out_of_order(trial):
    """planned visits only. extra visits get a number like 1.1 after the fact, so their order means nothing."""
    found = []
    visits = trial["sv"].sort_values(["USUBJID", "VISITNUM"])
    planned = visits[(visits["VISITNUM"] % 1 == 0) & (visits["VISITNUM"] < 200) & (visits["SVSTDTC"] != "")]
    for _, rows in planned.groupby("USUBJID"):
        for (_, before), (_, after) in zip(rows.iloc[:-1].iterrows(), rows.iloc[1:].iterrows()):
            if is_before(after["SVSTDTC"], before["SVSTDTC"]):
                found.append(query("visits out of order", after, [before["address"], after["address"]],
                    f"{visit_name(after)} is dated {after['SVSTDTC'][:10]}, before "
                    f"{visit_name(before)} on {before['SVSTDTC'][:10]}. Please confirm both dates."))
    return found


def wrong_dose_for_group(trial):
    found = []
    group = trial["dm"].set_index("USUBJID")["ACTARM"]
    for _, row in trial["ex"].iterrows():
        theirs = group.get(row["USUBJID"])
        if theirs is None:
            continue  # not on the patient list, and that check has already asked
        if pd.isna(row["EXDOSE"]):
            found.append(query("dose is blank", row, [row["address"]], "The dose is blank. Please add the dose given."))
        elif row["EXDOSE"] not in DOSES_FOR.get(theirs, set()):
            found.append(query("dose does not match the group", row, [row["address"]],
                f"Dose is recorded as {row['EXDOSE']:g} mg and the group is {theirs}. Please confirm the dose given."))
    return found


def dose_after_leaving(trial):
    found = []
    left = trial["ds"][trial["ds"]["DSCAT"] == "DISPOSITION EVENT"].groupby("USUBJID")["DSSTDTC"].max()
    for _, row in trial["ex"].iterrows():
        end, out = row["EXENDTC"], left.get(row["USUBJID"], "")
        if is_before(out, end):
            found.append(query("dose after leaving the study", row, [row["address"]],
                f"Dosing ends {end[:10]} and the patient left the study on {out[:10]}. Please confirm the last dose date."))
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
            f"Blood pressure at {visit_name(row)} is {row['VSSTRESN']:g} over {row['VSSTRESN_low']:g}. Are the two numbers swapped?"))
    return found


def outside_human_limits(trial):
    found = []
    for test, (low, high) in HUMAN_LIMITS.items():
        rows = trial["vs"][trial["vs"]["VSTESTCD"] == test]
        for _, row in rows[(rows["VSSTRESN"] < low) | (rows["VSSTRESN"] > high)].iterrows():
            found.append(query("outside human limits", row, [row["address"]],
                f"{row['VSTEST']} at {visit_name(row)} is {row['VSORRES']} {row['VSORRESU']}. Please confirm the reading."))
    return found


def blank_with_no_reason(trial):
    vitals = trial["vs"]
    rows = vitals[vitals["VSSTRESN"].isna() & (vitals["VSSTAT"] != "NOT DONE")]
    return [query("blank with no reason", row, [row["address"]],
                  f"{row['VSTEST']} at {visit_name(row)} is blank. Was it not done, or not entered?")
            for _, row in rows.iterrows()]


def same_reading_twice(trial):
    found = []
    same = ["USUBJID", "VSTESTCD", "VISITNUM", "VSTPTNUM"]
    vitals = trial["vs"].assign(VSTPTNUM=trial["vs"]["VSTPTNUM"].fillna(-1))
    for _, rows in vitals[vitals.duplicated(same, keep=False)].groupby(same):
        first = rows.iloc[0]
        found.append(query("same reading twice", first, rows["address"],
            f"{first['VSTEST']} at {visit_name(first)} is entered {len(rows)} times. Which one is right?"))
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


def unlike_this_patient(trial, limits=None):
    """a weight of 44 kg is normal. it is not normal for someone who was 78 kg last week.

    blood pressure and pulse are taken lying and standing. one odd visit gets one question, however many readings are odd.
    """
    found = []
    for test, limit in (limits or SETTINGS["own_usual_limits"]).items():
        rows = distance_from_own_usual(trial, test)
        for _, odd in rows[rows["distance"] > limit].groupby(["USUBJID", "VISITNUM"]):
            first = odd.iloc[0]
            found.append(query("unlike this patient", first, odd["address"],
                f"{first['VSTEST'].capitalize()} at {visit_name(first)} is {in_words(odd)}. "
                f"This patient is usually around {round(first['usual'], 1):g}. Please check the original reading."))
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


def weight_jumps(trial, limit=None):
    rows = distance_from_nearby_visits(trial)
    return [query("weight jumps for one visit", row, [row["address"]],
                  f"Weight at {visit_name(row)} is {row['VSORRES'].lstrip('0')} {row['VSORRESU']} ({row['VSSTRESN']:.1f} kg). "
                  f"The closest of the visits around it is {row['closest']:.1f} kg. Please check the original reading.")
            for _, row in rows[rows["distance"] > (limit or SETTINGS["weight_jump_limit"])].iterrows()]


# what data entry systems are normally set up to do. ranges, blanks, impossible dates and dates in the wrong order.
# this is the score to beat, so it has to be a fair one.
STANDARD_CHECKS = [
    patient_not_on_the_list, date_missing_or_impossible, event_ends_before_it_starts, event_ends_after_last_contact,
    recovered_without_end_date, visits_out_of_order, dose_after_leaving, pressure_upside_down,
    outside_human_limits, blank_with_no_reason,
]

# what i add. these compare a record with the treatment group, with its copies, or with the same patient's other visits.
EXTRA_CHECKS = [same_event_twice, same_reading_twice, wrong_dose_for_group, unlike_this_patient, weight_jumps]

ALL_CHECKS = STANDARD_CHECKS + EXTRA_CHECKS


def run_checks(trial, checks=ALL_CHECKS):
    # two checks can notice the same record. the hospital only needs to hear about it once.
    asked = {}
    for check in checks:
        for q in check(trial):
            asked.setdefault(tuple(q["addresses"]), q)
    queries = list(asked.values())

    site = trial["dm"].set_index("USUBJID")["SITEID"]
    for q in queries:
        q["site"] = site.get(q["patient"], "unknown")
    return queries


def as_table(queries):
    table = pd.DataFrame(queries, columns=["site", "patient", "rule", "question", "addresses"])
    table["addresses"] = table["addresses"].map(" and ".join)
    return table
