"""Two-part demo: check the live docs, then run the corrected samples.

python demo.py              downloads the public docs export (about 7 MB) once
python demo.py export.txt   uses a copy you already have
"""
import shutil
import subprocess
import sys
import urllib.request
from collections import Counter
from pathlib import Path

from snippetci.__main__ import analyse, blocks_ci, markdown
from snippetci.contract import cases, run_cli

URL = "https://www.cashfree.com/docs/llms-full.txt"
root = Path(__file__).parent
path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "llms-full.txt"
if not path.exists():
    print("Downloading", URL)
    request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 docs-snippet-check"})
    path.write_bytes(urllib.request.urlopen(request, timeout=60).read())

report = analyse([(URL, path.read_text(encoding="utf-8"))], run_samples=True)
(root / "REPORT.md").write_text(markdown(report))
bad = [f for f in report["findings"] if blocks_ci(f)]
print(f"\nPublished docs: {report['samples']} samples, {len(bad)} broken "
      f"({len({f['id'] for f in bad})} distinct) on {len({f['page'] for f in bad})} pages")
for (kind, lang), n in Counter((f["kind"], f["lang"]) for f in bad).most_common():
    print(f"  {n:3}  {lang:<11} {kind}")

print("\nCorrected samples against the webhook contract:")
commands = {"python": [sys.executable, "cli.py"], "node": ["node", "cli.js"], "php": ["php", "cli.php"]}
for lang, command in commands.items():
    if not shutil.which(command[0]):
        print(f"  {lang:<7} skipped (not installed)")
        continue
    results = [run_cli(command, c, cwd=root / "fixed" / lang) is c["accept"] for c in cases()]
    print(f"  {lang:<7} {sum(results)}/{len(results)} cases correct")
print("  go, java: run in CI (see tests/test_fixed_samples.py)")
print("\nFull list written to REPORT.md")
