"""Behavioural contract for webhook verification: what must be accepted and rejected.

Signature = base64(HMAC-SHA256(secret, timestamp + raw_body)), the algorithm in
Cashfree's docs and in its published Python and Node SDKs. The secret is made up.
"""
import base64
import hashlib
import hmac
import json
import subprocess

SECRET = "test_secret_not_real"
TS = "1617695238078"


def sign(body, ts=TS, secret=SECRET):
    return base64.b64encode(hmac.new(secret.encode(), ts.encode() + body, hashlib.sha256).digest()).decode()


BODY = b'{"data":{"order":{"order_id":"o_1","order_amount":1.00}},"type":"PAYMENT_SUCCESS_WEBHOOK"}'
SPACED = b'{ "type" : "X",\n  "data": {"amount": 10.50} }'
UNICODE = '{"type":"X","data":{"name":"आदर्श ₹"}}'.encode()


def cases():
    good = sign(BODY)
    row = lambda name, ok, body=BODY, ts=TS, sig=good: dict(name=name, accept=ok, body=body, timestamp=ts, signature=sig)
    return [
        row("genuine webhook", True),
        row("unusual spacing and newline kept", True, SPACED, sig=sign(SPACED)),
        row("trailing newline kept", True, BODY + b"\n", sig=sign(BODY + b"\n")),
        row("Hindi and rupee characters", True, UNICODE, sig=sign(UNICODE)),
        row("tampered amount", False, BODY.replace(b"1.00", b"9.00")),
        row("changed timestamp", False, ts="1617695238079"),
        row("signed with another secret", False, sig=sign(BODY, secret="other")),
        row("empty signature", False, sig=""),
        row("truncated signature", False, sig=good[:-4]),
    ]


def run_cli(command, case, secret=SECRET, cwd=None):
    """Run a verifier that reads JSON on stdin. Exit 0 = accepted, 1 = rejected."""
    payload = json.dumps(dict(secret=secret, timestamp=case["timestamp"], signature=case["signature"],
                              body_b64=base64.b64encode(case["body"]).decode()))
    r = subprocess.run(command, input=payload, capture_output=True, text=True, timeout=90, cwd=cwd)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"{command[0]} crashed ({r.returncode}): {(r.stderr or r.stdout)[-400:]}")
    return r.returncode == 0
