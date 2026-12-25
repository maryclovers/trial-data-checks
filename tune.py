"""picks how unusual a reading must be before i ask about it. practice hospitals only.

every query costs a nurse some time, so i set a budget first:
at most 3 questions per 100 patients, per measurement, on the data as published.
then i take the lowest limit that stays inside the budget.
"""
import json
from pathlib import Path

from checks.load import load_trial, pick_sites
from checks.rules import distance_from_nearby_visits, distance_from_own_usual
from checks.score import PRACTICE_SITES

BUDGET = 3
STEPS = {"WEIGHT": 1, "SYSBP": 1, "DIABP": 1, "PULSE": 1, "TEMP": 0.1}



def lowest_limit(rows, step):
    rows = rows.dropna(subset=["distance"])
    allowed = rows["USUBJID"].nunique() * BUDGET / 100
    limit = step
    while (rows["distance"] > limit).sum() > allowed:
        limit = round(limit + step, 1)
    return limit, int((rows["distance"] > limit).sum())


trial = pick_sites(load_trial(), PRACTICE_SITES)
settings = {"own_usual_limits": {}}
for test, step in STEPS.items():
    limit, questions = lowest_limit(distance_from_own_usual(trial, test), step)
    settings["own_usual_limits"][test] = limit
    print(f"{test:12} ask beyond {limit:g}, which is {questions} questions")

settings["weight_jump_limit"], questions = lowest_limit(distance_from_nearby_visits(trial), 1)
print(f"{'WEIGHT JUMP':12} ask beyond {settings['weight_jump_limit']:g}%, which is {questions} questions")

Path("checks/settings.json").write_text(json.dumps(settings, indent=2) + "\n")
