"""python evaluate.py practice, or python evaluate.py final."""
import json
import sys
from pathlib import Path

from checks.load import load_trial, pick_sites
from checks.score import FINAL_SITES, PRACTICE_SITES, score

group = sys.argv[1] if len(sys.argv) > 1 else "practice"
sites, seeds = {"practice": (PRACTICE_SITES, range(10)), "final": (FINAL_SITES, range(100, 110))}[group]

result = score(pick_sites(load_trial(), sites), seeds)
Path("out").mkdir(exist_ok=True)
Path(f"out/score_{group}.json").write_text(json.dumps(result, indent=2))

mine, form = result["mine"], result["form"]
print(f"{group} hospitals, {len(seeds)} rounds\n")
print(f"{'mistake':42} {'my checks':>10} {'basic form':>11}")
for kind, (hit, total) in mine["kinds"].items():
    print(f"{kind:42} {hit:4}/{total:<4} {form['kinds'][kind][0]:6}/{total}")
print(f"{'all':42} {mine['caught']:4}/{mine['planted']:<4} {form['caught']:6}/{form['planted']}")
print(f"\nquestions about records i never touched: {mine['queries_on_untouched_records']}")
