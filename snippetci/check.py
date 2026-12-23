"""Syntax checks. Verdicts are deliberately conservative.

error        a real parser for that language rejects it
placeholder  parses once bare placeholders such as {Client ID} are quoted (never blocks CI)
suspect      only tree-sitter rejects it; needs a human look (never blocks CI)
mislabelled  valid code under the wrong language tag (never blocks CI)
fragment     part of an object, abbreviated with "...", or a signature listing
ok / skipped
"""
import ast
import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

FAILING = ("error",)
BARE_PLACEHOLDER = re.compile(r"""(?<=[=:(,])(\s*)(?:\{[A-Za-z][A-Za-z _-]*\}|<[A-Za-z][A-Za-z _-]*>)(?=\s*(?:[,;)\n]|$))""")


@dataclass
class Result:
    snippet: object
    verdict: str
    detail: str = ""


def _python(code):
    try:
        # Top-level await is legal in notebooks and async REPLs.
        compile(code, "<sample>", "exec", ast.PyCF_ONLY_AST | ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    except SyntaxError as e:
        return f"line {e.lineno}: {e.msg}"
    except ValueError as e:
        return str(e)


def _json(code):
    try:
        json.loads(code)
    except ValueError as e:
        return str(e)


_js_cache = {}


def _js_load(codes):
    """Parse many sources in one Node process; starting Node per sample is slow."""
    todo = [c for c in dict.fromkeys(codes) if c not in _js_cache]
    if not todo:
        return
    if not shutil.which("node"):
        _js_cache.update(dict.fromkeys(todo))
        return
    r = subprocess.run(
        ["node", "--no-warnings", "--experimental-vm-modules", str(Path(__file__).with_name("check_js.mjs"))],
        input=json.dumps(todo), capture_output=True, text=True, timeout=120, check=True)
    _js_cache.update(zip(todo, json.loads(r.stdout)))


def _js(code):
    _js_load([code])
    return _js_cache[code]


def _php(code):
    if not shutil.which("php"):
        return None
    with tempfile.TemporaryDirectory() as d:
        f = Path(d, "sample.php")
        f.write_text(_php_source(code))
        r = subprocess.run(["php", "-l", str(f)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        text = (r.stdout + r.stderr).strip().splitlines()
        return next((x for x in text if "rror" in x), "php -l failed").replace(str(f), "sample")


def _php_source(code):
    code = code.lstrip()
    return code if code.startswith("<?") else "<?php\n" + code


def _tree(lang, code):
    """First error line according to tree-sitter, or None."""
    try:
        from tree_sitter import Language, Parser
        if lang == "php":
            import tree_sitter_php as g
            language, code = g.language_php(), _php_source(code)
        elif lang == "typescript":
            import tree_sitter_typescript as g
            language = g.language_tsx()
        elif lang in ("java", "go", "csharp", "javascript"):
            g = __import__({"csharp": "tree_sitter_c_sharp"}.get(lang, f"tree_sitter_{lang}"))
            language = g.language()
        else:
            return None
    except ImportError:
        return None
    root = Parser(Language(language)).parse(code.encode()).root_node
    stack = [root] if root.has_error else []
    while stack:
        n = stack.pop()
        if n.type == "ERROR" or n.is_missing:
            return f"line {n.start_point[0] + 1}: unexpected or missing syntax"
        stack.extend(reversed([c for c in n.children if c.has_error or c.is_missing]))


SHELL = re.compile(r"^\s*(?:\$ |>>> |%|pip3? install|npm (?:i|install)|curl )", re.M)
COMMENT = re.compile(r"(?m)^\s*(?://|#).*$")


def _quoted(code):
    return BARE_PLACEHOLDER.sub(r'\1"placeholder"', code)


def _as_object(code):
    return "({" + COMMENT.sub("", code).strip().rstrip(",") + "})"


def _other_language(s):
    """Name the language a sample is really in, if its tag is plainly wrong."""
    code = COMMENT.sub("", s.code).strip()
    if s.lang != "json" and (_json(code) is None or _json("{" + code.rstrip(",") + "}") is None):
        return "JSON"
    if re.match(r"(?i)<!doctype html|<html|<script|<div", code):
        return "HTML"
    if re.match(r"curl\s", code):
        return "a shell command"
    if s.lang in ("python", "java") and re.search(r"\b(const|let|var|function)\b|\bimport .* from\b", code) \
            and shutil.which("node") and _js(s.code) is None:
        return "JavaScript"
    if s.lang == "javascript":
        if re.match(r'\{\s*"[^"]+"\s*:', code):
            return "JSON (and not strictly valid)"
        if re.match(r"using [\w.]+;", code):
            return "C#"
        if re.search(r"\) async \{", code):
            return "Dart"
        if re.search(r"\w\??: *\w", code) and _tree("typescript", s.code) is None:
            return "TypeScript"
        if not re.search(r"[;{}()=]", code):
            return "plain text"


def _is_fragment(s):
    if re.search(r"(?m)\.\.\.\s*$|\.\.\.\s*[,}\]]", s.code):
        return True
    if s.lang == "javascript":
        if re.match(r"\w+=\{", COMMENT.sub("", s.code).strip()):
            return True  # a lone JSX attribute
        # A bare list of callback signatures: name(arg: type)
        return all(re.fullmatch(r"\w+\(.*: *\w+.*\)", x.strip()) for x in s.code.splitlines() if x.strip())
    if s.lang != "json":
        return False
    lines = [x for x in s.code.splitlines() if x.strip()]
    return (_json("{" + s.code.strip().rstrip(",") + "}") is None
            or bool(re.search(r"(?m)(^|\s)//|/\*", s.code))
            or len(lines) > 1 and all(_json(x) is None for x in lines)          # one object per line
            or not s.code.lstrip().startswith(("{", "[", '"')) and _js(_as_object(s.code)) is None)


def _classify(s, error, parse, verdict="error"):
    """Turn a parse failure into the fairest verdict."""
    if other := _other_language(s):
        return Result(s, "mislabelled", f"this is {other}")
    if s.lang != "json" and SHELL.search(s.code):
        return Result(s, "skipped", "shell or REPL transcript")
    if _is_fragment(s):
        return Result(s, "fragment")
    if s.lang == "javascript" and re.search(r"(return\s*\(?|=>\s*\(?)\s*<\w", s.code):
        return Result(s, "suspect", "JSX that tree-sitter could not parse")
    quoted = _quoted(s.code)
    if s.lang != "json" and quoted != s.code and parse(quoted) is None:
        return Result(s, "placeholder", error)
    return Result(s, verdict, error)


def check(snippets):
    _js_load([v for s in snippets if s.lang == "javascript" for v in (s.code, _quoted(s.code))]
             + [_as_object(s.code) for s in snippets if s.lang == "json" and _json(s.code)])
    out = []
    for s in snippets:
        tree = lambda code, lang=s.lang: _tree(lang, code)
        verdict = "error"
        if s.lang == "python":
            parse = _python
        elif s.lang == "json":
            parse = _json
        elif s.lang == "javascript":
            # Node cannot parse JSX, so for JSX both parsers must object.
            parse = lambda code: None if re.search(r"<[A-Za-z/>]", code) and not _tree("javascript", code) else _js(code)
        elif s.lang == "php" and shutil.which("php"):
            parse = _php
        elif s.lang in ("php", "java", "go", "csharp", "typescript"):
            parse, verdict = tree, "suspect"
        else:
            out.append(Result(s, "skipped", "no checker"))
            continue
        error = parse(s.code)
        out.append(_classify(s, error, parse, verdict) if error else Result(s, "ok"))
    return out
