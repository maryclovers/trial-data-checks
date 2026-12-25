# Targets

There have been two final runs. The first one stands below as I wrote it.

## First run

I built and tuned the checks on 9 practice hospitals. The other 8 hospitals are for one final run.

On the practice hospitals the checks caught 1,092 of 1,300 planted mistakes (84%). A basic form check caught 371 (29%).

For the final hospitals I need:

1. At least 80% of all planted mistakes caught.
2. At least 40 percentage points more than the basic form check.
3. At least 85% of swapped digits in a weight caught.
4. No more than 15 questions about records I never touched, across all 10 rounds.

I expect to miss every "last digit wrong in a blood pressure". A reading that is a few points off looks normal, and only the original paper can settle it.

No tuning after this point. If a target is missed, the README says so.

Result, 1,099 of 1,300 against 404 for the basic form. All four targets were met.

## Second run, after I reviewed the code

The review found that the basic form was too easy to beat. It only checked ranges and blanks, and a normal data entry system also checks dates. I replaced it with 10 standard checks, fixed the problems listed in `REVIEW.md`, and tuned again on the practice hospitals.

On the practice hospitals the checks now catch 1,092 of 1,300 (84%), and the standard checks catch 698 (54%).

I have already seen the final hospitals once, so this run hides new mistakes in them. For it I need:

1. At least 80% of all planted mistakes caught.
2. At least 25 percentage points more than the standard checks.
3. At least 85% of swapped digits in a weight caught.
4. No more than 15 questions about records I never touched, across all 10 rounds.

No tuning after this point.
