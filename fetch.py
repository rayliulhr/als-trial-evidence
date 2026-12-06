"""Download only the study fields used for aggregate reporting."""
import csv
from datetime import timezone
from email.utils import parsedate_to_datetime
import hashlib
import io
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
API = "https://clinicaltrials.gov/api/v2/"
QUERY = {
    "query.cond": "Amyotrophic Lateral Sclerosis",
    "filter.advanced": "AREA[StudyType]INTERVENTIONAL AND AREA[OverallStatus]COMPLETED",
    "fields": ("NCTId,Condition,OverallStatus,StudyType,CompletionDate,CompletionDateType,"
               "ResultsFirstPostDate,ResultsFirstPostDateType,HasResults,EnrollmentCount,EnrollmentType"),
    "countTotal": "true",
    "pageSize": "500",
}


def get(path):
    for attempt in range(3):
        try:
            with urlopen(Request(API + path, headers={"Accept": "application/json"}), timeout=60) as response:
                stamp = parsedate_to_datetime(response.headers["Date"]).astimezone(timezone.utc)
                return json.load(response), stamp.isoformat()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def flatten(study):
    p = study["protocolSection"]
    status = p["statusModule"]
    design = p["designModule"]
    completion = status.get("completionDateStruct", {})
    posting = status.get("resultsFirstPostDateStruct", {})
    enrollment = design.get("enrollmentInfo", {})
    nct = p["identificationModule"]["nctId"]
    if not re.fullmatch(r"NCT\d{8}", nct) or type(study.get("hasResults")) is not bool:
        raise ValueError(f"Invalid ID or missing results flag for {nct}")
    if (status["overallStatus"], design["studyType"]) != ("COMPLETED", "INTERVENTIONAL"):
        raise ValueError(f"Unexpected eligibility for {nct}")
    return {
        "nct_id": nct,
        "conditions_json": json.dumps(p.get("conditionsModule", {}).get("conditions", []), ensure_ascii=False),
        "completion": completion.get("date", ""),
        "completion_type": completion.get("type", ""),
        "has_results": int(study["hasResults"]),
        "first_post": posting.get("date", ""),
        "first_post_type": posting.get("type", ""),
        "enrollment": enrollment.get("count", ""),
        "enrollment_type": enrollment.get("type", ""),
    }


def main():
    version, start = get("version")
    rows, times, tokens = [], [], set()
    params = QUERY.copy()
    total = None
    while True:
        page, stamp = get("studies?" + urlencode(params))
        times.append(stamp)
        if total is None:
            total = page["totalCount"]
        if page.get("totalCount", total) != total:
            raise ValueError("Registry count changed during download")
        rows.extend(flatten(s) for s in page["studies"])
        token = page.get("nextPageToken")
        if not token:
            break
        if token in tokens:
            raise ValueError("Repeated page token")
        tokens.add(token)
        params["pageToken"] = token
    end_version, end = get("version")
    if version != end_version or not rows or len(rows) != total or len({r["nct_id"] for r in rows}) != total:
        raise ValueError("Version changed, empty snapshot, or incomplete download")
    rows.sort(key=lambda r: r["nct_id"])
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = stream.getvalue().encode("utf-8")
    meta = {"source": "ClinicalTrials.gov, U.S. National Library of Medicine",
            "query_url": API + "studies?" + urlencode(QUERY), "query": QUERY,
            "version_url": API + "version", "registry": version,
            "version_checks_http_date_utc": [start, end], "studies_http_date_utc": times,
            "search_hits": total, "snapshot_sha256": hashlib.sha256(raw).hexdigest()}
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data/studies.csv").write_bytes(raw)
    (ROOT / "data/source.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(total, version, times)


if __name__ == "__main__":
    main()
