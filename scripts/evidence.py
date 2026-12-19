"""Capture project evidence as PNG screenshots (used by the CI 'evidence' jobs).

  python scripts/evidence.py ui  <out_dir>          -> Grafana, Jaeger, Prometheus screenshots
  python scripts/evidence.py render <dir>            -> every .txt / .html in <dir> rendered to .png
"""
import html
import pathlib
import sys

from playwright.sync_api import sync_playwright

TERMINAL = """<html><body style="margin:0;background:#0d1117">
<div style="font:600 15px system-ui;color:#c9d1d9;background:#161b22;padding:10px 16px;
border-bottom:1px solid #30363d">$ {title}</div>
<pre style="margin:0;padding:16px;color:#c9d1d9;font:13px/1.45 'DejaVu Sans Mono',monospace;
white-space:pre-wrap;word-break:break-word">{body}</pre></body></html>"""


PAGES = [
    ("prometheus-metrics", "http://localhost:9090/graph?g0.expr=sum%20by%20(endpoint%2C%20status)"
     "%20(rate(http_requests_total%5B1m%5D))&g0.tab=0&g0.range_input=10m", 5000),
    ("jaeger-traces", "http://localhost:16686/search?service=task-api&operation=POST%20%2Ftasks"
     "&limit=20&lookback=1h", 6000),
]
GRAFANA = "http://localhost:3000/d/task-api/task-api-overview?orgId=1&from=now-10m&to=now"
JAEGER_API = "http://localhost:16686/api/traces?service=task-api&operation=POST%20%2Ftasks&limit=1&lookback=1h"


def grafana(page, out):
    for attempt in range(4):  # Grafana can need a while on first boot
        try:
            # not "networkidle": Grafana Live keeps a connection open, so the page never goes idle
            page.goto(GRAFANA, wait_until="load", timeout=60000)
            page.get_by_text("Requests per second").first.wait_for(timeout=45000)
            page.wait_for_timeout(8000)  # let the panels draw their data
            page.screenshot(path=out / "grafana-dashboard.png")
            print("captured grafana-dashboard")
            return
        except Exception as err:
            print("grafana not ready, retrying", attempt, err)
            page.screenshot(path=out / "grafana-debug.png")
            page.wait_for_timeout(10000)


def jaeger_detail(page, out):
    trace_id = page.request.get(JAEGER_API).json()["data"][0]["traceID"]
    page.goto(f"http://localhost:16686/trace/{trace_id}", wait_until="load")
    page.wait_for_timeout(4000)
    page.screenshot(path=out / "jaeger-trace-detail.png")
    print("captured jaeger-trace-detail", trace_id)


def ui(out):
    out.mkdir(parents=True, exist_ok=True)
    console = []
    with sync_playwright() as p:
        try:  # full Google Chrome (preinstalled on GitHub runners) runs Grafana's frontend reliably
            browser = p.chromium.launch(channel="chrome")
        except Exception:
            browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: console.append(f"console.{m.type}: {m.text}"))
        page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: console.append(f"requestfailed: {r.url} {r.failure}"))
        for name, url, wait in PAGES:
            try:
                page.goto(url, timeout=60000)
                page.wait_for_timeout(wait)
                page.screenshot(path=out / f"{name}.png")
                print("captured", name)
            except Exception as err:  # keep going: one slow page must not lose the others
                print("failed", name, err)
        for step in (grafana, jaeger_detail):
            try:
                step(page, out)
            except Exception as err:
                print("failed", step.__name__, err)
    (out / "browser-console.log").write_text("\n".join(console[-200:]) + "\n")


def render(folder):
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 1280, "height": 720})
        for f in sorted(folder.rglob("*")):
            if f.suffix == ".txt":
                text = f.read_text(errors="replace")[-12000:]
                page.set_content(TERMINAL.format(title=html.escape(f.stem), body=html.escape(text)))
            elif f.suffix == ".html":
                page.goto(f.resolve().as_uri())
            else:
                continue
            page.wait_for_timeout(500)
            page.screenshot(path=f.with_suffix(".png"), full_page=True)
            print("rendered", f.with_suffix(".png"))


if __name__ == "__main__":
    mode, target = sys.argv[1], pathlib.Path(sys.argv[2])
    ui(target) if mode == "ui" else render(target)
