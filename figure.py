"""Accessible SVG with counts, shared scale and direct labels. Standard library only."""
from html import escape

INK = "#142f44"
MUTED = "#455b6d"
TEAL = "#00746d"
LIGHT = "#dce5eb"


def plot(rows, cutoff):
    description = []
    for r in rows:
        lo = r["by_deadline"]
        hi = lo + r["uncertain_timing"]
        count = str(lo) if lo == hi else f"{lo} to {hi}"
        description.append(f'{r["first_year"]} to {r["last_year"]}: {count} of {r["n"]} by two years, '
                           f'{r["posted_snapshot"]} at the snapshot.')
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="650" viewBox="0 0 920 650" '
             'role="img" aria-labelledby="title desc">',
             '<title id="title">Availability of ALS trial results on ClinicalTrials.gov</title>',
             '<desc id="desc">' + escape(" ".join(description)) + '</desc>',
             '<rect width="920" height="650" fill="#fafbf9"/>',
             '<g font-family="Arial, Helvetica, sans-serif">']

    def text(x, y, s, size, color=INK, weight=400, extra=""):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                     f'font-weight="{weight}" {extra}>{escape(s)}</text>')

    def line(x1, y1, x2, y2, color=LIGHT, width=1):
        parts.append(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" stroke-width="{width}"/>')

    text(42, 45, "ALS   /   RESEARCH TRANSPARENCY", 15, TEAL, 700, 'letter-spacing="2"')
    text(42, 95, "When were trial results public?", 39, INK, 700)
    text(42, 129, "Share of completed studies with results on ClinicalTrials.gov, grouped by completion year.", 19)
    text(42, 182, "Completed", 16, MUTED, 700)
    x0 = 259
    ceiling = max(50, (int(max(r["pct_snapshot"] for r in rows)) // 10 + 1) * 10)
    scale = 440 / ceiling
    for i in range(0, ceiling + 1, ceiling // 5):
        x = x0 + i * scale
        text(x, 182, str(i) + "%", 16, MUTED, 400, 'text-anchor="middle"')
        line(x, 194, x, 503)
    for j, r in enumerate(rows):
        y = 228 + j * 107
        text(42, y + 7, f'{r["first_year"]} to {r["last_year"]}', 20, INK, 700)
        text(42, y + 33, f'{r["n"]} studies', 17, MUTED)
        n = r["n"]
        a = r["by_deadline"]
        b = a + r["uncertain_timing"]
        v = r["posted_snapshot"]
        span = lambda x, z: str(x) if x == z else f"{x} to {z}"
        left = span(round(100*a/n), round(100*b/n))
        count = span(a, b)
        for yy, val, color, label in [
            (y, a, TEAL, f"{left}%   ({count}/{n})"),
            (y + 33, v, INK, f"{100*v/n:.0f}%   ({v}/{n})")]:
            stop = x0 + 100 * val / n * scale
            line(x0, yy, stop, yy, color, 13)
            if yy == y and b > a:
                upper = x0 + 100 * b / n * scale
                line(stop, yy, upper, yy, "#73bcb2", 13)
                stop = upper
            text(stop + 12, yy + 6, label, 18, color, 700)
        text(244, y + 5, "By 2 years", 14, TEAL, 700, 'text-anchor="end"')
        text(244, y + 38, "Snapshot", 14, INK, 700, 'text-anchor="end"')
    line(42, 522, 878, 522)
    text(42, 550, "The two-year measure includes results posted by the second anniversary of study completion.", 16, MUTED)
    text(42, 573, "Older studies had longer to post by the snapshot. Ranges reflect uncertainty in the dates.", 16, MUTED)
    text(42, 596, f"Registry estimates supply {sum(r['estimated_post_dates'] for r in rows)} posting dates. Results published only in journals are outside this count.", 16, MUTED)
    text(42, 628, f"Source   ClinicalTrials.gov   /   Processed {cutoff.isoformat()}   /   Independent analysis", 15, INK, 700)
    return "\n".join(parts + ["</g>", "</svg>", ""])
