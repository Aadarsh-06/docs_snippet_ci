"""python -m snippetci docs.md [more files] [--run-samples] [--baseline F] [--json F] [--markdown F]"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from . import live, rules
from .check import FAILING, check
from .extract import extract


def analyse(texts, run_samples=False):
    snippets = [s for name, text in texts for s in extract(text, name)]
    findings = []
    add = lambda s, kind, detail: findings.append(
        dict(id=f"{kind}:{s.id}", kind=kind, lang=s.lang, page=s.page, line=s.line, detail=detail))
    results = check(snippets)
    for r in results:
        if r.verdict in FAILING or r.verdict == "suspect":
            add(r.snippet, r.verdict, r.detail)
        elif r.verdict in ("mislabelled", "placeholder"):
            add(r.snippet, f"advice/{r.verdict}", r.detail)
    for s, name, level, message in rules.apply(snippets):
        add(s, name if level == "error" else f"advice/{name}", message)
    ran = 0
    if run_samples:
        parsed = {id(r.snippet) for r in results if r.verdict in ("ok", "placeholder")}
        for s in snippets:
            if id(s) in parsed and live.is_candidate(s) and (out := live.run(s)):
                ran += 1
                if not out["ok"]:
                    add(s, "wrong-result", out["why"])
    by_lang = {}
    for r in results:
        by_lang.setdefault(r.snippet.lang or "(none)", Counter())[r.verdict] += 1
    return dict(samples=len(snippets), executed=ran, by_language=by_lang, findings=findings)


def blocks_ci(f):
    return f["kind"] != "suspect" and not f["kind"].startswith("advice/")


def markdown(report):
    kinds = ["ok", "error", "mislabelled", "placeholder", "suspect", "fragment"]
    checked = {k: v for k, v in report["by_language"].items() if set(v) - {"skipped"}}
    out = ["# Documentation sample report", "",
           f"{report['samples']} code blocks found; {report['executed']} signature samples executed.", "",
           "| Language | " + " | ".join(kinds) + " |", "|---" * (len(kinds) + 1) + "|"]
    for lang, c in sorted(checked.items(), key=lambda x: -sum(x[1].values())):
        out.append(f"| {lang} | " + " | ".join(str(c.get(k, 0)) for k in kinds) + " |")
    groups = {}
    for f in report["findings"]:
        groups.setdefault(f["kind"], {}).setdefault((f["id"], f["lang"], f["detail"]), []).append(f)
    order = lambda k: (k.startswith("advice/"), k == "suspect", k)
    for kind in sorted(groups, key=order):
        total = sum(map(len, groups[kind].values()))
        out += ["", f"## {kind} ({total} occurrences, {len(groups[kind])} distinct samples)", ""]
        for (_, lang, detail), fs in groups[kind].items():
            pages = list(dict.fromkeys(f["page"] for f in fs))
            # Show a current page in preference to an archived one.
            pages.sort(key=lambda p: "/previous/" in p)
            more = f" and {len(pages) - 1} more" if len(pages) > 1 else ""
            out.append(f"- **{lang}** {detail} <br>{pages[0]}{more}")
    return "\n".join(out) + "\n"


def main(argv=None):
    a = argparse.ArgumentParser(prog="snippetci", description="Check that documentation samples parse and work.")
    a.add_argument("files", nargs="+", type=Path)
    a.add_argument("--run-samples", action="store_true", help="execute signature samples (trusted docs only)")
    a.add_argument("--baseline", type=Path, help="known findings; only new ones fail the build")
    a.add_argument("--write-baseline", type=Path)
    a.add_argument("--json", type=Path)
    a.add_argument("--markdown", type=Path)
    o = a.parse_args(argv)
    report = analyse([(str(f), f.read_text(encoding="utf-8")) for f in o.files], o.run_samples)
    blocking = [f for f in report["findings"] if blocks_ci(f)]
    if o.json:
        o.json.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    if o.markdown:
        o.markdown.write_text(markdown(report))
    if o.write_baseline:
        o.write_baseline.write_text(json.dumps(sorted({f["id"] for f in blocking}), indent=1))
        return 0
    known = set(json.loads(o.baseline.read_text())) if o.baseline else set()
    new = [f for f in blocking if f["id"] not in known]
    for f in new:
        print(f"{f['page']}:{f['line']}: [{f['kind']}] {f['lang']}: {f['detail']}")
    print(f"{report['samples']} samples, {len(blocking)} problems, {len(new)} new")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
