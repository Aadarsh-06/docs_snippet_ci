import json

import pytest

from snippetci.__main__ import analyse, main
from snippetci.contract import BODY, SECRET, TS, sign


def md(lang, code):
    return f"Source: https://docs.test/page\n\n```{lang} Title theme={{\"dark\"}}\n{code}\n```\n"


def kinds(lang, code, **kw):
    return [f["kind"] for f in analyse([("x.md", md(lang, code))], **kw)["findings"]]


@pytest.mark.parametrize("lang,code,expected", [
    ("python", "sig = headers['x-sig'\nx = 1", ["error"]),
    ("python", "def f():\n\t\t# c\n    a = 1\n\t\tb = 2", ["error"]),
    ("python", "Client.Id = {Client ID}\nx = 1", ["advice/placeholder"]),
    ("python", "import X from 'x';\nconst a = 1;", ["advice/mislabelled"]),
    ("javascript", '// comment\n{"a": {"b": 1}}', ["advice/mislabelled"]),
    ("java", '{"a": 1}', ["advice/mislabelled"]),
    ("javascript", "onVerify(id: string)", []),
    ("javascript", "function f(id: string) { return id }", ["advice/mislabelled"]),
    ("javascript", "Account Name: A CORP", ["advice/mislabelled"]),
    ("javascript", "using A.B;\npublic class C {}", ["advice/mislabelled"]),
    ("javascript", "f: (a, b) async {\n var u = a.url!;\n}", ["advice/mislabelled"]),
    ("javascript", "// c\nonLoad={e => {\n return 1;\n}}", []),
    ("json", "curl https://x.test", ["advice/mislabelled"]),
    ("json", "provider: 'x'", []),
    ("json", '{"a":1}\n{"a":2}', []),
    ("javascript", "class A { ...\n f() {} }", []),
    ("python", "await client.get()", []),
    ("python", "$ pip install thing", []),
    ("json", '{"a": failed}', ["error"]),
    ("json", '"a": {"b": 1}', []),
    ("json", '{"a": 1, ...}', []),
    ("json", '{"url": "https://x.test", "a": oops}', ["error"]),
    ("javascript", "f(a, b))", ["error"]),
    ("javascript", "const k = <client secret>;", ["advice/placeholder"]),
    ("javascript", "import a from 'a';\nawait a();", []),
    ("javascript", "return 1", []),
    ("javascript", "const x = <App />;", []),
    ("text", "anything (", []),
])
def test_syntax_verdicts(lang, code, expected):
    assert kinds(lang, code) == expected


def test_location_and_source():
    f = analyse([("x.md", md("python", "x = ("))])["findings"][0]
    assert (f["page"], f["line"]) == ("https://docs.test/page", 3)


def test_samples_inside_callouts():
    quoted = "> [!NOTE]\n>\n> ```python Title\n> def f(:\n>     pass\n> ```\n\n```json\n{\n```\n"
    r = analyse([("x.md", quoted)])
    assert [(f["lang"], f["line"]) for f in r["findings"]] == [("python", 3), ("json", 8)]
    # A leading ">" inside an ordinary block is content, not a callout.
    assert kinds("text", "> hello") == []


def test_java_newline_rule():
    bad = "while ((line = r.readLine()) != null) { b.append(line).append('\\n'); } h(\"x-webhook-signature\");"
    assert "body-rebuilt-with-newlines" in kinds("java", "class A { void f() {" + bad + "} }")


def test_php_missing_dollar_rule():
    code = "<?php\n// x-webhook-signature\n$r = %s->verify($a->b, $c);"
    assert "missing-dollar" in kinds("php", code % "cashfree")
    assert "missing-dollar" not in kinds("php", code % "$cashfree")


PY = """def check():
    raw_body = request.data
    ts = request.headers['x-webhook-timestamp']
    secret_key = bytes("SECRET", 'utf-8')
    return str(base64.b64encode(hmac.new(secret_key, bytes(ts + %s, 'utf-8'), hashlib.sha256).digest()), 'utf-8')
"""


def test_executes_samples():
    assert "wrong-result" not in kinds("python", PY % "raw_body.decode()", run_samples=True)
    r = analyse([("x.md", md("python", PY % "rawBody"))], run_samples=True)
    assert "NameError" in r["findings"][-1]["detail"]
    assert "wrong-result" in kinds("python", PY % "raw_body.decode() + '\\n'", run_samples=True)


def test_harness_supplies_arguments_and_require():
    js = """const crypto = require('crypto');
function f(ts, req) {
  const secretKey = "x"; // x-webhook-timestamp
  return crypto.createHmac('sha256', secretKey).update(ts + req.rawBody).digest('base64');
}"""
    assert kinds("javascript", js, run_samples=True) == []
    py = PY.replace("check()", "check(request)") % "raw_body.decode()"
    assert "wrong-result" not in kinds("python", py, run_samples=True)
    unknown = PY.replace("check()", "check(mystery)") % "raw_body.decode()"
    assert analyse([("x.md", md("python", unknown))], run_samples=True)["executed"] == 0


def test_baseline_only_fails_on_new(tmp_path):
    doc, base = tmp_path / "d.md", tmp_path / "b.json"
    doc.write_text(md("python", "x = ("))
    assert main([str(doc)]) == 1
    assert main([str(doc), "--write-baseline", str(base)]) == 0
    assert main([str(doc), "--baseline", str(base)]) == 0
    doc.write_text(doc.read_text() + md("json", "{"))
    assert main([str(doc), "--baseline", str(base)]) == 1
    assert len(json.loads(base.read_text())) == 1


def test_signature_known_vector():
    # Computed independently: printf '%s' "$TS$BODY" | openssl dgst -sha256 -hmac "$SECRET" -binary | base64
    assert sign(b'{"a":1}', TS, SECRET) == "+S0xX9tcHmL2tum9sCxosphxeM0GYAyOOA95jhxcQf0="


def test_flask_example(monkeypatch):
    pytest.importorskip("flask")
    monkeypatch.setenv("CASHFREE_CLIENT_SECRET", SECRET)
    from examples.flask_app import app
    post = lambda body, sig: app.test_client().post(
        "/webhook", data=body, headers={"x-webhook-timestamp": TS, "x-webhook-signature": sig}).status_code
    assert post(BODY, sign(BODY)) == 200
    assert post(BODY + b" ", sign(BODY)) == 401
    assert post(BODY, "") == 401


def test_node_example():
    import http.client
    import os
    import pathlib
    import subprocess
    script = pathlib.Path(__file__).parents[1] / "examples/node_server.js"
    server = subprocess.Popen(["node", str(script)], stdout=subprocess.PIPE, text=True,
                              env={**os.environ, "PORT": "0", "CASHFREE_CLIENT_SECRET": SECRET})
    try:
        port = int(server.stdout.readline().split()[1])

        def post(body, headers):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("POST", "/webhook", body, headers)
            return c.getresponse().status
        good = {"x-webhook-timestamp": TS, "x-webhook-signature": sign(BODY)}
        assert post(BODY, good) == 200
        assert post(BODY + b" ", good) == 401
        assert post(BODY, {}) == 401
    finally:
        server.kill()
        server.wait()


def test_added_newline_breaks_a_genuine_signature():
    # What the published Java sample does to a body with no final newline.
    assert sign(BODY + b"\n") != sign(BODY)
