"""Mistakes in webhook samples that parse cleanly but behave wrongly."""
import re

RULES = [
    ("body-rebuilt-with-newlines", "error", ("java",),
     re.compile(r"readLine\(\).*?append\(line\)\.append\('\\n'\)", re.S),
     "Rebuilds the body with readLine() + '\\n'. A body without a final newline gains one, so genuine webhooks are rejected."),
    ("missing-dollar", "error", ("php",),
     re.compile(r"(?:=|return|\(|;|\{)\s*[a-z_]\w*->"),
     "Variable is missing its $. PHP 8 parses this as a constant, then stops with an uncaught Error that catch (Exception) misses."),
    ("swallowed-verification-error", "advice", ("python", "php", "java", "csharp", "javascript"),
     re.compile(r"except\s*:\s*(?:#[^\n]*\s*)*\Z|catch\s*\([^)]*\)\s*\{\s*(?://[^\n]*\s*)*\}"),
     "A failed verification is caught and ignored, so copied code carries on as if it had passed."),
    ("non-constant-time-compare", "advice", ("python", "php", "java", "go", "javascript"),
     re.compile(r"(?:signature|sig\w*)\w*\s*={2,3}\s*\$?\w*(?:signature|sig)\w*", re.I),
     "Compares signatures with ==. Prefer a constant-time comparison."),
]


def is_webhook_sample(s):
    return "x-webhook-signature" in s.code or "PGVerifyWebhookSignature" in s.code or ("hmac" in s.code.lower() and "signature" in s.code.lower())


def apply(snippets):
    return [(s, name, level, message) for s in snippets if is_webhook_sample(s)
            for name, level, langs, pattern, message in RULES if s.lang in langs and pattern.search(s.code)]
