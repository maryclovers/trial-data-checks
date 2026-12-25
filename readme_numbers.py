"""prints the numbers in the README that do not come from evaluate.py."""
from checks.load import load_trial, pick_sites
from checks.rules import ALL_CHECKS, run_checks, weight_jumps
from checks.score import FINAL_SITES, PRACTICE_SITES, address_of, score_once

trial = load_trial()
events = trial["ae"]
same = ["USUBJID", "AETERM", "AESTDTC", "AEENDTC", "AESEV"]
pairs = events[events.duplicated(same, keep=False)].groupby(same)["AESPID"].nunique()

questions = run_checks(trial)
print(f"{len(trial['dm'])} people in the trial")
print(f"{len(pairs)} side effects look like duplicates, and {(pairs == 1).sum()} of them share one reference number")
print(f"{len(questions)} questions about {len({q['patient'] for q in questions})} patients on the trial as published\n")

for name, sites in [("practice", PRACTICE_SITES), ("final", FINAL_SITES)]:
    part = pick_sites(trial, sites)
    people = part["vs"]["USUBJID"].nunique()
    count = {}
    for q in run_checks(part):
        subject = q["question"].split(" at ")[0]
        count[subject] = count.get(subject, 0) + 1
    print(f"{name} hospitals, questions per 100 patients")
    for subject, n in sorted(count.items()):
        print(f"   {n / people * 100:4.1f}  {subject} ({n} in {people} patients)")

part = pick_sites(trial, PRACTICE_SITES)
print("\ndigits swapped in a weight, practice hospitals")
for name, checks in [("without the jump check", [c for c in ALL_CHECKS if c is not weight_jumps]), ("with it", ALL_CHECKS)]:
    before = {address_of(q) for q in run_checks(part, checks)}
    hits = [hit for seed in range(10) for kind, hit in score_once(part, seed, checks, before)[0] if kind == "Two digits swapped in a weight"]
    print(f"   {sum(hits)} of {len(hits)} {name}")
