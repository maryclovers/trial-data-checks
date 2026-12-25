"""hides known mistakes in a copy of the trial and keeps the answer key.

i cannot know every real mistake in a real trial, so i cannot score the checks on it.
if i hide the mistakes myself, i know exactly where they are.
the copy only ever exists in memory. the real file is never touched.
"""
import random

KG_PER_LB = 0.45359237


def swap_two_digits(number, rng):
    """152 becomes 125 or 512. this is the classic typing slip."""
    digits = list(f"{number:g}")
    places = [i for i in range(len(digits) - 1)
              if digits[i].isdigit() and digits[i + 1].isdigit() and digits[i] != digits[i + 1]
              and not (i == 0 and digits[1] == "0")]
    if not places:
        return None
    i = rng.choice(places)
    digits[i], digits[i + 1] = digits[i + 1], digits[i]
    return float("".join(digits))


def write_reading(vitals, index, typed):
    """puts a new number in as if someone had typed it, so the converted value changes too."""
    unit = vitals.at[index, "VSORRESU"]
    converted = {"LB": typed * KG_PER_LB, "F": (typed - 32) * 5 / 9, "IN": typed * 2.54}.get(unit, typed)
    vitals.at[index, "VSORRES"] = f"{typed:g}"
    vitals.at[index, "VSSTRESN"] = round(converted, 2)


def move_year(date, step):
    return f"{int(date[:4]) + step}{date[4:]}"


def rows_for(vitals, test):
    return (vitals["VSTESTCD"] == test) & vitals["VSSTRESN"].notna()


# every mistake below takes the trial, one row and a random generator.
# it returns the addresses it changed, or nothing if that row was no use.

def end_date_wrong_year(trial, index, rng):
    events = trial["ae"]
    events.at[index, "AEENDTC"] = move_year(events.at[index, "AEENDTC"], rng.choice([-1, 1]))
    return [events.at[index, "address"]]


def end_date_missing(trial, index, rng):
    trial["ae"].at[index, "AEENDTC"] = ""
    return [trial["ae"].at[index, "address"]]


def visit_wrong_year(trial, index, rng):
    visits, vitals = trial["sv"], trial["vs"]
    step = rng.choice([-1, 1])
    for column in ["SVSTDTC", "SVENDTC"]:
        visits.at[index, column] = move_year(visits.at[index, column], step)
    # the same wrong date gets copied onto everything measured that day
    that_day = (vitals["USUBJID"] == visits.at[index, "USUBJID"]) & (vitals["VISITNUM"] == visits.at[index, "VISITNUM"])
    vitals.loc[that_day, "VSDTC"] = vitals.loc[that_day, "VSDTC"].map(lambda d: move_year(d, step) if d else d)
    return [visits.at[index, "address"]]


def wrong_dose(trial, index, rng):
    doses = trial["ex"]
    doses.at[index, "EXDOSE"] = float(rng.choice([d for d in (0, 54, 81) if d != doses.at[index, "EXDOSE"]]))
    return [doses.at[index, "address"]]


def pressure_swapped(trial, index, rng):
    vitals = trial["vs"]
    partner = vitals[(vitals["USUBJID"] == vitals.at[index, "USUBJID"]) & (vitals["VSTESTCD"] == "DIABP")
                     & (vitals["VISITNUM"] == vitals.at[index, "VISITNUM"])
                     & (vitals["VSTPTNUM"] == vitals.at[index, "VSTPTNUM"]) & vitals["VSSTRESN"].notna()]
    if partner.empty:
        return None
    other = partner.index[0]
    high, low = vitals.at[index, "VSSTRESN"], vitals.at[other, "VSSTRESN"]
    write_reading(vitals, index, low)
    write_reading(vitals, other, high)
    return [vitals.at[index, "address"], vitals.at[other, "address"]]


def weight_in_wrong_unit(trial, index, rng):
    """the scale said kg and the box said lb."""
    write_reading(trial["vs"], index, round(trial["vs"].at[index, "VSSTRESN"], 1))
    return [trial["vs"].at[index, "address"]]


def digits_swapped(trial, index, rng):
    vitals = trial["vs"]
    typed = swap_two_digits(float(vitals.at[index, "VSORRES"]), rng)
    if typed is None:
        return None
    write_reading(vitals, index, typed)
    return [vitals.at[index, "address"]]


def point_missing(trial, index, rng):
    """97.8 typed as 978."""
    write_reading(trial["vs"], index, float(trial["vs"].at[index, "VSORRES"]) * 10)
    return [trial["vs"].at[index, "address"]]


