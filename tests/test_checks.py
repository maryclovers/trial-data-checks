"""small made-up trials where i already know the answer."""
import copy
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from checks import rules
from checks.plant import MISTAKES, plant, swap_two_digits

WEIGHTS = [70, 70.5, 71, 70.2, 69.8, 70.4]


@pytest.fixture
def trial():
    """one patient, six tidy visits, one side effect followed up twice."""
    me = {"USUBJID": "P1"}
    visits, vitals, number = [], [], 0
    for n, weight in enumerate(WEIGHTS, start=1):
        date = f"2013-0{n}-10"
        visits.append({**me, "VISITNUM": float(n), "VISIT": f"VISIT {n}", "SVSTDTC": date, "SVENDTC": date, "address": f"SV:P1:{n}"})
        for test, name, typed, unit, value, base in [
            ("WEIGHT", "Weight", weight / 0.45359237, "LB", weight, "kg"),
            ("SYSBP", "Systolic Blood Pressure", 132, "mmHg", 132, "mmHg"),
            ("DIABP", "Diastolic Blood Pressure", 78, "mmHg", 78, "mmHg"),
            ("PULSE", "Pulse Rate", 72, "BEATS/MIN", 72, "BEATS/MIN"),
            ("TEMP", "Temperature", 98.2, "F", 36.8, "C"),
        ]:
            number += 1
            vitals.append({**me, "VSSEQ": number, "VSTESTCD": test, "VSTEST": name, "VSORRES": f"{typed:g}", "VSORRESU": unit,
                           "VSSTRESN": float(value), "VSSTRESU": base, "VSSTAT": "", "VISITNUM": float(n), "VISIT": f"VISIT {n}",
                           "VSTPTNUM": 1.0, "VSDTC": date, "address": f"VS:P1:{number}"})
    event = {**me, "AETERM": "RASH", "AESTDTC": "2013-02-01", "AEENDTC": "2013-02-20", "AESEV": "MILD"}
    return {
        "dm": pd.DataFrame([{**me, "SITEID": "701", "ACTARM": "Placebo", "RFPENDTC": "2013-06-10"}]),
        "ae": pd.DataFrame([
            {**event, "AEOUT": "NOT RECOVERED/NOT RESOLVED", "AEDTC": "2013-02-10", "address": "AE:P1:1"},
            {**event, "AEOUT": "RECOVERED/RESOLVED", "AEDTC": "2013-03-10", "address": "AE:P1:2"},
        ]),
        "vs": pd.DataFrame(vitals), "sv": pd.DataFrame(visits),
        "ex": pd.DataFrame([{**me, "EXDOSE": 0.0, "EXENDTC": "2013-06-09", "address": "EX:P1:1"}]),
        "ds": pd.DataFrame([{**me, "DSCAT": "DISPOSITION EVENT", "DSSTDTC": "2013-06-10"}]),
    }


def asked(trial):
    return {q["rule"] for q in rules.run_checks(trial)}


def test_tidy_trial_gets_no_questions(trial):
    # this includes the rash, which has two rows because it was followed up
    assert rules.run_checks(trial) == []


@pytest.mark.parametrize("table, row, column, value, rule", [
    ("ae", 1, "AEENDTC", "2012-02-20", "event ends before it starts"),
    ("ae", 1, "AEENDTC", "2014-02-20", "event ends after last contact"),
    ("ae", 1, "AEENDTC", "", "recovered without an end date"),
    ("sv", 2, "SVSTDTC", "2012-03-10", "visits out of order"),
    ("ex", 0, "EXDOSE", 54.0, "dose does not match the group"),
    ("ex", 0, "EXENDTC", "2013-07-01", "dose after leaving the study"),
    ("vs", 1, "VSSTRESN", 60.0, "blood pressure upside down"),
    ("vs", 4, "VSSTRESN", 98.2, "outside human limits"),
    ("vs", 3, "VSSTRESN", float("nan"), "blank with no reason"),
    ("vs", 5, "VSSTRESN", 44.0, "unlike this patient"),
    ("vs", 5, "VSSTRESN", 77.0, "weight jumps for one visit"),
])
def test_each_mistake_gets_its_question(trial, table, row, column, value, rule):
    trial[table].at[row, column] = value
    assert rule in asked(trial)


def test_same_row_typed_twice(trial):
    trial["ae"] = pd.concat([trial["ae"], trial["ae"].iloc[[1]].assign(address="AE:P1:3")], ignore_index=True)
    trial["vs"] = pd.concat([trial["vs"], trial["vs"].iloc[[3]].assign(address="VS:P1:99")], ignore_index=True)
    assert asked(trial) == {"same event twice", "same reading twice"}


def test_real_weight_loss_is_left_alone(trial):
    # slow loss that stays lost is a clinical question, and it is not a typing slip
    weights = trial["vs"]["VSTESTCD"] == "WEIGHT"
    trial["vs"].loc[weights, "VSSTRESN"] = [70.0, 68.0, 66.0, 64.0, 62.0, 60.0]
    assert asked(trial) == set()


def test_two_patients_never_share_a_usual(trial):
    small = trial["vs"][trial["vs"]["VSTESTCD"] == "WEIGHT"].assign(USUBJID="P2", VSSTRESN=44.0)
    small["address"] = "VS:P2:" + small["VSSEQ"].astype(str)
    trial["vs"] = pd.concat([trial["vs"], small], ignore_index=True)
    trial["dm"] = pd.concat([trial["dm"], trial["dm"].assign(USUBJID="P2")], ignore_index=True)
    assert asked(trial) == set()


def test_planting_never_touches_the_original(trial):
    before = copy.deepcopy(trial)
    spoiled, key = plant(trial, seed=1, each=1)
    assert len(key) >= 8
    for name in trial:
        pd.testing.assert_frame_equal(trial[name], before[name])
    assert not spoiled["vs"].equals(trial["vs"])


def test_same_seed_same_mistakes(trial):
    assert plant(trial, 5, each=1)[1] == plant(trial, 5, each=1)[1]


def test_swapped_digits_are_different():
    import random
    assert swap_two_digits(152, random.Random(0)) in (512, 125)
    assert swap_two_digits(11, random.Random(0)) is None


def test_every_mistake_has_its_own_name():
    names = [m[0] for m in MISTAKES]
    assert len(names) == len(set(names))
