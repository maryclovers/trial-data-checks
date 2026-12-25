"""runs every check on the trial as published and writes the query list."""
from collections import Counter
from pathlib import Path

from checks.load import load_trial
from checks.rules import as_table, run_checks

queries = run_checks(load_trial())
Path("out").mkdir(exist_ok=True)
as_table(queries).to_csv("out/queries.csv", index=False)

print(f"{len(queries)} questions for the hospitals, saved in out/queries.csv\n")
for rule, count in Counter(q["rule"] for q in queries).most_common():
    print(f"{count:4}  {rule}")
for q in queries[:5]:
    print(f"\nsite {q['site']}, patient {q['patient']}\n  {q['question']}")
