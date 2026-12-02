"""Words the hurricane page must not contain (Tim's decisions, 2026-11-28). The site build stops if one appears.

build.py calls check() on every page it writes; only the pages in GUARDED are checked. The built page's text and
attribute values (alt, title, aria-label, content, value) are searched, case-insensitively and at word boundaries, for
three lists:

- AI_TERMS: the page does not mention AI (the data repository's AI_ASSISTANCE.md carries the disclosure);
- EMPLOYER_TERMS: the page does not mention the author's employer;
- PROVIDER_TERMS: the page never names a provider (the standing rule), including the large cable companies.

A hit stops the build, naming each term and its context. tests/test_page_guard.py checks that each term is caught and
that ordinary words are not.
"""
import html as htmllib
import re

GUARDED = {"analysis/when-the-network-goes-dark/index.html",  # the story (4.0.1: three pages and the share pages)
           "analysis/when-the-network-goes-dark/explore/index.html",
           "analysis/when-the-network-goes-dark/methods/index.html",
           *(f"analysis/when-the-network-goes-dark/finding-{n}/index.html" for n in range(1, 7))}

AI_TERMS = ["AI", "artificial intelligence", "assistant", "LLM", "language model", "Claude", "Anthropic", "ChatGPT"]
EMPLOYER_TERMS = ["employer", "cable operator", "works for"]
PROVIDER_TERMS = ["AT&T", "Verizon", "T-Mobile", "Sprint", "UScellular", "U.S. Cellular", "Uniti", "Southern Linc",
                  "Gulf Power", "Comcast", "Charter Communications", "Cox Communications", "Mediacom", "Altice"]
TERMS = [("AI", AI_TERMS), ("employer", EMPLOYER_TERMS), ("provider", PROVIDER_TERMS)]


def _pattern(term: str) -> re.Pattern:
    return re.compile(rf"(?<![\w&-]){re.escape(term)}(?![\w&-])", re.I)


def page_text(html: str) -> str:
    """What a reader can see or a crawler read: text and attribute values, with tags and external scripts removed."""
    html = re.sub(r"<script\b[^>]*\bsrc=[^>]*>\s*</script>", " ", html, flags=re.I)
    attrs = " ".join(m.group(2) for m in re.finditer(r'\b(alt|title|aria-label|content|value)="([^"]*)"', html))
    text = re.sub(r"<[^>]+>", " ", html)
    return htmllib.unescape(text + " " + attrs)


def hits(html: str) -> list:
    """(term, kind, context) for every forbidden term in the page."""
    text = page_text(html)
    out = []
    for kind, terms in TERMS:
        for t in terms:
            for m in _pattern(t).finditer(text):
                out.append((t, kind, text[max(0, m.start() - 40):m.end() + 40].replace("\n", " ").strip()))
    return out


def check(relpath: str, html: str) -> None:
    if relpath.replace("\\", "/") not in GUARDED:
        return
    found = hits(html)
    if found:
        lines = "\n".join(f"  [{k}] {t}: ...{c}..." for t, k, c in found[:20])
        raise SystemExit(f"page guard: {relpath} contains {len(found)} forbidden term(s):\n{lines}")
