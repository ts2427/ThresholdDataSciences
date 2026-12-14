"""Browser checks of the three report pages (4.0.1 redesign): needs selenium and Chrome (local tooling, as
tools/a11y_audit.py; the test skips without them).

Every 4.0.0 anchor, with JavaScript on (it lands on the element, on whichever page it moved to) and off (the story page
shows the moved notice with a link to it); no horizontal scroll at 320 pixels; no sticky element covers the keyboard
focus; and every control is at least 24 by 24 pixels (WCAG 2.5.8; links inside running text are exempt).
"""
import functools
import http.server
import importlib.util
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

selenium = pytest.importorskip("selenium")
from selenium import webdriver  # noqa: E402
from selenium.webdriver.chrome.options import Options  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import report  # noqa: E402

BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py", "site.yaml", "templates", "static",
          "content", "demos/results/osha_audit.json"]
OLD_IDS = [ln.strip() for ln in (ROOT / "content" / "data" / "hurricane-anchors-4.0.0.txt").read_text(
    encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
PORT = 8803
HOSTS = ["www.googletagmanager.com", "*.googletagmanager.com", "www.google-analytics.com", "*.google-analytics.com"]


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    work = tmp_path_factory.mktemp("site")
    for name in NEEDED:
        src, dst = ROOT / name, work / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    subprocess.run([BUILD_PYTHON, "build.py"], cwd=work, check=True, capture_output=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(work / "dist"))
    handler.log_message = lambda *a: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{PORT}"
    httpd.shutdown()


def make_driver(js=True, width=1440):
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument(f"--window-size={width},900")
    opts.add_argument("--host-resolver-rules=" + ", ".join(f"MAP {h} 0.0.0.0" for h in HOSTS))
    if not js:
        opts.add_experimental_option("prefs", {"profile.managed_default_content_settings.javascript": 2})
    try:
        return webdriver.Chrome(options=opts)
    except Exception as e:  # no Chrome or driver here
        pytest.skip(f"Chrome not available: {e}")


@pytest.fixture(scope="module")
def js_on():
    d = make_driver(True)
    yield d
    d.quit()


@pytest.fixture(scope="module")
def js_off():
    d = make_driver(False)
    yield d
    d.quit()


def test_every_old_anchor_with_javascript(base, js_on):
    bad = []
    for oid in OLD_IDS:
        js_on.get("about:blank")
        js_on.get(f"{base}{report.PAGES['story']}#{oid}")
        ok = js_on.execute_script("""
            var id = decodeURIComponent(location.hash.slice(1));
            var el = id ? document.getElementById(id) : document.body;
            if (!el) return false;
            if (el.classList.contains('moved')) return false;   // still on a stub: the redirect did not happen
            return true;""")
        if not ok:
            bad.append((oid, js_on.current_url))
    assert bad == [], bad


def test_every_old_anchor_without_javascript(base, js_off):
    bad = []
    for oid in OLD_IDS:
        js_off.get("about:blank")
        js_off.get(f"{base}{report.PAGES['story']}#{oid}")
        ok = js_off.execute_script("""
            var el = document.getElementById(arguments[0]);
            if (!el) return 'missing';
            if (!el.classList.contains('moved')) return 'here';
            var a = el.querySelector('a');
            return getComputedStyle(el).display !== 'none' && a && a.getAttribute('href') ? 'notice' : 'hidden';
            """, oid)
        if ok not in ("here", "notice"):
            bad.append((oid, ok))
    assert bad == [], bad


@pytest.mark.parametrize("key", ["story", "explore", "methods"])
def test_no_horizontal_scroll_at_320(base, key):
    d = make_driver(True, 320)
    try:
        d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": 320, "height": 800, "deviceScaleFactor": 1,
                                                                   "mobile": True})
        d.get(f"{base}{report.PAGES[key]}")
        d.execute_script("document.querySelectorAll('details').forEach(function (x) { x.open = true; });")
        w = d.execute_script("return document.documentElement.scrollWidth")
        assert w <= 320, (key, w)
    finally:
        d.quit()


@pytest.mark.parametrize("key", ["story", "explore", "methods"])
def test_nothing_sticky_hides_focus(base, js_on, key):
    js_on.get(f"{base}{report.PAGES[key]}")
    covered = js_on.execute_script("""
        var sticky = Array.prototype.filter.call(document.querySelectorAll('body *'), function (e) {
          var p = getComputedStyle(e).position; return p === 'sticky' || p === 'fixed'; });
        var els = document.querySelectorAll('a[href], button:not([hidden]), input, select, summary, [tabindex="0"]');
        var bad = [];
        for (var i = 0; i < els.length; i++) {
          var el = els[i]; if (!el.offsetParent) continue;
          el.focus(); var r = el.getBoundingClientRect();
          sticky.forEach(function (s) {
            if (s.contains(el)) return;
            var q = s.getBoundingClientRect();
            if (r.left < q.right && r.right > q.left && r.top < q.bottom && r.bottom > q.top) bad.push(el.outerHTML.slice(0, 80));
          });
        }
        return bad;""")
    assert covered == [], covered[:5]


@pytest.mark.parametrize("key", ["story", "explore", "methods"])
def test_targets_are_at_least_24_px(base, js_on, key):
    js_on.get(f"{base}{report.PAGES[key]}")
    small = js_on.execute_script("""
        var sel = 'button:not([hidden]), input, select, summary, .report-nav a, .report-links a, .copy-link, '
                + '.tile-def, .methods-toc a, .asks-list a, .details-link a';
        var out = [];
        document.querySelectorAll(sel).forEach(function (el) {
          if (!el.offsetParent) return;
          var r = el.getBoundingClientRect();
          if (r.width < 24 || r.height < 24) out.push([el.outerHTML.slice(0, 70), Math.round(r.width), Math.round(r.height)]);
        });
        return out;""")
    assert small == [], small[:8]


@pytest.mark.parametrize("width", [320, 390, 600])
def test_report_nav_stays_on_one_row(base, width):
    """4.0.1 review (Tim): at 600 px and below the three links stay on one row (the nav may scroll, the page may not),
    and each stays at least 24 px."""
    d = make_driver(True, width)
    try:
        d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": width, "height": 800, "deviceScaleFactor": 1,
                                                                   "mobile": True})
        d.get(f"{base}{report.PAGES['story']}")
        tops, sizes = d.execute_script("""
            var a = document.querySelectorAll('.report-nav a');
            return [Array.prototype.map.call(a, function (e) { return Math.round(e.getBoundingClientRect().top); }),
                    Array.prototype.map.call(a, function (e) { var r = e.getBoundingClientRect();
                      return [r.width, r.height]; })];""")
        assert len(set(tops)) == 1, (width, tops)
        assert all(w >= 24 and h >= 24 for w, h in sizes), sizes
        assert d.execute_script("return document.documentElement.scrollWidth") <= width
    finally:
        d.quit()
