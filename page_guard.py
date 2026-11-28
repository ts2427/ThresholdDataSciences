"""Words the hurricane page must not contain (Tim's decisions, 2026-11-28). The site build stops if one appears.

The page mentions neither AI nor the author's employer; the data repository's AI_ASSISTANCE.md carries the AI
disclosure. Every term is matched case-insensitively at word boundaries, in the built page's text and attributes.

The employer's name is never written into this repository (that would itself name the employer). It is read from the
environment variable PAGE_GUARD_PRIVATE_TERMS (comma-separated) or from the untracked file
hurricane-resilience/private_notes/page_guard_terms.txt (one term per line); private_terms() says which, and the
build prints a warning when neither is set.
"""
import html as htmllib
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARDED = {"analysis/when-the-network-goes-dark/index.html"}
PRIVATE_FILE = HERE / "hurricane-resilience" / "private_notes" / "page_guard_terms.txt"

AI_TERMS = ["AI", "artificial intelligence", "assistant", "LLM", "language model", "Claude", "Anthropic", "ChatGPT"]
EMPLOYER_TERMS = ["employer", "cable operator", "works for"]
# Providers are never named on the page (standing rule); also kept as greps in the release checks.
PROVIDER_TERMS = ["AT&T", "Verizon", "T-Mobile", "Sprint", "UScellular", "U.S. Cellular", "Uniti", "Southern Linc",
                  "Gulf Power", "Comcast", "Charter Communications", "Cox Communications", "Mediacom", "Altice"]

# Ordinary words the AI pattern would otherwise catch, with why each is allowed (none needed so far: see
# tests/test_page_guard.py, which runs the guard on the built page and on ordinary words).
ALLOWED = {}


def _pattern(term: str) -> re.Pattern:
    return re.compile(rf"(?<![\w&-]){re.escape(term)}(?![\w&-])", re.I)


def private_terms() -> tuple:
    """(terms, where they came from)."""
    env = os.environ.get("PAGE_GUARD_PRIVATE_TERMS", "")
    if env.strip():
        return [t.strip() for t in env.split(",") if t.strip()], "PAGE_GUARD_PRIVATE_TERMS"
    if PRIVATE_FILE.exists():
        terms = [ln.strip() for ln in PRIVATE_FILE.read_text(encoding="utf-8").splitlines()
                 if ln.strip() and not ln.startswith("#")]
        return terms, str(PRIVATE_FILE.relative_to(HERE))
    return [], ""


def page_text(html: str) -> str:
    """What a reader can see or a crawler read: text and attribute values, with tags and inline code removed."""
    html = re.sub(r"<script\b[^>]*\bsrc=[^>]*>\s*</script>", " ", html, flags=re.I)
    attrs = " ".join(m.group(2) for m in re.finditer(r'\b(alt|title|aria-label|content|value)="([^"]*)"', html))
    text = re.sub(r"<[^>]+>", " ", html)
    return htmllib.unescape(text + " " + attrs)


def hits(html: str, extra=()) -> list:
    """(term, kind, context) for every forbidden term in the page."""
    text = page_text(html)
    out = []
    for kind, terms in (("AI", AI_TERMS), ("employer", EMPLOYER_TERMS + list(extra)), ("provider", PROVIDER_TERMS)):
        for t in terms:
            for m in _pattern(t).finditer(text):
                ctx = text[max(0, m.start() - 40):m.end() + 40].replace("\n", " ")
                if any(a in ctx for a in ALLOWED):
                    continue
                out.append((t if kind != "employer" or t in EMPLOYER_TERMS else "(private term)", kind, ctx.strip()))
    return out


def check(relpath: str, html: str) -> None:
    if relpath.replace("\\", "/") not in GUARDED:
        return
    extra, where = private_terms()
    if not where:
        print("WARNING: page guard: no private employer terms set (PAGE_GUARD_PRIVATE_TERMS or "
              "hurricane-resilience/private_notes/page_guard_terms.txt); the employer's name is not checked")
    found = hits(html, extra)
    if found:
        lines = "\n".join(f"  [{k}] {t}: ...{c}..." if k != "employer" or t != "(private term)"
                          else f"  [{k}] a private term" for t, k, c in found[:20])
        raise SystemExit(f"page guard: {relpath} contains {len(found)} forbidden term(s):\n{lines}")
