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


def ui(out):
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 1440, "height": 900})
        page.goto("http://localhost:3000/d/task-api/task-api-overview?orgId=1&from=now-10m&to=now")
        page.wait_for_timeout(10000)
        page.screenshot(path=out / "grafana-dashboard.png")

        page.goto("http://localhost:9090/graph?g0.expr=sum%20by%20(endpoint%2C%20status)"
                  "%20(rate(http_requests_total%5B1m%5D))&g0.tab=0&g0.range_input=10m")
        page.wait_for_timeout(5000)
        page.screenshot(path=out / "prometheus-metrics.png")

        page.goto("http://localhost:16686/search?service=task-api&limit=20&lookback=1h")
        page.wait_for_timeout(6000)
        page.screenshot(path=out / "jaeger-traces.png")
        link = page.locator("a[href*='/trace/']").first
        if link.count():
            link.click()
            page.wait_for_timeout(5000)
            page.screenshot(path=out / "jaeger-trace-detail.png")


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
