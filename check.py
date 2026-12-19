"""Verify a local replay against the published summary and regenerate the comparison."""
import hashlib
import csv
import json
import math
import sys
from pathlib import Path
from html import escape

ROOT = Path(__file__).resolve().parent
TABLE = ROOT / "summary.csv"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def extract(path):
    data = json.loads(path.read_text())
    rows = []
    for month, count in [('september', 8), ('december', 10)]:
        a = data[month]['pooled_descriptive_only']
        require(a['cases'] == count and a['coverage_count'] == 0, 'Check coverage and cases')
        lo, hi = a['fair_delta_range_after_single_issue_deletion']
        require(lo < 0 and (hi > 0) == (month == 'september'), 'Issue sensitivity changed')
        for method, label in [('mean_empirical_crps','ensemble'), ('mean_persistence_error','persistence')]:
            rows.append((month.title()+' '+label, a[method]))
    return rows


MEASURE = 'Upper Ohio | Mean continuous ranked probability score (m³/s), lower is better'


def render(rows):
    height = len(rows)*41 + 82
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 {height}" width="860" height="{height}" role="img">',
           f'<title>{escape(MEASURE)}</title>',
           '<rect width="100%" height="100%" rx="10" fill="#f2f7fa"/>',
           '<g font-family="Arial, sans-serif" fill="#10304b" font-size="16">',
           f'<text x="22" y="34" font-size="18" font-weight="bold">{escape(MEASURE)}</text>']
    scale = 486 / max(value for _, value in rows)
    for i, (label, value) in enumerate(rows):
        y = 60 + 41*i
        color = '#146c73' if i%2 == 0 else '#265487'
        svg += [f'<text x="22" y="{y+16}">{escape(label)}</text>',
                f'<rect x="262" y="{y}" width="{scale*value:.3f}" height="21" rx="3" fill="{color}"/>',
                f'<text x="831" y="{y+16}" text-anchor="end" font-weight="bold">{value:.2f}</text>']
    return '\n'.join(svg+['</g></svg>',''])


if __name__ == '__main__':
    require(hashlib.sha256(TABLE.read_bytes()).hexdigest() == "97af2d489fe60859676d39607a495acd2583e85588a6ea4d1e9a1360ac48606d", "Summary checksum mismatch")
    with TABLE.open() as f:
        rows = [(x['comparison'], float(x['value'])) for x in csv.DictReader(f)]
    require(len(dict(rows)) == len(rows) and all(math.isfinite(v) and v >= 0 for _,v in rows), 'Invalid table')
    if len(sys.argv) > 1:
        actual = extract(Path(sys.argv[1]))
        require(len(rows) == len(actual), 'Different number of rows')
        for (key, n), (name, val) in zip(rows, actual):
            require(key == name and math.isclose(n, val, abs_tol=1e-7), key)
        print('Replay agrees with the reference summary')
    (ROOT/'comparison.svg').write_text(render(rows), encoding='utf8')
