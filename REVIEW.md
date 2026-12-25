# Review

I went back over the first version, tried to break it, and fixed what broke. This is what I found, worst first.

| What was wrong | What I did |
|---|---|
| The comparison was too easy to beat. My "basic form" only checked ranges and blanks, and real data entry systems also check dates. It scored 404 of 1,300. | Replaced it with 10 standard checks. They score 697. |
| My human limits sat just outside this trial's own highest and lowest readings. That is peeking. | Set wide limits from what a living adult can have. |
| A record for a patient who is not on the list crashed everything. | It is now a question of its own. |
| The duplicate check compared visit dates. The same event entered again weeks later got through, and the README said it used reference numbers. | It uses reference numbers. |
| 26 side effects start on a date with only a year or a month, and the checks skipped them without saying so. | Dates are compared on the part both of them have. |
| A blank dose was reported as "nan mg", and a blank visit date as "dated , before". | Blank and impossible dates have their own plain questions. |
| Weight had two checks and each spent its own budget, so together they went over it. | They share one budget. |
| One odd visit could get three questions, one for each reading. | One visit gets one question. |
| The data came from whatever was newest online, so my numbers could have changed one day. | The download is fixed to one version, and it counts the rows. |

I then broke the code on purpose, one check at a time, to see if the tests noticed. Two breaks got past them, so I added two tests. All 32 pass.

## What changed in the score

| | First run | After the review |
|---|---|---|
| My checks | 1,099 of 1,300 | 1,099 of 1,300 |
| Comparison | 404 | 697 |
| Lead over the comparison | 53 points | 31 points |
| Questions on untouched records | 13 | 11 |

The total is the same by chance. The hidden mistakes were different, and swapped digits in a weight went down from 95 to 89.

## Still weak

- The final hospitals have now been used twice. A second trial would be a cleaner test.
- A wrong weight that repeats for several visits can point the question at the wrong visit.
- I do not check that the converted value matches the one that was typed.
