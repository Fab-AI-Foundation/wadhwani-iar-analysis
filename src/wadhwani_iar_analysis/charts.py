"""Static SVG bar charts for Markdown. Only published group results reach here."""

from itertools import batched
from math import ceil
from textwrap import wrap
from xml.etree.ElementTree import Element, SubElement, tostring

from .results import Score, Series, View

HEADINGS = {
    "wer": "WER",
    "mer": "MER",
    "transcript-alpha": "Text α",
    "correctness-alpha": "Word α",
}
INK = "#172d43"
MUTED = "#486079"
COLORS = {"percent": "#b35325", "alpha": "#2571ad", "words_per_minute": "#008373"}


def _text(parent, x, y, label, size=15, weight=400, color=INK, anchor="start"):
    # CSV labels are text, never SVG markup, identifiers or file paths.
    clean = "".join(c if c.isprintable() else " " for c in label)
    el = SubElement(
        parent,
        "text",
        x=str(x),
        y=str(y),
        fill=color,
        **{"font-size": str(size), "font-weight": str(weight), "text-anchor": anchor},
    )
    el.text = clean
    return el


def _rect(parent, x, y, width, height, fill, radius=0):
    SubElement(
        parent,
        "rect",
        x=str(x),
        y=str(y),
        width=str(width),
        height=str(height),
        fill=fill,
        rx=str(radius),
    )


def chart_scales(view: View) -> dict[str, tuple[float, float]]:
    """Share axes across panels of a chart, including negative alpha and WER > 100."""
    scores = [
        score
        for group in view.values()
        for section in group.sections.values()
        for score in section.values()
    ]
    scales = {}
    for unit in dict.fromkeys(s.unit for s in scores):
        values = [s.value for s in scores if s.unit == unit and s.value is not None]
        if unit == "alpha":
            scales[unit] = (-ceil(-min([0, *values]) * 10) / 10, 1)
        else:
            step = 5 if unit == "percent" else 10
            scales[unit] = (0, max(1, ceil(max(values, default=0) / step)) * step)
    return scales


def _bar(svg, x, y, width, score: Score | None, scales, description):
    if score is None:
        _text(svg, x + width / 2, y + 6, "—", color=MUTED, anchor="middle")
        return
    cell = SubElement(svg, "g")
    items, children = score.total.used(score.used.items, score.used.children)
    description = "".join(c if c.isprintable() else " " for c in description)
    SubElement(
        cell, "title"
    ).text = f"{description} · {score.display} · {items} items · {children} children"
    if score.value is None:
        _text(cell, x + width / 2, y + 6, "N/A", color=MUTED, anchor="middle")
        return
    lo, hi = scales[score.unit]
    color = COLORS[score.unit]
    wide = width >= 145
    length = width - (99 if wide else 24)
    height = 8 if wide else 6
    start = x + 12
    zero = start - lo * length / (hi - lo)
    end = zero + score.value * length / (hi - lo)
    top = y - 4 if wide else y + 8
    _rect(cell, start, top, length, height, "#e0e8ee", 3)
    if end != zero:
        _rect(cell, min(zero, end), top, abs(end - zero), height, color, 2)
    if lo < 0:
        _rect(cell, zero - 0.6, top - 2, 1.2, height + 4, INK)
    if wide:
        _text(cell, x + width - 12, y + 5, score.display, 15, 600, anchor="end")
    else:
        _text(cell, x + width / 2, y, score.display, 16, 600, anchor="middle")


