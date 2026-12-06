"""Rebuild the descriptive ALS registry analysis from the bundled snapshot, offline."""
import calendar
from collections import Counter
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re

from figure import plot

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
PERIODS = [(2009, 2013), (2014, 2018), (2019, 2023)]
FULL = re.compile(r"\bamyotrophic[\s-]+lateral[\s-]+sclerosis\b", re.I)
SHORT = re.compile(r"\bALS\b", re.I)


def matches(row, mode="listed"):
    conditions = json.loads(row["conditions_json"])
    if mode == "search":
        return True
    return any(FULL.search(s) or (mode == "listed" and SHORT.search(s)) for s in conditions)


def interval(s):
    """Inclusive bounds. Never turn an unspecified day into a single observed date."""
    if re.fullmatch(r"\d{4}-\d{2}", s):
        y, m = map(int, s.split("-"))
        return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        raise ValueError(f"Unsupported date precision: {s!r}")
    return date.fromisoformat(s), date.fromisoformat(s)


def anniversary(day, years):
    y = day.year + years
    return day.replace(year=y, day=min(day.day, calendar.monthrange(y, day.month)[1]))


def classify(row, years=2, actual_only=False):
    if row["has_results"] == "0":
        return "none"
    if not row["first_post"] or (actual_only and row["first_post_type"] != "ACTUAL"):
        return "uncertain"
    lo, hi = interval(row["completion"])
    first, last = interval(row["first_post"])
    if last <= anniversary(lo, years):
        return "by"
    if first > anniversary(hi, years):
        return "later"
    return "uncertain"


def reason(row, mode="listed"):
    if not matches(row, mode):
        return "condition_not_matched"
    if not row["completion"]:
        return "completion_missing"
    if row["completion_type"] != "ACTUAL":
        return "completion_not_actual"
    y = interval(row["completion"])[0].year
    if y < PERIODS[0][0]:
        return "before_period"
    if y > PERIODS[-1][1]:
        return "after_period"
    return "included"


def size(row):
    if row["enrollment_type"] != "ACTUAL" or not row["enrollment"]:
        return "unknown_or_not_actual"
    return "under_50" if int(row["enrollment"]) < 50 else "50_or_more"


def percent(n, total):
    return round(100 * n / total, 3) if total else ""


def summarize(rows, years=2, actual_only=False):
    c = Counter(classify(r, years, actual_only) for r in rows)
    n = len(rows)
    posted = n - c["none"]
    return dict(n=n, by_deadline=c["by"], uncertain_timing=c["uncertain"], later=c["later"],
                no_results=c["none"], posted_snapshot=posted,
                pct_by_lower=percent(c["by"], n), pct_by_upper=percent(c["by"] + c["uncertain"], n),
                pct_snapshot=percent(posted, n),
                estimated_post_dates=sum(r["first_post_type"] == "ESTIMATED" for r in rows),
                month_only_completion=sum(len(r["completion"]) == 7 for r in rows),
                posted_before_completion=sum(bool(r["first_post"]) and
                    interval(r["first_post"])[1] < interval(r["completion"])[0] for r in rows))


def validate(rows, cutoff):
    if len({r["nct_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate study")
    for r in rows:
        if r["has_results"] not in {"0", "1"} or (r["first_post"] and r["has_results"] == "0"):
            raise ValueError("Inconsistent results indicator")
        if r["first_post"] and interval(r["first_post"])[0] > cutoff:
            raise ValueError("Future posting date")
        if r["completion"] and r["completion_type"] == "ACTUAL" and interval(r["completion"])[0] > cutoff:
            raise ValueError("Future completion date")
        if r["enrollment"] and int(r["enrollment"]) < 0:
            raise ValueError("Negative enrollment")
        if reason(r, "search") != "included":
            continue
        # Require complete opportunity even for the longest sensitivity horizon.
        if anniversary(interval(r["completion"])[1], 2) >= cutoff:
            raise ValueError("Insufficient follow-up for two-year comparison")


def write_csv(name, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def group(rows, a, b):
    return [r for r in rows if a <= int(r["completion"][:4]) <= b]


def run():
    inputs = ROOT / "data"
    meta = json.loads((inputs / "source.json").read_text(encoding="utf-8"))
    snapshot = inputs / "studies.csv"
    if hashlib.sha256(snapshot.read_bytes()).hexdigest() != meta["snapshot_sha256"]:
        raise ValueError("Source checksum mismatch")
    with snapshot.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != meta["search_hits"]:
        raise ValueError("Source count mismatch")
    cutoff = date.fromisoformat(meta["registry"]["dataTimestamp"][:10])
    validate(rows, cutoff)
    OUT.mkdir(exist_ok=True)
    flow = Counter(reason(r) for r in rows)
    write_csv("eligibility.csv", [dict(disposition=k, n=flow[k]) for k in
              ("condition_not_matched", "completion_missing", "completion_not_actual",
               "before_period", "after_period", "included")])
    main = [r for r in rows if reason(r) == "included"]
    audit = []
    for r in rows:
        row = dict(nct_id=r["nct_id"], disposition=reason(r), two_year_status="", enrollment_group="")
        if reason(r) == "included":
            row.update(two_year_status=classify(r), enrollment_group=size(r))
        audit.append(row)
    write_csv("classification.csv", audit)
    periods = [dict(first_year=a, last_year=b, **summarize(group(main, a, b))) for a, b in PERIODS]
    write_csv("periods.csv", periods)
    write_csv("years.csv", [dict(year=y, **summarize(group(main, y, y))) for y in
                            range(PERIODS[0][0], PERIODS[-1][1] + 1)])
    checks, sizes = [], []
    for a, b in PERIODS + [(PERIODS[0][0], PERIODS[-1][1])]:
        base = group(main, a, b)
        for label, mode, yrs, actual in [
            ("main", "listed", 2, False), ("full_name_only", "full", 2, False),
            ("all_search_hits", "search", 2, False), ("estimated_timing_unknown", "listed", 2, True),
            ("one_year", "listed", 1, False)]:
            eligible = group([r for r in rows if reason(r, mode) == "included"], a, b)
            checks.append(dict(analysis=label, years_to_deadline=yrs, first_year=a, last_year=b,
                               **summarize(eligible, yrs, actual)))
        for label in ("under_50", "50_or_more", "unknown_or_not_actual"):
            sizes.append(dict(first_year=a, last_year=b, enrollment_group=label,
                              **summarize([r for r in base if size(r) == label])))
    write_csv("sensitivity.csv", checks)
    write_csv("enrollment.csv", sizes)
    (OUT / "availability.svg").write_text(plot(periods, cutoff), encoding="utf-8")
    print(f"{len(rows)} search hits, {len(main)} included. Registry date {cutoff}.")


if __name__ == "__main__":
    run()
