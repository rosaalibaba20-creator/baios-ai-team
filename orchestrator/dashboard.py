import json
from pathlib import Path
from html import escape

root=Path(__file__).resolve().parents[1]
state=root/"state"
queue=json.loads((state/"task-queue.json").read_text())
budget=json.loads((state/"budget-policy.json").read_text())
history=[json.loads(p.read_text()) for p in sorted((state/"history").glob("*.json"))]
def table(items, fields):
    return "<table><tr>"+"".join("<th>"+escape(f)+"</th>" for f in fields)+"</tr>"+"".join("<tr>"+"".join("<td>"+escape(str(i.get(f,"")))+"</td>" for f in fields)+"</tr>" for i in items)+"</table>"
out=root/"dashboard.html"
out.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BAIOS Team</title><style>body{font:16px system-ui;max-width:960px;margin:32px auto;padding:16px;background:#f5f7fa;color:#172337}table{width:100%;border-collapse:collapse;background:white}td,th{padding:12px;border-bottom:1px solid #ddd;text-align:left}h1{color:#164e63}</style><h1>BAIOS Team Operations</h1><p>Offline pilot · Core access disabled · Scheduled execution disabled</p><h2>Task queue</h2>'+table(queue["tasks"],["id","title","status"])+'<h2>Run history</h2>'+table(history,["run_id","task","status","api_calls"])+'<h2>Budget policy</h2><pre>'+escape(json.dumps(budget,indent=2))+'</pre></html>',encoding="utf-8")
