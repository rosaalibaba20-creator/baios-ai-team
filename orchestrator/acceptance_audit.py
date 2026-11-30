"""Read-only 24h native schedule audit; not a full operational certificate."""
import argparse
import json
import os
from datetime import datetime, timezone
from urllib.parse import urlencode
from scheduler_watchdog import TARGETS, GAP, epoch, request

REQUIRED = {"team": {"verify","cycle"}, "core": {"verify","stage"}}

def summarize(runs, start, end, expected_sha, required_jobs, now):
    events = []
    for run in runs:
        stamp = epoch(run["created_at"])
        if run["event"] != "schedule" or not start <= stamp < end:
            continue
        attempt = run.get("run_attempt")
        valid = (attempt == 1 and run.get("head_sha") == expected_sha and
                 run.get("status") == "completed" and run.get("conclusion") == "success" and
                 required_jobs.issubset(set(run.get("successful_jobs", []))))
        events.append({"id":run["id"],"time":run["created_at"],"attempt":attempt,
                       "result":run.get("conclusion"),"head_sha":run.get("head_sha"),
                       "successful_jobs":run.get("successful_jobs",[]),"eligible":valid})
    events.sort(key=lambda r: epoch(r["time"]))
    stamps = [start] + sorted({epoch(e["time"]) for e in events if e["eligible"]}) + [end]
    gaps = [int(b-a) for a,b in zip(stamps,stamps[1:])]
    complete = now >= end and end-start == 86400
    return {"window_complete":complete,"events":events,
            "max_gap_seconds":max(gaps),"eligible_count":sum(e["eligible"] for e in events),
            "native_schedule_pass":complete and bool(events) and all(e["eligible"] for e in events)
                                   and max(gaps) <= GAP}

def collect(repo, workflow, start_iso, end_iso, token):
    prefix = repo + "/actions/workflows/" + workflow
    runs = []
    for page in range(1,12):
        query = urlencode({"event":"schedule","branch":"main",
                           "created":start_iso+".."+end_iso,"per_page":100,"page":page})
        result = request(prefix+"/runs?"+query,token)
        batch = result["workflow_runs"]
        for run in batch:
            if run["run_attempt"] != 1:
                original = request(repo+"/actions/runs/"+str(run["id"])+"/attempts/1",token)
                run = {**run, **original}
            jobs = request(repo+"/actions/runs/"+str(run["id"])+"/attempts/1/jobs?per_page=100",token)
            if jobs["total_count"] > 100:
                raise RuntimeError("Job pagination exceeds audit bound")
            run["successful_jobs"] = [j["name"] for j in jobs["jobs"] if j["conclusion"] == "success"]
            runs.append(run)
        if len(batch)<100:
            return runs
    raise RuntimeError("Run pagination exceeds audit bound")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--start",required=True,help="ISO-8601 UTC timestamp")
    p.add_argument("--end",required=True,help="ISO-8601 UTC timestamp")
    p.add_argument("--team-sha",required=True)
    p.add_argument("--core-sha",required=True)
    a=p.parse_args()
    start,end=epoch(a.start),epoch(a.end)
    if end-start != 86400:
        p.error("Exactly 24 hours required")
    now=datetime.now(timezone.utc).timestamp()
    token=os.environ.get("BAIOS_WATCHDOG_TOKEN")
    results={}
    for key,(repo,workflow) in TARGETS.items():
        try:
            runs=collect(repo,workflow,a.start,a.end,token)
            results[key]=summarize(runs,start,end,getattr(a,key+"_sha"),REQUIRED[key],now)
        except Exception as exc:
            results[key]={"native_schedule_pass":False,"evidence":"unknown","error_type":type(exc).__name__}
    print(json.dumps({"native_schedule":results,
                      "native_schedule_pass":all(x["native_schedule_pass"] for x in results.values()),
                      "full_operational_certificate":False,
                      "additional_required_evidence":["durable queue progress","exact-head PR CI",
                          "four successful SOL roles","provider usage reconciliation","recovery drill"]},indent=2))
if __name__=="__main__":
    main()
