"""Offline allowlisted mission execution and local history."""
import json
import subprocess
import sys
from pathlib import Path
from manager import select

def execute(root, run_id):
    state = root / "state"
    qpath = state / "task-queue.json"
    queue = json.loads(qpath.read_text())
    budget = json.loads((state / "budget-policy.json").read_text())
    history = state / "history"
    history.mkdir(exist_ok=True)
    if not run_id.isascii() or not run_id.replace("-", "").isdigit():
        raise ValueError("Invalid run ID")
    record = history / (run_id + ".json")
    if record.exists():
        return json.loads(record.read_text())
    task = select(queue, budget)
    result = {"run_id":run_id,"task":task,"status":"blocked","api_calls":0}
    if task is None:
        result["status"]="idle"
    elif task == "TEAM-004":
        p = subprocess.run([sys.executable,"-m","unittest","discover","-s","orchestrator","-v"],cwd=root,timeout=60)
        result["status"]="passed" if p.returncode == 0 else "failed"
        for item in queue["tasks"]:
            if item["id"] == task:
                item["status"]="completed" if p.returncode == 0 else "blocked"
        qpath.write_text(json.dumps(queue,indent=2)+"\n")
    record.write_text(json.dumps(result,indent=2)+"\n")
    return result

if __name__ == "__main__":
    print(json.dumps(execute(Path(__file__).resolve().parents[1],sys.argv[1])))
