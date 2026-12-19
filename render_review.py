"""Render an offline, self-contained HTML review of two public replay outputs."""
import argparse
import html
import json
import math
from pathlib import Path
from sensitivity import score_pair

CONVERSION = 0.028316846592
GAUGES = {"03036500": "Allegheny · Kittanning", "03290500": "Kentucky · Lockport"}
ISSUES = {"September": (9, (2, 9, 16, 23)), "December": (12, (2, 3, 4, 5, 6))}


def load_panel(path, season):
    month, days = ISSUES[season]
    data = json.loads(path.read_text())
    if set(data["sites"]) != set(GAUGES):
        raise ValueError(f"{season}: unexpected station roster")
    expected = [f"2025-{month:02d}-{day:02d}T00:00:00+00:00" for day in days]
    for gauge, station in data["sites"].items():
        if [r["issue"] for r in station["rows"]] != expected:
            raise ValueError(f"{season} {gauge}: full fixed issue panel required")
        for row in station["rows"]:
            members = row["members"]
            y = row["observed_ft3s"] * CONVERSION
            if len(members) != 6 or not all(math.isfinite(v) and v >= 0 for v in
                    [*members, y, row["crps"], row["persistence_abs_error"]]):
                raise ValueError("Invalid physical values or ensemble size")
            empirical, _ = score_pair(members, y)
            persistence = abs(row["persistence_ft3s"] * CONVERSION - y)
            if not (math.isclose(empirical,row["crps"],abs_tol=1e-10) and
                    math.isclose(persistence,row["persistence_abs_error"],abs_tol=1e-10)):
                raise ValueError("Inconsistent replay scores")
            if row["covered"] != (min(members) <= y <= max(members)):
                raise ValueError("Inconsistent ensemble coverage")
    return data["sites"]


def charts(rows):
    # Fixed zero and separate data-derived upper scales, with units in title.
    peak = max(v for r in rows for v in (r["crps"], r["persistence_abs_error"]))
    low = min(min(r["members"] + [r["observed_ft3s"] * CONVERSION]) for r in rows)
    high = max(max(r["members"] + [r["observed_ft3s"] * CONVERSION]) for r in rows)
    ys = lambda v: 150 - 107 * v / max(peak, 1e-8)
    yr = lambda v: 150 - 107 * (v - low) / max(high - low, 1e-8)
    parts = ['<svg viewBox="0 0 720 180" role="img" aria-label="Errors and observed discharge by issue">',
        '<title>Per-issue paired errors and verifying discharge relative to member range</title>',
        '<text x="105" y="20">Forecast errors (m³/s; zero baseline)</text>',
        '<text x="420" y="20">Discharge (m³/s; panel min to max)</text>',
        '<path d="M72 42V150H337 M405 42V150H690" fill="none" stroke="#64748b"/>',
        f'<text x="64" y="48" text-anchor="end">{peak:.1f}</text>',
        '<text x="64" y="152" text-anchor="end">0</text>',
        f'<text x="397" y="48" text-anchor="end">{high:.1f}</text>',
        f'<text x="397" y="152" text-anchor="end">{low:.1f}</text>']
    for i, r in enumerate(rows):
        x, z = 100 + 50 * i, 434 + 50 * i
        for j, (key, color) in enumerate((("crps", "#075985"), ("persistence_abs_error", "#b45309"))):
            y = ys(r[key])
            parts.append(f'<rect x="{x+j*12}" y="{y:.2f}" width="11" height="{150-y:.2f}" fill="{color}"/>')
        top, bottom = sorted(yr(v) for v in (min(r["members"]), max(r["members"])))
        obs = yr(r["observed_ft3s"] * CONVERSION)
        parts.append(f'<path d="M{z} {top:.2f}V{bottom:.2f} M{z-6} {top:.2f}h12 M{z-6} {bottom:.2f}h12" stroke="#075985" stroke-width="2"/>')
        parts.append(f'<circle cx="{z}" cy="{obs:.2f}" r="4" fill="#a21caf"/>')
        day = html.escape(r["issue"][8:10])
        parts.append(f'<text x="{x+7}" y="169" text-anchor="middle">{day}</text><text x="{z}" y="169" text-anchor="middle">{day}</text>')
    return "".join(parts) + "</svg>"


def table(rows):
    head = "<tr><th>Issue day</th><th>NWM CRPS</th><th>Persistence error</th><th>Six-member range</th><th>Observed</th></tr>"
    body = "".join(f'<tr><td>{html.escape(r["issue"][8:10])}</td><td>{r["crps"]:.2f}</td>'
        f'<td>{r["persistence_abs_error"]:.2f}</td><td>{min(r["members"]):.2f}–{max(r["members"]):.2f}</td>'
        f'<td>{r["observed_ft3s"]*CONVERSION:.2f}</td></tr>' for r in rows)
    return f"<details><summary>Exact values rounded to 2 decimals (m³/s)</summary><table>{head}{body}</table></details>"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--september", type=Path, required=True)
    p.add_argument("--december", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    panels = {name: load_panel(path, name) for name, path in
              (("September", a.september), ("December", a.december))}
    rows = [r for panel in panels.values() for s in panel.values() for r in s["rows"]]
    covered = sum(r["covered"] for r in rows)
    sections = "".join(f'<section><h2>{season} · {GAUGES[gauge]}</h2>{charts(records["rows"])}{table(records["rows"])}</section>'
        for season, panel in panels.items() for gauge, records in panel.items())
    a.output.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Upper Ohio forecast review</title>
<style>body{{margin:2rem auto;padding:0 1rem;max-width:58rem;color:#14243a;background:#fff;font:1rem system-ui}}
section{{margin:1.25rem 0;padding:1rem;border:1px solid #cbd5e1;border-radius:.5rem}}svg{{width:100%;height:auto}}
svg text{{font:13px system-ui;fill:#14243a}}th,td{{padding:.25rem .5rem;text-align:right}}summary{{cursor:pointer}}</style>
<h1>Upper Ohio forecast review</h1><p>At +24 h, <strong>{covered}/{len(rows)}</strong> exact verifying observations
fell within the six-member range. This is a descriptive count for these gauge–issue pairs, not a calibration
estimate. The two gauges share issue dates; the pilot is not a representative flood-event sample.
Neither the forecast nor this review is a warning product.</p>
<p><strong>Blue:</strong> NWM CRPS or member range. <strong>Ochre:</strong> absolute persistence error
(point-mass CRPS using the −6 h observation). <strong>Magenta:</strong> verifying discharge.
Axes adapt separately for each station–period panel; read the units and ranges before comparing.</p>
{sections}</html>""", encoding="utf-8")


if __name__ == "__main__":
    main()
