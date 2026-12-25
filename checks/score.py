"""marks the checks against the answer key."""
from collections import defaultdict

from checks.plant import plant
from checks.rules import ALL_CHECKS, STANDARD_CHECKS, run_checks

# every other hospital on the list. i tuned on the first group and left the second alone until the end.
PRACTICE_SITES = ["701", "703", "705", "707", "709", "711", "714", "716", "718"]
FINAL_SITES = ["702", "704", "706", "708", "710", "713", "715", "717"]


def address_of(q):
    return tuple(q["addresses"])


def score_once(trial, seed, checks, before):
    spoiled, key = plant(trial, seed)
    # anything the checks already said about the real data does not count as a catch
    new = [q for q in run_checks(spoiled, checks) if address_of(q) not in before]
    asked_about = {address for q in new for address in q["addresses"]}
    planted = {address for item in key for address in item["addresses"]}
    caught = [(item["kind"], bool(asked_about & set(item["addresses"]))) for item in key]
    wasted = sum(1 for q in new if not planted & set(q["addresses"]))
    return caught, wasted


def score(trial, seeds):
    """catch rate for each kind of mistake, for my checks and for a standard set."""
    result = {}
    for label, checks in [("mine", ALL_CHECKS), ("standard", STANDARD_CHECKS)]:
        before = {address_of(q) for q in run_checks(trial, checks)}
        kinds, wasted, rounds = defaultdict(list), [], []
        for seed in seeds:
            caught, extra = score_once(trial, seed, checks, before)
            wasted.append(extra)
            rounds.append(sum(hit for _, hit in caught))
            for kind, hit in caught:
                kinds[kind].append(hit)
        result[label] = {
            "caught": sum(map(sum, kinds.values())), "planted": sum(map(len, kinds.values())),
            "kinds": {k: [sum(v), len(v)] for k, v in kinds.items()},
            "lowest_round": min(rounds), "highest_round": max(rounds),
            "queries_on_untouched_records": sum(wasted),
        }
    return result
