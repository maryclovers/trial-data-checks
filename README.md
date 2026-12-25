# Clinical trial data checks

Checks that read clinical trial records the way a data coordinator does, and write the question to send back to the hospital.

I hid 1,300 mistakes in a public trial. My checks caught 1,099 of them (85%). The standard checks a data entry system is set up with caught 697 (54%).

Example, from the trial as published:

> Weight at Baseline is 44.5 kg. This patient is usually around 77.9. Please check the original reading.

44.5 kg is a normal weight, so a standard check accepts it. The same patient weighed 78 kg at the visit before and 79 kg at the visit after.

## The problem

A trial collects thousands of readings, typed in by busy people at many hospitals. Someone has to find the mistakes before anyone analyses the data. Each suspected mistake becomes a query, which is a question the hospital has to answer. Miss a mistake and the results are wrong. Ask too many questions and the staff stop reading them.

## What I built

- **10 standard checks** for ranges, blanks, impossible dates and dates in the wrong order. Trials already use checks like these, so they are my comparison.
- **5 extra checks** that compare a record with something else. The dose with the treatment group, a record with its copies, and a reading with the same patient's other visits.
- **A budget for questions** in `tune.py`. I allowed 3 questions per 100 patients for each measurement and let that set how unusual a reading must be.
- **A test with an answer key** in `checks/plant.py`. Nobody knows every real mistake in a real trial, so I hid 13 kinds of mistake in a copy and counted how many came back.

All the checks are in `checks/rules.py`, one short function each. They never change the data. They ask, and a person at the hospital decides.

## Results

I tuned on 9 hospitals and tested on 8 others, with the targets written first in `TARGETS.md`. All four targets were met.

| Hidden mistake | My checks | Standard checks |
|---|---|---|
| Blood pressure numbers swapped | 100 of 100 | 100 |
| Decimal point missing in temperature | 100 of 100 | 100 |
| Reading left blank | 100 of 100 | 100 |
| End date missing on a recovered event | 100 of 100 | 100 |
| Side effect ends in the wrong year | 100 of 100 | 100 |
| Reading entered twice | 100 of 100 | 0 |
| Weight typed in kg in a lb box | 98 of 100 | 50 |
| Visit dated in the wrong year | 89 of 100 | 89 |
| Two digits swapped in a weight | 89 of 100 | 23 |
| Wrong dose recorded | 87 of 100 | 0 |
| Weight from another patient | 82 of 100 | 2 |
| Two digits swapped in a blood pressure | 54 of 100 | 33 |
| Last digit wrong in a blood pressure | 0 of 100 | 0 |
| **All** | **1,099 of 1,300** | **697** |

There were 10 rounds of 130 mistakes, and my checks caught between 105 and 113 each time. They also asked 11 questions about records I had never touched.

On the trial as published, my checks raise 37 questions about 31 of the 306 people. The standard checks raise none.

## Two decisions

**I left follow-ups alone.** A simple duplicate search flags 230 side effects. 229 of them share one reference number, because they are one event followed up at a later visit. Sending those would have been 229 wasted questions. The check asks about the 1 with two different numbers.

**I compared weight with the visits around it.** Comparing a weight with the patient's usual caught 66% of swapped digits on the practice hospitals. Weight moves slowly, so a slip shows up as a jump that is gone by the next visit. Adding that took it to 93%.

## What it cannot do

- It missed every blood pressure that was wrong by a few points. 142 typed as 148 looks normal, and only the original paper can settle it.
- When a wrong weight repeats for several visits, it can ask about the wrong one. One patient goes from 96 lb to 123 lb for a few visits and back to 95. The check asks about the 95.
- The high dose group takes both 54 mg and 81 mg at different times, so a mix-up between those two passes.
- The question budget held on the hospitals I tuned on. On the others, pulse reached 5.5 questions per 100 patients and weight reached 4.6.
- I made the hidden mistakes myself, in equal numbers. The 85% depends on that mix, so the table matters more than the total.
- I had looked through the whole trial while writing the checks, and the test ran twice. `REVIEW.md` explains why. The hidden mistakes were new both times, and the hospitals were not.
- Most of the 37 questions could have an ordinary answer. A blood pressure of 217 may be a real one.
- The dataset was published for practice, so live trial data may be messier. The dose check would need rewriting for another trial.

## Run it

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python get_data.py
python run.py
python evaluate.py final
python readme_numbers.py
python -m pytest
```

`run.py` saves the questions in `out/queries.csv`. Every number on this page comes from `evaluate.py final` or `readme_numbers.py`.

## Data and credit

The data is the [CDISC](https://www.cdisc.org) pilot study, a public example dataset from a trial of a xanomeline skin patch for Alzheimer's disease. I download one fixed version from the copy hosted by [PHUSE](https://github.com/phuse-org/phuse-scripts) under the MIT licence. It is not stored in this repository, and the versions with hidden mistakes only exist in memory while the test runs.

Built by Clovers Akitoye with AI-assisted development.
