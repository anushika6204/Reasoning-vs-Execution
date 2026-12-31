"""Interactive web dashboard for the Reasoning vs Execution assessment.

Uses only the Python standard library and delegates all agent logic to the
existing, tested src.reasoning_vs_execution module.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from src.reasoning_vs_execution import (
    PRICE_CATALOG,
    compare,
    execute,
    reason,
    verify_answer,
)

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reasoning vs Execution | Agent Lab</title>
<style>
:root{--bg:#0b1020;--panel:#141c31;--panel2:#19243c;--line:#2a3856;--text:#eef3ff;--muted:#9aa9c4;--cyan:#6ee7e0;--blue:#8aa8ff;--green:#7ce2a3;--amber:#ffc879}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 12% 0%,#1c3150 0,transparent 32%),var(--bg);color:var(--text);font:15px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif}
.wrap{max-width:1120px;margin:auto;padding:36px 22px 70px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px}.brand{font-size:12px;letter-spacing:.16em;color:var(--cyan);font-weight:800}.pill{border:1px solid var(--line);border-radius:99px;padding:7px 12px;color:var(--muted);font-size:12px}
h1{font-size:clamp(32px,5vw,54px);line-height:1.05;letter-spacing:-.04em;margin:40px 0 12px;max-width:760px}h1 span{color:var(--cyan)}.intro{color:var(--muted);max-width:720px;margin:0 0 28px}
.layout{display:grid;grid-template-columns:340px 1fr;gap:18px}.panel{background:linear-gradient(160deg,#18243b,var(--panel));border:1px solid var(--line);border-radius:18px;padding:22px;box-shadow:0 18px 50px #0002}.panel h2{font-size:17px;margin:0 0 5px}.sub{font-size:12px;color:var(--muted);margin-bottom:20px}
label{display:block;font-size:12px;color:var(--muted);margin:14px 0 6px}input,select{width:100%;border:1px solid var(--line);background:#0d1528;color:var(--text);padding:12px;border-radius:10px;font:inherit;outline:none}input:focus,select:focus{border-color:var(--cyan)}
button{border:0;border-radius:11px;padding:12px 16px;font:inherit;font-weight:750;cursor:pointer;background:var(--cyan);color:#082026;width:100%;margin-top:20px}button:disabled{opacity:.6;cursor:wait}.hint{font-size:11px;color:var(--muted);margin-top:12px}
.results{display:grid;grid-template-columns:1fr 1fr;gap:12px}.metric{background:#0d1528;border:1px solid var(--line);border-radius:13px;padding:15px}.metric small{display:block;color:var(--muted);font-size:11px}.metric strong{font-size:25px;display:block;margin-top:4px;letter-spacing:-.03em}.reason strong{color:var(--amber)}.execution strong{color:var(--green)}
.section{margin-top:18px}.section h3{font-size:13px;color:var(--muted);font-weight:700;margin:0 0 10px}.trace{font:12px/1.7 ui-monospace,SFMono-Regular,Consolas,monospace;background:#0b1325;border:1px solid var(--line);padding:13px;border-radius:11px;white-space:pre-wrap;overflow-wrap:anywhere;color:#c8d5ed;min-height:64px}
.status{margin-top:12px;color:var(--muted);font-size:12px}.status.error{color:#ff9c9c}.status.ok{color:var(--green)}.bar{display:flex;justify-content:space-between;gap:10px;align-items:center;margin-top:18px}.bar span{font-size:11px;color:var(--muted)}.secondary{background:transparent;border:1px solid var(--line);color:var(--text);width:auto;margin:0;padding:8px 12px;font-size:12px}
footer{margin-top:22px;color:var(--muted);font-size:11px;text-align:center}
@media(max-width:800px){.layout{grid-template-columns:1fr}.wrap{padding-top:22px}.results{grid-template-columns:1fr 1fr}}@media(max-width:430px){.results{grid-template-columns:1fr}.top{align-items:flex-start;flex-direction:column}}
</style></head>
<body><main class="wrap">
<div class="top"><div class="brand">AGENT SYSTEMS / LAB 01</div><div class="pill">Deterministic tools · No API key required</div></div>
<h1>Reasoning vs <span>Execution.</span></h1>
<p class="intro">See the difference between an agent that estimates from assumptions and one that follows a plan, calls registered tools, and verifies the result. Change the inputs and run both agents live.</p>
<div class="layout">
<section class="panel"><h2>Configure a pricing task</h2><div class="sub">Choose a catalog item and adjust the calculation.</div>
<label for="item">PRODUCT</label><select id="item"><option value="laptop">Laptop · $800.00</option><option value="mouse">Mouse · $20.00</option><option value="keyboard">Keyboard · $45.00</option><option value="monitor">Monitor · $250.00</option></select>
<label for="discount">DISCOUNT (%)</label><input id="discount" type="number" min="0" max="100" step="0.1" value="10">
<label for="tax">TAX (%)</label><input id="tax" type="number" min="0" max="100" step="0.1" value="18">
<label for="fee">OPTIONAL FIXED FEE ($)</label><input id="fee" type="number" min="0" step="0.01" placeholder="Leave blank for no fee">
<button id="run" onclick="runComparison()">Run agent comparison ↗</button>
<div class="hint">All calculations use the project's local deterministic tool registry. No external calls or stored data.</div><div id="status" class="status">Ready when you are.</div>
</section>
<section class="panel"><div class="bar"><div><h2>Live comparison</h2><div class="sub">Outputs from the actual Python agents</div></div><button class="secondary" onclick="loadExample()">Reset example</button></div>
<div class="results">
<div class="metric reason"><small>REASONING-ONLY ESTIMATE</small><strong id="reason-answer">—</strong><small id="reason-correct">0 tool calls</small></div>
<div class="metric execution"><small>REASON + EXECUTION</small><strong id="exec-answer">—</strong><small id="exec-correct">—</small></div>
<div class="metric"><small>EXECUTION TOOL CALLS</small><strong id="calls">—</strong><small>Registered local tools</small></div>
<div class="metric"><small>ILLUSTRATIVE TOOL COST</small><strong id="cost">—</strong><small>$0.01 per call</small></div>
</div>
<div class="section"><h3>REASONED PLAN · ORDERED STEPS</h3><div class="trace" id="plan">Run a task to see the plan.</div></div>
<div class="section"><h3>EXECUTION TRACE</h3><div class="trace" id="trace">Tool calls and intermediate outputs will appear here.</div></div>
<div class="section"><h3>VERIFIER</h3><div class="trace" id="verify">Independent one-cent check will appear here.</div></div>
</section></div>
<footer>Reasoning vs Execution · Hands-on agent architecture · Python standard library</footer>
</main>
<script>
const money=n=>'$'+Number(n).toFixed(2);
async function runComparison(){
 const button=document.getElementById('run'),status=document.getElementById('status');
 const task={item:document.getElementById('item').value,discount:Number(document.getElementById('discount').value),tax:Number(document.getElementById('tax').value)};
 const fee=document.getElementById('fee').value;if(fee.trim()!=='')task.fee=Number(fee);
 button.disabled=true;button.textContent='Running agents…';status.className='status';status.textContent='Executing the comparison…';
 try{
  const response=await fetch('/api/compare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(task)});
  const data=await response.json();if(!response.ok)throw new Error(data.error||'Request failed');
  document.getElementById('reason-answer').textContent=money(data.reasoning.answer);
  document.getElementById('reason-correct').textContent=(data.reasoning.correct?'Correct':'Not within 1¢')+' · 0 tool calls';
  document.getElementById('exec-answer').textContent=money(data.execution.answer);
  document.getElementById('exec-correct').textContent=(data.execution.correct?'Correct':'Not within 1¢')+' · '+data.execution.seconds.toFixed(6)+' sec';
  document.getElementById('calls').textContent=data.execution.tool_calls;
  document.getElementById('cost').textContent=money(data.execution.tool_cost);
  document.getElementById('plan').textContent=data.plan.map((s,i)=>(i+1)+'. '+s.join(' → ')).join('\n');
  document.getElementById('trace').textContent=data.trace.join('\n');
  document.getElementById('verify').textContent=data.verified?'✓ Executed answer independently verified within $0.01.':'✕ Verification failed.';
  status.className='status ok';status.textContent='Comparison complete · Expected total '+money(data.expected);
 }catch(error){status.className='status error';status.textContent=error.message}
 finally{button.disabled=false;button.textContent='Run agent comparison ↗'}
}
function loadExample(){document.getElementById('item').value='laptop';document.getElementById('discount').value='10';document.getElementById('tax').value='18';document.getElementById('fee').value='';runComparison()}
runComparison();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            self._send(200, b'{"status":"ok"}', "application/json; charset=utf-8")
        elif path == "/":
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        else:
            self._send(404, b'{"error":"Not found"}', "application/json; charset=utf-8")

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/compare":
            self._send(404, b'{"error":"Not found"}', "application/json; charset=utf-8")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 1 or size > 8192:
                raise ValueError("Request body must be between 1 and 8192 bytes")
            task = json.loads(self.rfile.read(size).decode("utf-8"))
            plan = reason(task)
            expected, _ = execute(plan)
            rows = compare(task, expected)
            reasoning, execution = rows
            plan_text = [list(step) for step in plan]
            trace = [f"step {i}: {step[0]}{step[1:]}" for i, step in enumerate(plan, 1)]
            result = {
                "plan": plan_text,
                "reasoning": reasoning,
                "execution": execution,
                "expected": expected,
                "verified": verify_answer(task, execution["answer"]),
                "trace": trace,
            }
            self._send(200, json.dumps(result, allow_nan=False).encode(), "application/json; charset=utf-8")
        except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            body = json.dumps({"error": str(exc)}).encode()
            self._send(400, body, "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args: object) -> None:
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Reasoning vs Execution dashboard listening on 0.0.0.0:{port}", flush=True)
    server.serve_forever()
