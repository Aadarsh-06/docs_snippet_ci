# snippetci

Finds documentation code samples that don't parse or don't work, and stops new ones from being merged.

I built it after noticing that a published sample for verifying Cashfree webhooks could not run. This is an independent student project, not affiliated with Cashfree. It uses only public documentation and a made-up secret.

## What it found

Run on Cashfree's public docs export on 23 December 2026:

```text
Published docs: 1874 samples, 77 broken (21 distinct) on 24 pages
   21  java        body-rebuilt-with-newlines
   19  python      error
   13  php         missing-dollar
    8  json        error
    6  javascript  error
    5  javascript  wrong-result
    5  python      wrong-result
```

The full list is in [REPORT.md](REPORT.md). Counts include repeats of one sample across pages and archived API versions, which is why the distinct number matters more.

| Sample | Problem | Effect |
|---|---|---|
| Python, dispute webhook | `[` never closed | Will not run |
| Python, SDK | Tabs mixed with spaces | Will not run |
| Python, manual | Defines `raw_body`, uses `rawBody` | `NameError` |
| Node, SDK (dispute and incident pages) | Extra `)` | Will not run |
| Node, manual | `rawBody` never defined | A **genuine** webhook throws `ReferenceError` |
| PHP, SDK | `cashfree->` without `$` | Passes `php -l`, then a fatal error that `catch (Exception)` misses |
| Java | Rebuilds the body with `readLine() + '\n'` | A **genuine** webhook is rejected unless its body ends in a newline |

The last three parse correctly, or look right on a quick read. That is why this tool runs samples as well as parsing them.

Seen by reading, not reported by the tool: the Python SDK samples call `Cashfree()`, but version 6.0.7 of the SDK requires an environment argument. A manual Go sample subtracts a string from an integer, so it should not compile.

These are documentation bugs. They are not vulnerabilities in Cashfree's systems.

## Try it

```bash
pip install -e ".[test]" && python demo.py
```

You need Python 3.11+ and Node 20+. PHP, Go and Java are optional locally.

## Use it in CI

Record today's problems, then fail only on new ones:

```bash
python -m snippetci docs/*.md --write-baseline known.json
```

```bash
python -m snippetci docs/*.md --baseline known.json
```

Add `--run-samples` to execute hand-written signature samples as well. This runs code from the docs in a subprocess. It is not a sandbox, so use it only on docs you trust.

## Corrected samples

[`fixed/`](fixed) has a verifier for Python, Node, PHP, Go and Java. Each uses the raw bytes and a constant-time comparison. All five face the same nine cases: genuine webhooks (including odd spacing, a trailing newline and Hindi text), tampered bodies, changed timestamps, and wrong, empty or truncated signatures.

[`examples/`](examples) shows them in a Flask app and a Node server.

**Tested so far:** Python, Node and PHP 8.3 pass all nine cases. Go and Java are written but have not been run, because those toolchains were not on the development machine. The GitHub workflow requires all five languages, so its first run will settle that.

## How it avoids false alarms

- Python, JSON, JavaScript and PHP errors come from real parsers.
- Java, Go, C# and TypeScript use tree-sitter, which is less strict. Those results are marked `suspect` and never fail a build. PHP is treated the same way when it is not installed.
- Bare placeholders such as `{Client ID}`, wrong language tags and abbreviated JSON are advice, not errors.
- If the tool cannot tell how to call a sample, it does not report on it.

## Limits

- The Java and PHP behaviour checks are pattern rules, not executions of the published samples.
- Only hand-written HMAC samples in Python and JavaScript are executed. SDK samples are parsed only.
- The nine cases follow the signing method in the public docs and SDKs. They have not been compared with a real Cashfree webhook.
