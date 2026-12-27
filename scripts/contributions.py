"""Draw assets/contributions.svg from the public GitHub contribution calendar.

Any fetch or parse problem raises before the file is written, so the last good card stays.
"""
import datetime as dt
import pathlib
import re
import sys
import urllib.request

USER = "KaiserFahim"
OUT = pathlib.Path(__file__).parent.parent / "assets" / "contributions.svg"
COLORS = ["#0f1b2a", "#0b4a6f", "#0e7fb8", "#2eb8ff", "#a5f3fc"]


def fetch():
    # shortcut: reads GitHub's public calendar HTML, switch to the GraphQL API if the markup changes
    req = urllib.request.Request(
        f"https://github.com/users/{USER}/contributions", headers={"User-Agent": "profile-card"}
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read().decode()


def parse(page):
    """Return GitHub's yearly total and [(date, level, count)] in date order."""
    # GitHub's headline total can exceed the sum of the visible days, so show the number visitors see
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    counts = {
        m[1]: int(m[2].replace(",", "")) if m[2] != "No" else 0
        for m in re.finditer(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contribution', page)
    }
    days = []
    for tag in re.findall(r"<td[^>]*\bdata-date=[^>]*>", page):
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        days.append((dt.date.fromisoformat(attr["data-date"]), int(attr["data-level"]), counts[attr["id"]]))
    days.sort()
    if not total or not 360 <= len(days) <= 372:
        raise ValueError(f"unexpected calendar page: total {total}, {len(days)} days")
    return total[1], days


def longest_streak(counts):
    best = run = 0
    for n in counts:
        run = run + 1 if n else 0
        best = max(best, run)
    return best


def render(total, days):
    counts = [n for _, _, n in days]
    top_day, _, top = max(days, key=lambda d: d[2])
    stats = [
        (total, "contributions in the last year"),
        (str(sum(n > 0 for n in counts)), "active days"),
        (f"{longest_streak(counts)} days", "longest streak"),
        (str(top), f"best day, {top_day:%b} {top_day.day}"),
    ]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 400" role="img" aria-labelledby="t">',
        f'<title id="t">{"; ".join(f"{v} {k}" for v, k in stats)}</title>',
        "<style>text{font-family:'Space Grotesk','Segoe UI',system-ui,-apple-system,Helvetica,Arial,sans-serif;fill:#b6c2d1;font-size:19px}"
        ".v{font-size:48px;font-weight:700;fill:#f1f4f8}</style>",
        '<rect width="1200" height="400" rx="28" fill="#01040b"/>',
    ]
    for i, (value, label) in enumerate(stats):
        x = 48 + i * 290
        out.append(f'<text class="v" x="{x}" y="82">{value}</text><text x="{x}" y="114">{label}</text>')

    # GitHub weeks start on Sunday
    first = days[0][0]
    offset = (first.weekday() + 1) % 7
    last_label = -9
    for i, (day, level, _) in enumerate(days):
        col, row = divmod(i + offset, 7)
        x, y = 48 + col * 20.8, 184 + row * 21
        if day.day <= 7 and row == 0 and col - last_label > 2:
            out.append(f'<text x="{x:.1f}" y="170">{day:%b}</text>')
            last_label = col
        out.append(f'<rect x="{x:.1f}" y="{y}" width="17" height="17" rx="4" fill="{COLORS[level]}"/>')

    out.append('<text x="48" y="368">Updated daily</text><text x="978" y="368" text-anchor="end">Less</text>')
    out += [f'<rect x="{990 + i * 21}" y="353" width="17" height="17" rx="4" fill="{c}"/>' for i, c in enumerate(COLORS)]
    out.append('<text x="1102" y="368">More</text></svg>')
    return "\n".join(out)


def check():
    assert longest_streak([0, 1, 2, 0, 1]) == 2
    assert longest_streak([]) == 0
    cell = '<td data-date="{0}" id="c{1}" data-level="1"></td><tool-tip for="c{1}">{2} contributions on x.</tool-tip>'
    start = dt.date(2026, 1, 1)
    page = "1,234 contributions\n in the last year" + "".join(cell.format(start + dt.timedelta(i), i, "1,234" if i == 1 else "No") for i in range(365))
    total, days = parse(page)
    assert total == "1,234" and [n for _, _, n in days][:3] == [0, 1234, 0]
    try:
        parse("<html>changed</html>")
    except ValueError:
        pass
    else:
        raise AssertionError("an empty page must be rejected")


if __name__ == "__main__":
    check()
    if "--check" not in sys.argv:
        OUT.write_text(render(*parse(fetch())), encoding="utf-8")
