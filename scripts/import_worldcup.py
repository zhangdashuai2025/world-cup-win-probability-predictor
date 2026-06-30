#!/usr/bin/env python3
"""Normalize openfootball/worldcup cup.txt files into an auditable CSV."""
import argparse, csv, json, re
from datetime import datetime, timezone
from pathlib import Path

MATCH = re.compile(r"^\s*(?:(?P<time>\d{1,2}:\d{2})(?:\s+(?P<tz>UTC[+-]\d))?\s+)?(?P<home>.+?)\s+(?P<hg>\d+)\s*-\s*(?P<ag>\d+)(?:\s*\([^)]*\))?\s+(?P<away>.+?)\s+@\s*(?P<venue>.+)$")
VMATCH = re.compile(r"^\s*(?:\d{1,2}:\d{2}\s+UTC[+-]\d\s+)?(?P<home>.+?)\s+v\s+(?P<away>.+?)\s+(?P<hg>\d+)\s*-\s*(?P<ag>\d+)(?:\s*\([^)]*\))?\s+@")
YEAR = re.compile(r"^(\d{4})--")
SCHEDULED = re.compile(r"^\s*(?:(?P<time>\d{1,2}:\d{2})\s+(?P<tz>UTC[+-]\d)\s+)?(?P<home>.+?)\s+v\s+(?P<away>.+?)\s+@\s*(?P<venue>.+)$")

def clean(name):
    name = re.sub(r"^(?:a\.e\.t\.|after extra time)\s*\([^)]*\)\s*", "", name, flags=re.I)
    return re.sub(r"\s+", " ", name).strip(" -\t")

def parse(root):
    rows, fixtures, skipped = [], [], []
    for folder in sorted(root.iterdir()):
        m = YEAR.match(folder.name)
        cup = folder / "cup.txt"
        if not (m and cup.exists() and int(m.group(1)) <= 2026):
            continue
        year, stage = int(m.group(1)), "Unknown"
        for n, line in enumerate(cup.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            s = line.strip()
            stage_hit = re.search(r"(Group\s+[A-L]|Round of[^|]*|Quarter[^|]*|Semi[^|]*|Third[^|]*|Final)", s)
            if stage_hit:
                stage = stage_hit.group(1).strip()
            scheduled = SCHEDULED.match(line) if year == 2026 else None
            hit = VMATCH.match(line) or MATCH.match(line)
            if scheduled and not hit:
                fixtures.append({"match_id": f"WC2026-F{len(fixtures)+1:03d}", "date_label": "2026 schedule", "local_time": scheduled["time"] or "", "timezone": scheduled["tz"] or "", "stage": stage, "home_team": clean(scheduled["home"]), "away_team": clean(scheduled["away"]), "venue": clean(scheduled["venue"]), "status": "SCHEDULED", "source_id": "openfootball/user-pasted snapshot", "source_ref": f"{folder.name}/cup.txt:{n}", "imported_at_utc": datetime.now(timezone.utc).isoformat()})
                continue
            if not hit:
                continue
            home, away = clean(hit["home"]), clean(hit["away"])
            if not home or not away:
                skipped.append({"cup_year": year, "line": n, "reason": "empty_team"})
                continue
            rows.append({"match_id": f"WC{year}-{len(rows)+1:04d}", "cup_year": year, "date": f"{year}-01-01", "stage": stage, "home_team": home, "away_team": away, "home_goals": int(hit["hg"]), "away_goals": int(hit["ag"]), "source_id": "openfootball/worldcup" if year < 2026 else "openfootball/user-pasted snapshot", "source_ref": f"{folder.name}/cup.txt:{n}", "data_version": "worldcup-master.zip", "imported_at_utc": datetime.now(timezone.utc).isoformat()})
    return rows, fixtures, skipped

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--audit", required=True)
    ap.add_argument("--fixtures-output", required=True)
    args = ap.parse_args()
    rows, fixtures, skipped = parse(Path(args.source))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with Path(args.output).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else [])
        writer.writeheader(); writer.writerows(rows)
    with Path(args.fixtures_output).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fixtures[0]) if fixtures else [])
        writer.writeheader(); writer.writerows(fixtures)
    audit = {"source": "openfootball/user-pasted snapshot", "artifact": "worldcup-master.zip", "coverage": "1930-2026", "settled_match_rows": len(rows), "scheduled_2026_rows": len(fixtures), "skipped_rows": skipped, "elo_status": "MISSING - no Elo file supplied; model must remain PAPER_ONLY / SKIP"}
    Path(args.audit).write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=False, indent=2))
if __name__ == "__main__": main()
