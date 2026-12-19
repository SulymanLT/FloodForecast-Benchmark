"""Evaluate score and issue-deletion sensitivity on complete public replay JSONs."""
import argparse
from datetime import datetime, timezone
from itertools import combinations
import json
from math import fsum, isclose, isfinite
from statistics import mean

FACTOR = 0.028316846592
GAUGES = {"03036500", "03290500"}
PERIODS = {9: (2, 9, 16, 23), 12: (2, 3, 4, 5, 6)}

def score_pair(members, target):
    if len(members) != 6 or not all(isfinite(x) and x >= 0 for x in [*members, target]):
        raise ValueError("Expected six nonnegative finite member values and an eligible observation")
    distance = fsum(abs(a-b) for a,b in combinations(members,2))
    error = mean(abs(x-target) for x in members)
    n = len(members)
    return error - distance/n**2, error - distance/(n*(n-1))

def summarize(rows):
    def metric(rows, key):
        return mean(r[key] - r["persistence"] for r in rows)
    issues = sorted({r["issue"] for r in rows})
    def dropping(key):
        return [metric([r for r in rows if r["issue"] != issue],key) for issue in issues]
    return {"cases":len(rows), "issue_clusters":len(issues), "coverage_count":sum(r["covered"] for r in rows),
            "exact_member_tie_cases":sum(r["tie"] for r in rows), "zero_range_cases":sum(r["flat"] for r in rows),
            "mean_empirical_crps":mean(r["empirical"] for r in rows), "mean_fair_crps":mean(r["fair"] for r in rows),
            "mean_persistence_error":mean(r["persistence"] for r in rows),
            "empirical_delta_range_after_single_issue_deletion":[min(dropping("empirical")),max(dropping("empirical"))],
            "fair_delta_range_after_single_issue_deletion":[min(dropping("fair")),max(dropping("fair"))]}

def audit(payload, month):
    if set(payload["sites"]) != GAUGES or len(payload["objects"]) != 6*len(PERIODS[month]):
        raise ValueError("Incomplete or differing public replay")
    rows_all, reports = [], {}
    issues = [datetime(2025,month,day,tzinfo=timezone.utc) for day in PERIODS[month]]
    for gauge, site in sorted(payload["sites"].items()):
        rows=[]
        if [datetime.fromisoformat(r["issue"]) for r in site["rows"]] != issues:
            raise ValueError("Incomplete, duplicated or mismatched issues")
        for r in site["rows"]:
            x, y = r["members"], r["observed_ft3s"] * FACTOR
            empirical, fair = score_pair(x,y)
            base = abs(r["persistence_ft3s"] * FACTOR-y)
            covered = min(x) <= y <= max(x)
            if not (isclose(empirical,r["crps"],abs_tol=1e-10) and
                    isclose(base,r["persistence_abs_error"],abs_tol=1e-10) and covered==r["covered"]):
                raise ValueError("Independent calculation disagrees with replay")
            rows.append(dict(issue=r["issue"], empirical=empirical, fair=fair, persistence=base,
                             covered=covered,tie=len(set(x))<len(x),flat=min(x)==max(x)))
        rows_all += rows
        reports[gauge]=summarize(rows)
    return {"gauges":reports,"pooled_descriptive_only":summarize(rows_all)}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ["september","december"]: p.add_argument("--"+name,type=argparse.FileType(),required=True)
    args=p.parse_args()
    print(json.dumps({name:audit(json.load(getattr(args,name)),month) for name,month in
                      [("september",9),("december",12)]},indent=2,allow_nan=False))
