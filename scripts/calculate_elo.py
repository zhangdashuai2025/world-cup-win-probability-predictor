#!/usr/bin/env python3
"""Build leakage-free pre-match national-team Elo ratings from results.csv."""
import argparse, csv, json, math
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

def k_factor(tournament):
    t = tournament.lower()
    if "world cup" in t and "qualification" not in t: return 40
    if "qualification" in t: return 30
    if "friendly" in t: return 20
    return 25

def expected(home, away, neutral):
    advantage = 0 if neutral == "TRUE" else 60
    return 1 / (1 + 10 ** (-(home + advantage - away) / 400))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True); ap.add_argument("--pre-match-output", required=True); ap.add_argument("--ratings-output", required=True); ap.add_argument("--as-of", default=date.today().isoformat())
    a = ap.parse_args(); cutoff = date.fromisoformat(a.as_of)
    ratings = defaultdict(lambda: 1500.0); pre=[]; skipped=0
    with Path(a.input).open(encoding="utf-8-sig", newline="") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: (r["date"], r["home_team"], r["away_team"]))
    for r in rows:
        played = r["home_score"] not in ("", "NA") and r["away_score"] not in ("", "NA")
        match_date = date.fromisoformat(r["date"])
        if not played or match_date > cutoff:
            skipped += 1; continue
        h,a_team = r["home_team"], r["away_team"]; hp,ap = ratings[h],ratings[a_team]
        prob = expected(hp,ap,r["neutral"]); hs,as_ = int(r["home_score"]),int(r["away_score"])
        actual = 1 if hs>as_ else .5 if hs==as_ else 0; k=k_factor(r["tournament"])
        pre.append({"date":r["date"],"home_team":h,"away_team":a_team,"home_elo_pre":round(hp,3),"away_elo_pre":round(ap,3),"home_win_expected":round(prob,6),"tournament":r["tournament"],"neutral":r["neutral"],"source":"martj42/international_results"})
        delta=k*(actual-prob); ratings[h]+=delta; ratings[a_team]-=delta
    Path(a.pre_match_output).parent.mkdir(parents=True,exist_ok=True)
    with Path(a.pre_match_output).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(pre[0]));w.writeheader();w.writerows(pre)
    out=[{"team":k,"elo_rating":round(v,3),"as_of":a.as_of,"source":"locally calculated from martj42/international_results"} for k,v in sorted(ratings.items(),key=lambda x:x[1],reverse=True)]
    with Path(a.ratings_output).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    print(json.dumps({"as_of":a.as_of,"played_matches":len(pre),"teams":len(out),"skipped_future_or_unplayed":skipped,"top_5":out[:5]},ensure_ascii=False,indent=2))
if __name__=="__main__": main()
