#!/usr/bin/env python3
"""Run axe-core (WCAG 2.x A/AA rules) against the built site.

Serves dist/ locally, drives headless Chrome via Selenium, injects
tools/axe.min.js, and reports violations per page. Exit code 1 on any
violation. (Equivalent role to pa11y/axe-cli; used because this machine has
Python + Chrome but no Node.)
"""

import functools
import http.server
import json
import re
import sys
import threading
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

HERE = Path(__file__).parent
DIST = HERE.parent / "dist"
PORT = 8799


def sitemap_pages():
    """Every page in dist/sitemap.xml, as site-relative paths. Redirect stubs
    (/advisory/, /research/) are not in the sitemap, so they are not audited."""
    xml = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", xml)
    return [re.sub(r"^https?://[^/]+", "", u) or "/" for u in locs]


def tab_states(pages):
    """Each tabbed page once per tab (2026-11-28): page#tab-id, so every tab state is audited with its panel shown."""
    out = []
    for path in pages:
        f = DIST / path.strip("/") / "index.html" if path != "/" else DIST / "index.html"
        if not f.exists():
            continue
        page = f.read_text(encoding="utf-8")
        bar = re.search(r'<div class="tab-bar[^"]*" role="tablist".*?</div>', page, re.S)
        if bar:
            out += [f"{path}#{t}" for t in re.findall(r'aria-controls="([^"]+)"', bar.group(0))]
    return out


PAGES = sitemap_pages()
PAGES += tab_states(PAGES)


def serve():
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(DIST))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


GOOGLE_HOSTS = ["www.googletagmanager.com", "*.googletagmanager.com", "www.google-analytics.com",
                "*.google-analytics.com", "*.analytics.google.com", "www.google.com", "google.com"]


def main():
    axe_src = (HERE / "axe.min.js").read_text(encoding="utf-8")
    httpd = serve()

    opts = Options()
    opts.add_argument("--headless=new")
    # 4.0.1: run at any width (python tools/a11y_audit.py 390); the report pages are audited at 1440 and 390
    width = int(sys.argv[1]) if len(sys.argv) > 1 else 1280
    opts.add_argument(f"--window-size={width},900")
    # Second safeguard after the production-only tag: Google's analytics hosts never resolve in tests.
    opts.add_argument("--host-resolver-rules=" + ", ".join(f"MAP {h} 0.0.0.0" for h in GOOGLE_HOSTS))
    driver = webdriver.Chrome(options=opts)

    total = 0
    try:
        for path in PAGES:
            driver.get(f"http://127.0.0.1:{PORT}{path}")
            # M26 (2026-11-28): audit with every <details> open, so collapsed content is checked too
            driver.execute_script("document.querySelectorAll('details').forEach(function (d) { d.open = true; });")
            driver.execute_script(axe_src)
            result = driver.execute_async_script(
                "var done = arguments[arguments.length - 1];"
                "axe.run(document, {runOnly: {type: 'tag', values:"
                " ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa',"
                "  'best-practice']}})"
                ".then(function(r){ done(JSON.stringify("
                "  r.violations.map(function(v){ return {id: v.id,"
                "    impact: v.impact, help: v.help,"
                "    nodes: v.nodes.map(function(n){return n.target.join(' ');})"
                "  };}))); });"
            )
            violations = json.loads(result)
            if violations:
                total += len(violations)
                print(f"\n{path} — {len(violations)} violation(s):")
                for v in violations:
                    print(f"  [{v['impact']}] {v['id']}: {v['help']}")
                    for n in v["nodes"][:5]:
                        print(f"      {n}")
            else:
                print(f"{path} — clean")
    finally:
        driver.quit()
        httpd.shutdown()

    print(f"\n{'FAIL' if total else 'PASS'}: {total} violation(s) across "
          f"{len(PAGES)} pages at {width} px (axe-core, WCAG 2.0/2.1/2.2 A+AA + best-practice).")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