def reading_blank(trial, index, rng):
    trial["vs"].at[index, "VSSTRESN"] = float("nan")
    trial["vs"].at[index, "VSORRES"] = ""
    return [trial["vs"].at[index, "address"]]


def reading_entered_twice(trial, index, rng):
    vitals = trial["vs"]
    copy = vitals.loc[index].copy()
    copy["VSSEQ"] = 9000 + len(vitals)
    copy["address"] = f"VS:{copy['USUBJID']}:{copy['VSSEQ']}"
    vitals.loc[vitals.index.max() + 1] = copy
    return [vitals.at[index, "address"], copy["address"]]


def weight_from_another_patient(trial, index, rng):
    """the right form in the wrong folder."""
    vitals = trial["vs"]
    others = vitals[(vitals["VSTESTCD"] == "WEIGHT") & vitals["VSSTRESN"].notna() & (vitals["VSORRESU"] == "LB")
                    & (vitals["USUBJID"] != vitals.at[index, "USUBJID"])]
    if others.empty:
        return None
    write_reading(vitals, index, float(vitals.at[rng.choice(others.index.tolist()), "VSORRES"]))
    return [vitals.at[index, "address"]]


def last_digit_wrong(trial, index, rng):
    """a slip of a few points that still looks fine. i expect to miss these."""
    vitals = trial["vs"]
    value = float(vitals.at[index, "VSORRES"])
    typed = value // 10 * 10 + rng.choice([d for d in range(10) if d != value % 10])
    write_reading(vitals, index, typed)
    return [vitals.at[index, "address"]]


# name, table, which rows it can happen to, how to make it
MISTAKES = [
    ("Blood pressure numbers swapped", "vs", lambda t: rows_for(t["vs"], "SYSBP"), pressure_swapped),
    ("Decimal point missing in temperature", "vs", lambda t: rows_for(t["vs"], "TEMP") & (t["vs"]["VSORRESU"] == "F"), point_missing),
    ("Reading left blank", "vs", lambda t: rows_for(t["vs"], "PULSE"), reading_blank),
    ("Reading entered twice", "vs", lambda t: rows_for(t["vs"], "PULSE"), reading_entered_twice),
    ("End date missing on a recovered event", "ae", lambda t: (t["ae"]["AEOUT"] == "RECOVERED/RESOLVED") & (t["ae"]["AEENDTC"] != ""), end_date_missing),
    ("Weight typed in kg in a lb box", "vs", lambda t: rows_for(t["vs"], "WEIGHT") & (t["vs"]["VSORRESU"] == "LB"), weight_in_wrong_unit),
    ("Visit dated in the wrong year", "sv", lambda t: (t["sv"]["VISITNUM"] % 1 == 0) & (t["sv"]["VISITNUM"] < 200), visit_wrong_year),
    ("Wrong dose recorded", "ex", lambda t: t["ex"]["EXDOSE"].notna(), wrong_dose),
    ("Side effect ends in the wrong year", "ae", lambda t: (t["ae"]["AEENDTC"].str.len() >= 10) & (t["ae"]["AESTDTC"].str.len() >= 10), end_date_wrong_year),
    ("Weight from another patient", "vs", lambda t: rows_for(t["vs"], "WEIGHT") & (t["vs"]["VSORRESU"] == "LB"), weight_from_another_patient),
    ("Two digits swapped in a weight", "vs", lambda t: rows_for(t["vs"], "WEIGHT") & (t["vs"]["VSORRESU"] == "LB"), digits_swapped),
    ("Two digits swapped in a blood pressure", "vs", lambda t: rows_for(t["vs"], "SYSBP"), digits_swapped),
    ("Last digit wrong in a blood pressure", "vs", lambda t: rows_for(t["vs"], "SYSBP"), last_digit_wrong),
]


def plant(trial, seed, each=10):
    """returns a spoiled copy and the answer key."""
    rng = random.Random(seed)
    spoiled = {name: table.copy() for name, table in trial.items()}
    key, used = [], set()
    for kind, table, where, make in MISTAKES:
        rows = trial[table].index[where(trial)].tolist()
        rng.shuffle(rows)
        done = 0
        for index in rows:
            if done == each:
                break
            address = trial[table].at[index, "address"]
            if address in used:
                continue
            changed = make(spoiled, index, rng)
            if not changed or used & set(changed):
                continue
            used.update(changed)
            key.append({"kind": kind, "addresses": changed})
            done += 1
    return spoiled, key
