# When do ALS trial results appear on ClinicalTrials.gov?

**[Try the interactive demo on Hugging Face](https://huggingface.co/spaces/rayliulhr/trial-evidence?project=als-trial-evidence).** Compare ALS trial reporting at two years with the registry snapshot. [Project on my website](https://hongruiliu.org/code.html#als-trials)

Of 105 interventional studies that listed amyotrophic lateral sclerosis (ALS) and finished from 2019 through 2023, **28 (27%) had registry results by two years after study completion**. Another 11 posted later. At the December 2026 snapshot, 66 had no results on the registry. Those studies may have reported elsewhere.

This independent, AI-assisted analysis uses public study records. The question is what a reader could find in the registry. It does not evaluate treatments, patient outcomes or legal compliance.

![Two-year and snapshot availability by study completion period. The values are tabulated below.](results/availability.svg)

| Study completion | Studies | Results by two years | Results at snapshot |
| --- | ---: | ---: | ---: |
| 2009 to 2013 | 55 | 4 (7%) | 19 (35%) |
| 2014 to 2018 | 85 | 13 or 14 (15% to 16%) | 30 (35%) |
| 2019 to 2023 | 105 | 28 (27%) | 39 (37%) |

The snapshot percentages look similar. Older studies, however, had more time to post. Comparing each cohort at the same two-year mark shows a larger share with results in the most recent cohort. The difference persists when all estimated posting dates are treated as unknown. The earliest cohort then ranges from 0 to 10 of 55 (0% to 18%). Changes in registration, reporting practices and the mix of studies could all matter.

## What was counted

**Source.** [ClinicalTrials.gov](https://clinicaltrials.gov/), U.S. National Library of Medicine. The registry reports a processing timestamp of **2026-12-04T10:00:05** without an explicit time-zone suffix. The studies response was retrieved on **2026-12-06 at 09:23:03 UTC**, using its HTTP Date header. This is a fixed historical extract. Check the live registry for updates.

**Selection.** The unit is one NCT record, weighted equally. The [exact query and retrieval record](data/source.json) use API v2 condition search for “Amyotrophic Lateral Sclerosis” with status COMPLETED and type INTERVENTIONAL. The analysis includes all intervention types and countries. It does not combine multiple registrations of related studies.

| Sequential selection | Removed | Remaining |
| --- | ---: | ---: |
| Registry search | | 348 |
| No listed condition contained the full name or the separate term ALS | 16 | 332 |
| Missing study completion date | 5 | 327 |
| Completion date lacked an ACTUAL designation | 3 | 324 |
| Completed before 2009 | 26 | 298 |
| Completed after 2023 | 53 | 245 |

The case-insensitive condition rule accepts spaces or hyphens between words. It can retain mixed populations or ambiguous abbreviations and miss synonyms. The three five-year groups are an exploratory choice. The last group ends in 2023 to allow a complete two-year window for every study. Some later records would individually qualify. Entire later calendar years are excluded to keep the comparison consistent. The script checks follow-up against the registry processing date.

**Outcome.** The snapshot measure uses the registry's `hasResults` flag. For studies with results, the fixed-window measure uses the first public results posting date relative to **study completion**, not primary completion, submission or journal publication. Both measures divide by all eligible records in the group. A posting on the second anniversary counts. February 29 maps to February 28 in non-leap years. One study posted before recorded completion and was already available by the deadline.

A record without registry results contributes to the denominator. Its future posting time is right-censored at the snapshot. All eligible records had already passed the two-year mark. Snapshot percentages have unequal follow-up and may change. The current record supplies retrospective dates. Corrections, removals and historical changes to status or dates cannot be reconstructed from this extract.

**Date uncertainty.** For 109 records the registry reports only the completion month. The analysis considers every possible day from the first to the last. If the deadline classification depends on the day, the lower count excludes the posting and the upper count includes it. One record falls in that interval. A positive results flag without a date would also have uncertain timing. The main analysis uses the 13 registry-estimated first posting dates as supplied. A separate calculation leaves all 13 unclassified for timing. The ranges describe date uncertainty, not sampling confidence. These are counts for a defined registry cohort, without causal or population-level inference.

## How sensitive is the recent result?

For studies completed from 2019 through 2023, requiring the full disease name gives 24 of 97 (25%) by two years. Keeping every registry search match that passes the date rules gives 28 of 110 (25%). Shortening the window to one year gives 5 of the original 105 (5%). None of the 39 postings in the main recent cohort has an estimated date.

In this cohort, 12 of 61 studies with reported actual enrollment below 50 had results by two years, compared with 16 of 42 enrolling at least 50. Two studies lacked confirmed enrollment and remain a separate group. The cutoff is descriptive. Enrollment, sponsorship and study design may be related. The comparison is unadjusted.

## Reproduce the analysis

Python 3.9 or newer is sufficient. No nonstandard packages or credentials are needed. From this directory, the following commands rebuild the figure and tables offline, then check the results against the bundled hashes.

```sh
python3 analyze.py
python3 -m unittest discover -s tests -v
```

For an independent checksum check on macOS, use `shasum -a 256 -c SHA256SUMS`. On Linux, use `sha256sum -c SHA256SUMS`.

To refresh in a separate copy, run the following commands. The download replaces the local source files. The cohort years stay fixed. A refresh can change historical records. Recheck the prose, source dates and figure before sharing a refreshed version.

```sh
python3 fetch.py
python3 analyze.py
python3 checksums.py
python3 -m unittest discover -s tests -v
```

## Audit trail

- [Source extract](data/studies.csv) contains public registry IDs and selected study-level fields. The download requests only the fields listed in [source metadata](data/source.json). It checks stable API versions, total count, page tokens, unique IDs, status and study type. It drops the two constant eligibility fields, sorts by ID, renames nested fields, stores listed conditions as a JSON array, encodes the results flag as 0 or 1 and leaves missing values blank. No participant records, contacts, interventions or full texts are included.
- [Eligibility counts](results/eligibility.csv) and [per-record decisions](results/classification.csv) show every exclusion. In the latter, `by`, `later`, `uncertain` and `none` denote posting by the deadline, posting later, indeterminate timing and no registry results at the snapshot. Excluded records have blank analysis fields.
- [Five-year groups](results/periods.csv), [individual years](results/years.csv), [enrollment groups](results/enrollment.csv) and [sensitivity analyses](results/sensitivity.csv) include denominators and counts. Percentages use a 0 to 100 scale. They are blank for empty groups. The last two files include pooled 2009 to 2023 rows. Avoid adding those to the component periods.
- [Analysis code](analyze.py), [chart code](figure.py), [download code](fetch.py), [tests](tests/test_analysis.py) and [checksums](SHA256SUMS) document the transformations. AI assistance was used for project design, coding, analysis and writing. Eligibility was determined by the documented rules without individual clinical adjudication.

See the [API documentation](https://clinicaltrials.gov/data-api/api), [registry glossary](https://clinicaltrials.gov/study-basics/glossary) and [ClinicalTrials.gov terms](https://clinicaltrials.gov/terms-conditions). Study sponsors and investigators supply registry information. The extract and derived analyses are independent of the registry. No ownership of registry data or endorsement by the U.S. government is claimed.
