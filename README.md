# Clinical trial data checks

Checks that read clinical trial records the way a data coordinator does, and write the question to send back to the hospital.

On 8 hospitals I had kept aside, they caught 1,099 of 1,300 mistakes I had hidden in the data (85%). The basic checks a data entry form does caught 404 (31%).

Example, from the trial as published:

> Weight at Baseline is 44.5 kg. This patient is usually around 77.9. Please check the original reading.

44.5 kg is a normal weight, so a form accepts it. The same patient weighed 78 kg at the visit before and 79 kg at the visit after.

## The problem

A trial collects thousands of readings, typed in by busy people at many hospitals. Someone has to find the mistakes before anyone analyses the data. Each suspected mistake becomes a query, which is a question the hospital has to answer. Miss a mistake and the results are wrong. Ask too many questions and the staff stop reading them.

## What I built

- **13 checks** in `checks/rules.py`. Each one is a short function. They cover dates that cannot be right, doses that do not match the treatment group, swapped blood pressures, blanks, repeats and readings that do not fit the patient.
- **A budget for questions** in `tune.py`. I allowed 3 questions per 100 patients for each measurement and let that set how unusual a reading must be.
- **A test with an answer key** in `checks/plant.py`. Nobody knows every real mistake in a real trial, so I hid 13 kinds of mistake in a copy and counted how many came back.

The checks never change the data. They ask, and a person at the hospital decides.

## Results

Practice was 9 hospitals, used for all the tuning. The final run was 8 other hospitals, once, after I had written my targets in `TARGETS.md`.

| Hidden mistake | My checks | Basic form |
|---|---|---|
| Blood pressure numbers swapped | 100 of 100 | 68 |
| Decimal point missing in temperature | 100 of 100 | 100 |
| Reading entered twice | 100 of 100 | 0 |
| End date missing on a recovered event | 100 of 100 | 0 |
| Side effect ends in the wrong year | 100 of 100 | 0 |
| Reading left blank | 99 of 100 | 100 |
| Weight typed in kg in a lb box | 98 of 100 | 62 |
| Two digits swapped in a weight | 95 of 100 | 34 |
| Visit dated in the wrong year | 85 of 100 | 0 |
| Wrong dose recorded | 84 of 100 | 0 |
| Weight from another patient | 77 of 100 | 1 |
| Two digits swapped in a blood pressure | 61 of 100 | 39 |
| Last digit wrong in a blood pressure | 0 of 100 | 0 |
| **All** | **1,099 of 1,300** | **404** |

All four targets were met. The checks also asked 13 questions about records I had never touched, across the 10 rounds.

On the trial as published, the checks raise 37 questions about 27 of the 306 patients.

## Two decisions

**I left follow-ups alone.** A simple duplicate search flags 230 side effects. I opened them, and 229 were one event followed up at a later visit, with the same reference number. Sending those would have been 229 wasted questions. The check now asks about 1.

**I compared weight with the visits around it.** My first version only compared a weight with the patient's usual, and it caught 73% of swapped digits on the practice hospitals. Weight moves slowly, so a slip shows up as a jump that disappears at the next visit. Adding that took it to 93%.

## What it cannot do

- It missed every blood pressure that was wrong by a few points. 142 typed as 148 looks normal, and only the original paper can settle it.
- The high dose group takes both 54 mg and 81 mg at different times, so a mix-up between those two passes.
- I made the hidden mistakes myself, so the score covers the kinds I thought of. Real mistakes will include others.
- I had looked through the whole trial while writing the rules. The hidden mistakes in the final hospitals were new to the checks, and the trial was not.
- Most of the 37 questions could have an ordinary answer. A blood pressure of 217 may be a real one.
- The dataset was published for practice, so live trial data may be messier.
- This is one small trial. The dose rule and the human limits would need changing for another.

## Run it

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python get_data.py
python run.py
python evaluate.py final
python -m pytest
```

`run.py` saves the questions in `out/queries.csv`.

## Data and credit

The data is the [CDISC](https://www.cdisc.org) pilot study, a public example dataset from a trial of a xanomeline skin patch for Alzheimer's disease, with 306 people in it. I download it from the copy hosted by [PHUSE](https://github.com/phuse-org/phuse-scripts) under the MIT licence. It is not stored in this repository, and the versions with hidden mistakes only exist in memory while the test runs.

Built by Clovers Akitoye with AI-assisted development.