def _panel(title, dimensions, lookup, row_names, panels, columns, scales):
    split = len(dimensions) == 2
    count = len(panels) * len(columns)
    left = 202
    cell = max(88, 720 // count)
    panel_width = cell * len(columns)
    width = left + cell * count + 16
    rows = [wrap(name, 21) or [""] for name in row_names]
    heights = [max(46, 20 * len(lines) + 14) for lines in rows]
    bands = [wrap(name, max(8, (panel_width - 18) // 10)) or [""] for name in panels]
    band_height = 18 + 20 * max(map(len, bands)) if split else 0
    header = 42 + band_height
    height = header + sum(heights) + 40
    svg = Element(
        "svg",
        xmlns="http://www.w3.org/2000/svg",
        role="img",
        viewBox=f"0 0 {width} {height}",
        width=str(width),
        height=str(height),
        **{"font-family": "Segoe UI, Arial, sans-serif"},
    )
    SubElement(svg, "title").text = title
    _rect(svg, 0, 0, width, height, "#ffffff")
    _rect(svg, 0, 0, width, header, "#edf3f7")
    _text(svg, 16, header - 15, dimensions[-1].capitalize(), 16, 700)
    for p, lines in enumerate(bands):
        x = left + p * panel_width
        if split:
            _rect(svg, x, 0, panel_width - 2, band_height, INK)
            for i, line in enumerate(lines):
                _text(
                    svg,
                    x + panel_width / 2,
                    25 + 20 * i,
                    line,
                    16,
                    600,
                    "#ffffff",
                    "middle",
                )
        for j, col in enumerate(columns):
            _text(
                svg,
                x + cell * (j + 0.5),
                header - 15,
                HEADINGS.get(col, col),
                15,
                600,
                INK,
                "middle",
            )
    y = header
    for i, name in enumerate(row_names):
        if i % 2:
            _rect(svg, 0, y, width, heights[i], "#f5f8fa")
        mid = y + heights[i] / 2
        for n, line in enumerate(rows[i]):
            _text(svg, 16, mid + 5 + 20 * n - 10 * (len(rows[i]) - 1), line, 15, 600)
        for p, label in enumerate(panels):
            x = left + p * panel_width
            _rect(svg, x, y, 1, heights[i], "#ccd9e2")
            for j, col in enumerate(columns):
                score = lookup.get((name, label), {}).get(col)
                description = " · ".join(v for v in [label, name, col] if v)
                _bar(svg, x + j * cell, mid, cell, score, scales, description)
        y += heights[i]
    _rect(svg, 0, y, width, 1, "#ccd9e2")
    legends = {
        "percent": "Error rate",
        "alpha": "Agreement (α)",
        "words_per_minute": "Mean WCPM",
    }
    x = 16
    for unit, (lo, hi) in scales.items():
        suffix = "%" if unit == "percent" else ""
        legend = f"{legends[unit]}   {lo:g} to {hi:g}{suffix}"
        _rect(svg, x, y + 16, 16, 7, COLORS[unit], 3)
        _text(svg, x + 24, y + 25, legend, 14, 500, MUTED)
        x += 60 + len(legend) * 8
    key = []
    if "transcript-alpha" in columns:
        key.append("Text α = transcript")
    if "correctness-alpha" in columns:
        key.append("Word α = word correctness (experimental)")
    if key:
        _text(svg, width - 16, y + 25, "   ·   ".join(key), 13, 400, MUTED, "end")
    return tostring(svg, encoding="unicode")


def charts(
    title: str,
    dimensions: tuple[str, ...],
    series: Series,
    scales: dict[str, tuple[float, float]],
) -> list[str]:
    """Keep one task per row and facet crossed breakdowns by grade or region."""
    lookup = {
        (key[-1], key[0] if len(key) == 2 else ""): v for key, v in series.items()
    }
    rows = list(dict.fromkeys(k[0] for k in lookup))
    panels = list(dict.fromkeys(k[1] for k in lookup))
    columns = list(dict.fromkeys(col for scores in series.values() for col in scores))
    units = {s.unit for scores in series.values() for s in scores.values()}
    scales = {k: v for k, v in scales.items() if k in units}
    return [
        _panel(title, dimensions, lookup, names, labels, columns, scales)
        for labels in batched(panels, min(4, 12 // len(columns)))
        for names in batched(rows, 16)
    ]
