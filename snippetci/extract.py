"""Pull fenced code blocks out of Markdown or an llms-full.txt export."""
import hashlib
import re
import textwrap
from dataclasses import dataclass

ALIASES = {
    "py": "python", "python3": "python", "js": "javascript", "node": "javascript",
    "golang": "go", "cs": "csharp", "c#": "csharp", "ts": "typescript",
}
QUOTE = re.compile(r"^\s*(?:> ?)+")  # callouts put "> " before every line
FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([\w+#.-]*)(.*)$")
SOURCE = re.compile(r"^\s*(?:Source|URL): *(https?://\S+)", re.I)


@dataclass(frozen=True)
class Snippet:
    page: str
    line: int
    lang: str
    code: str

    @property
    def id(self):
        """Stable across whitespace-only edits and moves between pages."""
        body = re.sub(r"\s+", " ", self.code).strip()
        return hashlib.sha256(f"{self.lang}\n{body}".encode()).hexdigest()[:12]


def extract(text, page=""):
    out, fence, quoted = [], None, False
    for number, line in enumerate(text.split("\n"), 1):
        if fence is None:
            quoted = bool(QUOTE.match(line))
        if quoted:
            line = QUOTE.sub("", line, count=1)
        if fence is None:
            if m := SOURCE.match(line):
                page = m[1]
            elif m := FENCE.match(line):
                fence, lang, start, buf = m[2], m[3].lower(), number, []
        elif re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), line.strip()):
            code = textwrap.dedent("\n".join(buf))
            if code.strip():
                out.append(Snippet(page, start, ALIASES.get(lang, lang), code))
            fence = None
        else:
            buf.append(line)
    return out
