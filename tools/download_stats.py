import csv
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

REPO = os.environ.get("GITHUB_REPOSITORY", "eggplanta/downloadity")
W, H = 800, 420
LEFT, RIGHT, TOP, BOTTOM = 64, 32, 72, 48
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
THEMES = {
    "light": {"text": "#1f2328", "muted": "#59636e", "grid": "#d1d9e0", "line": "#1a7f37"},
    "dark": {"text": "#f0f6fc", "muted": "#9198a1", "grid": "#3d444d", "line": "#3fb950"},
}


def fetch_releases():
    releases, page = [], 1
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "download-stats"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    while True:
        url = f"https://api.github.com/repos/{REPO}/releases?per_page=100&page={page}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as resp:
            batch = json.load(resp)
        releases += [r for r in batch if not r["draft"]]
        if len(batch) < 100:
            return releases
        page += 1


def update_history(path, total):
    history = {}
    if path.exists():
        with path.open() as f:
            history = {row["date"]: int(row["downloads"]) for row in csv.DictReader(f)}
    history[dt.date.today().isoformat()] = total
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "downloads"])
        writer.writerows(sorted(history.items()))
    return {dt.date.fromisoformat(d): n for d, n in history.items()}


def nice_step(top):
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000):
        if top / step <= 5:
            return step
    return 10 ** len(str(top))


def render(points, theme):
    c = THEMES[theme]
    start, end = points[0][0], max(points[-1][0], points[0][0] + dt.timedelta(days=1))
    total = points[-1][1]
    step = nice_step(max(total, 1))
    y_max = step * max(1, -(-total // step))
    plot_w, plot_h = W - LEFT - RIGHT, H - TOP - BOTTOM

    def x(d):
        return LEFT + (d - start).days / (end - start).days * plot_w

    def y(n):
        return TOP + plot_h - n / y_max * plot_h

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="{FONT}">',
        f'<text x="{LEFT}" y="32" font-size="20" font-weight="600" fill="{c["text"]}">Download History</text>',
        f'<text x="{LEFT}" y="54" font-size="13" fill="{c["muted"]}">Total downloads across all releases</text>',
        f'<text x="{W - RIGHT}" y="40" font-size="28" font-weight="700" text-anchor="end" '
        f'fill="{c["line"]}">{total:,}</text>',
    ]

    # Y axis grid
    for n in range(0, y_max + 1, step):
        out.append(f'<line x1="{LEFT}" x2="{W - RIGHT}" y1="{y(n):.1f}" y2="{y(n):.1f}" '
                   f'stroke="{c["grid"]}" stroke-width="1"/>')
        out.append(f'<text x="{LEFT - 10}" y="{y(n) + 4:.1f}" font-size="12" text-anchor="end" '
                   f'fill="{c["muted"]}">{n:,}</text>')

    # X axis labels
    days = (end - start).days
    gap = max(1, round(days / 6))
    for i in range(0, days + 1, gap):
        d = start + dt.timedelta(days=i)
        anchor = "start" if i == 0 else "middle"
        out.append(f'<text x="{x(d):.1f}" y="{H - BOTTOM + 22}" font-size="12" text-anchor="{anchor}" '
                   f'fill="{c["muted"]}">{d.strftime("%b %-d, %Y" if i == 0 else "%b %-d")}</text>')

    # Line and area
    coords = " ".join(f"{x(d):.1f},{y(n):.1f}" for d, n in points)
    base = y(0)
    out.append(f'<polygon points="{x(points[0][0]):.1f},{base:.1f} {coords} {x(points[-1][0]):.1f},{base:.1f}" '
               f'fill="{c["line"]}" fill-opacity="0.12"/>')
    out.append(f'<polyline points="{coords}" fill="none" stroke="{c["line"]}" stroke-width="2.5" '
               f'stroke-linejoin="round" stroke-linecap="round"/>')
    last_x, last_y = x(points[-1][0]), y(total)
    out.append(f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="4.5" fill="{c["line"]}"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out_dir.mkdir(parents=True, exist_ok=True)
    releases = fetch_releases()
    total = sum(a["download_count"] for r in releases for a in r["assets"])
    history = update_history(out_dir / "downloads.csv", total)
    first = min(dt.datetime.fromisoformat(r["published_at"]).date() for r in releases)
    points = sorted({first: 0, **history}.items())
    for theme in THEMES:
        (out_dir / f"downloads-{theme}.svg").write_text(render(points, theme))
    print(f"{total} downloads")


if __name__ == "__main__":
    main()
