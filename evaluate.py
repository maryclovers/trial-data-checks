"""python evaluate.py practice, or python evaluate.py final.

rounds 100 to 109 were my first final run. the review changed the checks, so the final run now hides new mistakes.
"""
import json
import sys
from pathlib import Path

from checks.load import load_trial, pick_sites
from checks.score import FINAL_SITES, PRACTICE_SITES, score

group = sys.argv[1] if len(sys.argv) > 1 else "practice"
sites, seeds = {"practice": (PRACTICE_SITES, range(10)), "final": (FINAL_SITES, range(200, 210))}[group]

result = score(pick_sites(load_trial(), sites), seeds)
Path("out").mkdir(exist_ok=True)
Path(f"out/score_{group}.json").write_text(json.dumps(result, indent=2))

mine, standard = result["mine"], result["standard"]
print(f"{group} hospitals, {len(seeds)} rounds\n")
print(f"{'mistake':42} {'my checks':>10} {'standard':>11}")
for kind, (hit, total) in mine["kinds"].items():
    print(f"{kind:42} {hit:4}/{total:<4} {standard['kinds'][kind][0]:6}/{total}")
print(f"{'all':42} {mine['caught']:4}/{mine['planted']:<4} {standard['caught']:6}/{standard['planted']}")
print(f"\neach round had {mine['planted'] // len(seeds)} mistakes. my checks caught between {mine['lowest_round']} and {mine['highest_round']}.")
print(f"questions about records i never touched: {mine['queries_on_untouched_records']}")
