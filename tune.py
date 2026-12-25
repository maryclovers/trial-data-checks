"""picks how unusual a reading must be before i ask about it. practice hospitals only.

every question costs a nurse some time, so i set a budget first.
at most 3 questions per 100 patients for each measurement, on the data as published.
then i take the lowest limit that stays inside the budget.
weight has two checks, so they share one budget.
"""
import json
from pathlib import Path

from checks.load import load_trial, pick_sites
from checks.rules import unlike_this_patient, weight_jumps
from checks.score import PRACTICE_SITES

BUDGET = 3
STEPS = {"SYSBP": 1, "DIABP": 1, "PULSE": 1, "TEMP": 0.1}

trial = pick_sites(load_trial(), PRACTICE_SITES)
allowed = trial["vs"]["USUBJID"].nunique() * BUDGET / 100


def lowest_limit(count_questions, step):
    limit = step
    while count_questions(limit) > allowed:
        limit = round(limit + step, 1)
    return limit


def weight_questions(jump, usual):
    asked = weight_jumps(trial, jump) + unlike_this_patient(trial, {"WEIGHT": usual})
    return len({tuple(q["addresses"]) for q in asked})


limits = {}
for test, step in STEPS.items():
    limits[test] = lowest_limit(lambda limit: len(unlike_this_patient(trial, {test: limit})), step)
    print(f"{test:7} ask beyond {limits[test]:g}, which is {len(unlike_this_patient(trial, {test: limits[test]}))} questions")

# a jump finds more typing slips, so it gets first call on the weight budget.
# the wider limit is there for a wrong weight that stays wrong for several visits.
jump = lowest_limit(lambda limit: weight_questions(limit, 1000), 1)
limits["WEIGHT"] = lowest_limit(lambda limit: weight_questions(jump, limit), 1)
print(f"WEIGHT  ask about a jump beyond {jump:g}% or {limits['WEIGHT']:g}% from usual, which is {weight_questions(jump, limits['WEIGHT'])} questions")
print(f"the budget was {allowed:.1f} questions for each")

Path("checks/settings.json").write_text(json.dumps({"own_usual_limits": limits, "weight_jump_limit": jump}, indent=2) + "\n")
