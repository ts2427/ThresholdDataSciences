#!/usr/bin/env python3
"""Screenshots of the "When the Network Goes Dark" report pages (4.0.1 redesign review), from the built dist/.

  python tools/report_screens.py <output folder>

Serves dist/ locally and drives headless Chrome (as tools/a11y_audit.py does). Writes full-page shots of the three
pages at 1440 and 390 pixels, the story page's first screen at both widths, one finding card, Methods with every
section open, Explore with JavaScript off, and copies one share image. Local tooling only (selenium).
"""
import base64
import functools
import http.server
import shutil
import sys
import threading
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

HERE = Path(__file__).parent
DIST = HERE.parent / "dist"
PORT = 8801
BASE = "/analysis/when-the-network-goes-dark/"
PAGES = {"story": BASE, "explore": f"{BASE}explore/", "methods": f"{BASE}methods/"}
GOOGLE_HOSTS = ["www.googletagmanager.com", "*.googletagmanager.com", "www.google-analytics.com",
                "*.google-analytics.com", "*.analytics.google.com", "www.google.com", "google.com"]


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DIST))
    handler.log_message = lambda *a: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def driver(js=True):
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--hide-scrollbars")
    opts.add_argument("--host-resolver-rules=" + ", ".join(f"MAP {h} 0.0.0.0" for h in GOOGLE_HOSTS))
    if not js:
        opts.add_experimental_option("prefs", {"profile.managed_default_content_settings.javascript": 2})
    return webdriver.Chrome(options=opts)


def shot(d, path: Path, full=True, clip=None):
    params = {"format": "png", "captureBeyondViewport": full}
    if full:
        w = d.execute_script("return document.documentElement.scrollWidth")
        h = d.execute_script("return document.documentElement.scrollHeight")
        params["clip"] = {"x": 0, "y": 0, "width": w, "height": h, "scale": 1}
    if clip:
        params["clip"] = clip
        params["captureBeyondViewport"] = True
    data = d.execute_cdp_cmd("Page.captureScreenshot", params)["data"]
    path.write_bytes(base64.b64decode(data))
    print("wrote", path.name)


def set_width(d, width, height=900):
    d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                      {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": width < 600})


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    httpd = serve()
    d = driver()
    try:
        for width in (1440, 390):
            set_width(d, width)
            for key, url in PAGES.items():
                d.get(f"http://127.0.0.1:{PORT}{url}")
                d.execute_script("return document.fonts.ready")
                shot(d, out / f"{key}_{width}_full.png")
            d.get(f"http://127.0.0.1:{PORT}{PAGES['story']}")
            shot(d, out / f"story_{width}_first_screen.png", full=False)
        set_width(d, 1440)
        d.get(f"http://127.0.0.1:{PORT}{PAGES['story']}")
        card = d.find_element(By.ID, "finding-2")
        r = d.execute_script("var b = arguments[0].getBoundingClientRect();"
                             "return {x: b.left + scrollX, y: b.top + scrollY, w: b.width, h: b.height};", card)
        shot(d, out / "finding_2_card.png", full=False,
             clip={"x": r["x"] - 16, "y": r["y"] - 16, "width": r["w"] + 32, "height": r["h"] + 32, "scale": 1})
        d.get(f"http://127.0.0.1:{PORT}{PAGES['methods']}")
        d.execute_script("document.querySelectorAll('details').forEach(function (x) { x.open = true; });")
        shot(d, out / "methods_1440_all_expanded.png")
    finally:
        d.quit()
    nojs = driver(js=False)
    try:
        set_width(nojs, 1440)
        nojs.get(f"http://127.0.0.1:{PORT}{PAGES['explore']}")
        shot(nojs, out / "explore_1440_no_js.png")
    finally:
        nojs.quit()
        httpd.shutdown()
    share = DIST / "static" / "img" / "og" / "when-the-network-goes-dark-finding-1.png"
    if share.exists():
        shutil.copy(share, out / "share_finding_1.png")
        print("wrote share_finding_1.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
