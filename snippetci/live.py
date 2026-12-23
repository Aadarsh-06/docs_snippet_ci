"""Run the published manual-verification samples against one genuine webhook.

This EXECUTES code taken from the docs, in a subprocess with a stub request and a
time limit. That is not a sandbox: only use it on documentation you trust.
Only the secret is filled in. Nothing else in a sample is repaired.
"""
import base64
import json
import re
import shutil
import subprocess
import sys

from .contract import BODY, SECRET, TS, sign

SECRET_LITERAL = re.compile(r"""(\$?\bsecret_?key\s*=\s*(?:bytes\(\s*)?|\$key\s*=\s*)(?:"[^"]*"|'[^']*'|<[^>\n]*>)""", re.I)

PY_HARNESS = r'''
import base64, hashlib, hmac, json, sys, types
i = json.load(sys.stdin)
body = base64.b64decode(i["body"])
request = types.SimpleNamespace(data=body, headers={"x-webhook-timestamp": i["ts"], "x-webhook-signature": i["sig"]})
ns = {"request": request, "base64": base64, "hashlib": hashlib, "hmac": hmac, "json": json}
try:
    exec(compile(i["code"], "<docs sample>", "exec"), ns)
    out = ns[i["name"]](*[{"request": request, "ts": i["ts"], "body": body.decode()}[a] for a in i["args"]])
    ok = out == i["sig"] if isinstance(out, str) else bool(out)
    print(json.dumps({"ok": ok, "why": "" if ok else "rejected a genuine webhook"}))
except Exception as e:
    print(json.dumps({"ok": False, "why": f"{type(e).__name__}: {e}"}))
'''

JS_HARNESS = r'''
const vm = require('node:vm'), crypto = require('node:crypto');
const i = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const req = { rawBody: Buffer.from(i.body, 'base64').toString(), headers: { 'x-webhook-timestamp': i.ts, 'x-webhook-signature': i.sig } };
try {
  const ctx = vm.createContext({ crypto, require: (m) => { if (/^(node:)?crypto$/.test(m)) return crypto; throw new Error(`module ${m} not provided`); }, req, request: req, console: { log() {} }, i });
  vm.runInContext(i.code, ctx, { timeout: 5000 });
  const out = vm.runInContext(`${i.name}(${i.args.map((a) => ({ request: 'req', ts: 'i.ts', body: 'req.rawBody' })[a])})`, ctx, { timeout: 5000 });
  const ok = typeof out === 'string' ? out === i.sig : Boolean(out);
  console.log(JSON.stringify({ ok, why: ok ? '' : 'rejected a genuine webhook' }));
} catch (e) { console.log(JSON.stringify({ ok: false, why: `${e.name}: ${e.message}` })); }
'''


def _argument(name):
    """Match a sample's parameter to the value its author clearly meant."""
    name = name.split(":")[0].split("=")[0].strip().lower()
    if name in ("req", "request"):
        return "request"
    if name in ("ts", "timestamp"):
        return "ts"
    if name in ("rawbody", "raw_body", "body", "payload"):
        return "body"


def is_candidate(s):
    """Hand-written HMAC samples only; SDK samples need the SDK installed."""
    return s.lang in ("python", "javascript") and "x-webhook-timestamp" in s.code \
        and re.search(r"hmac", s.code, re.I) and "PGVerifyWebhookSignature" not in s.code


def run(s):
    code, filled = SECRET_LITERAL.subn(lambda m: m[1] + json.dumps(SECRET), s.code)
    name = re.search(r"\b(?:def|function)\s+(\w+)\s*\(([^)]*)\)", code)
    if not name or not filled:
        return None
    args = [_argument(a) for a in name[2].split(",") if a.strip()]
    if None in args:
        return None  # We cannot tell how to call it, so say nothing.
    job = dict(code=code, name=name[1], args=args, ts=TS, sig=sign(BODY), body=base64.b64encode(BODY).decode())
    command = [sys.executable, "-I", "-c", PY_HARNESS] if s.lang == "python" else ["node", "-e", JS_HARNESS]
    if not shutil.which(command[0]):
        return None
    r = subprocess.run(command, input=json.dumps(job), capture_output=True, text=True, timeout=20)
    if r.returncode:
        return dict(ok=False, why=(r.stderr.strip().splitlines() or ["crashed"])[-1])
    return json.loads(r.stdout.strip().splitlines()[-1])
