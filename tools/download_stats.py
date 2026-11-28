import base64
import csv
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

REPO = os.environ.get("GITHUB_REPOSITORY", "eggplanta/downloadity")
FONT_FILE = Path(__file__).parent / "fonts" / "PatrickHand-subset.woff2"
W, H = 820, 520
LEFT, RIGHT, TOP, BOTTOM = 96, 40, 108, 72
STICKER = ("#1f2328", "#000000")
THEMES = {
    "light": {"ink": "#1f2328", "muted": "#59636e", "card": "#ffffff", "line": "#2da44e"},
    "dark": {"ink": "#ffffff", "muted": "#9198a1", "card": "#0d1117", "line": "#3fb950"},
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
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000, 50000):
        if top / step <= 6:
            return step
    return 10 ** len(str(top))


def short(n):
    return f"{n / 1000:g}K" if n >= 1000 else str(n)


def date_ticks(start, end):
    days = (end - start).days
    if days > 75:
        ticks, d = [], dt.date(start.year, start.month, 1)
        while d <= end:
            if d > start:
                ticks.append((d, str(d.year) if d.month == 1 else d.strftime("%B")))
            d = dt.date(d.year + d.month // 12, d.month % 12 + 1, 1)
        stride = max(1, -(-len(ticks) // 8))
        return [t for t in ticks if (t[0].month - 1) % stride == 0]
    gap = max(1, round(days / 6))
    return [(start + dt.timedelta(days=i), (start + dt.timedelta(days=i)).strftime("%b %-d"))
            for i in range(0, days + 1, gap)]


def sketch(x1, y1, x2, y2, rng, wobble=1.2):
    mx, my = (x1 + x2) / 2 + rng.uniform(-wobble, wobble), (y1 + y2) / 2 + rng.uniform(-wobble, wobble)
    return (f"M{x1 + rng.uniform(-1, 1):.1f},{y1 + rng.uniform(-1, 1):.1f} "
            f"Q{mx:.1f},{my:.1f} {x2 + rng.uniform(-1, 1):.1f},{y2 + rng.uniform(-1, 1):.1f}")


def sticker(x, y, size):
    fill, edge = STICKER
    s = size / 24
    arrow = "M10 3h4v8h3.5L12 16.5 6.5 11H10z"
    tray = "M4 15h3v3h10v-3h3v6H4z"
    return (f'<g transform="translate({x},{y}) rotate(-10) scale({s:.3f}) translate(-12,-12)" filter="url(#shadow)">'
            f'<g stroke="#ffffff" stroke-width="5" stroke-linejoin="round" fill="#ffffff">'
            f'<path d="{arrow}"/><path d="{tray}"/></g>'
            f'<g fill="{fill}" stroke="{edge}" stroke-width="0.6" stroke-linejoin="round">'
            f'<path d="{arrow}"/><path d="{tray}"/></g></g>')


def render(points, theme, font):
    c = THEMES[theme]
    rng = random.Random(7)
    start, end = points[0][0], max(points[-1][0], points[0][0] + dt.timedelta(days=1))
    total = points[-1][1]
    step = nice_step(max(total, 1))
    y_max = step * max(1, -(-total // step))
    plot_w, plot_h = W - LEFT - RIGHT, H - TOP - BOTTOM
    x0, y0 = LEFT, TOP + plot_h

    def x(d):
        return LEFT + (d - start).days / (end - start).days * plot_w

    def y(n):
        return TOP + plot_h - n / y_max * plot_h * 0.94

    ink = c["ink"]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="Hand, \'Comic Sans MS\', cursive">',
        "<defs>",
        f'<style>@font-face{{font-family:Hand;src:url(data:font/woff2;base64,{font}) format("woff2")}}</style>',
        '<filter id="rough" filterUnits="userSpaceOnUse" x="0" y="0" width="100%" height="100%">'
        '<feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="4"/>'
        '<feDisplacementMap in="SourceGraphic" scale="3.5" xChannelSelector="R" yChannelSelector="G"/></filter>',
        '<filter id="shadow" x="-50%" y="-50%" width="200%" height="200%">'
        '<feDropShadow dx="0" dy="0.6" stdDeviation="0.7" flood-color="#000" flood-opacity="0.35"/></filter>',
        "</defs>",
    ]

    # Title
    out.append(sticker(W / 2 - 84, 34, 38))
    out.append(f'<text x="{W / 2 + 18}" y="46" font-size="28" text-anchor="middle" fill="{ink}">App Downloads</text>')
    out.append(f'<text x="{W / 2}" y="72" font-size="16" text-anchor="middle" fill="{c["muted"]}">'
               f'How many times the app was downloaded from GitHub Releases</text>')

    # Axes and ticks
    g = [f'<g filter="url(#rough)" stroke="{ink}" stroke-linecap="round" fill="none">']
    g.append(f'<path d="{sketch(x0, TOP - 10, x0, y0, rng)}" stroke-width="3"/>')
    g.append(f'<path d="{sketch(x0, y0, W - RIGHT, y0, rng)}" stroke-width="3"/>')
    ticks_y = list(range(step, y_max + 1, step))
    for n in ticks_y:
        g.append(f'<path d="{sketch(x0 - rng.uniform(3, 6), y(n), x0 + rng.uniform(1, 4), y(n), rng, 0.5)}" stroke-width="2"/>')
    ticks_x = date_ticks(start, end)
    for d, _ in ticks_x:
        g.append(f'<path d="{sketch(x(d), y0 - rng.uniform(1, 4), x(d), y0 + rng.uniform(3, 6), rng, 0.5)}" stroke-width="2"/>')
    g.append("</g>")
    out += g

    for n in ticks_y:
        out.append(f'<text x="{x0 - 12}" y="{y(n) + 6:.1f}" font-size="17" text-anchor="end" fill="{ink}">{short(n)}</text>')
    for i, (d, label) in enumerate(ticks_x):
        anchor = "start" if i == 0 and x(d) - x0 < 30 else "middle"
        out.append(f'<text x="{x(d):.1f}" y="{y0 + 26}" font-size="17" text-anchor="{anchor}" fill="{ink}">{label}</text>')
    out.append(f'<text x="{(x0 + W - RIGHT) / 2}" y="{H - 16}" font-size="19" text-anchor="middle" fill="{ink}">Date</text>')
    out.append(f'<text transform="translate(32,{(TOP + y0) / 2}) rotate(-90)" font-size="19" text-anchor="middle" '
               f'fill="{ink}">APK downloads</text>')

    # Line
    coords = " ".join(f"{x(d):.1f},{y(n):.1f}" for d, n in points)
    out.append(f'<polyline filter="url(#rough)" points="{coords}" fill="none" stroke="{c["line"]}" stroke-width="3.5" '
               f'stroke-linejoin="round" stroke-linecap="round"/>')
    lx, ly = x(points[-1][0]), y(total)
    out.append(f'<text x="{lx - 8:.1f}" y="{ly - 12:.1f}" font-size="20" text-anchor="end" fill="{c["line"]}">{total:,}</text>')

    # Legend
    label = "downloadity app"
    lw = 46 + len(label) * 7
    lx0, ly0 = x0 + 18, TOP + 4
    out.append(f'<rect x="{lx0}" y="{ly0}" width="{lw:.0f}" height="34" rx="6" fill="{c["card"]}" stroke="{ink}" '
               f'stroke-width="2.5" filter="url(#rough)"/>')
    out.append(f'<rect x="{lx0 + 12}" y="{ly0 + 12}" width="11" height="11" rx="2" fill="{c["line"]}"/>')
    out.append(f'<text x="{lx0 + 32}" y="{ly0 + 23}" font-size="17" fill="{ink}">{label}</text>')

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
    font = base64.b64encode(FONT_FILE.read_bytes()).decode()
    for theme in THEMES:
        (out_dir / f"downloads-{theme}.svg").write_text(render(points, theme, font))
    print(f"{total} downloads")


if __name__ == "__main__":
    main()
