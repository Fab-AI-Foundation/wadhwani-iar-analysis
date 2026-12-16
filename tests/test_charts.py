"""Chart scales and pagination for sparse and extreme results."""

from xml.etree import ElementTree

from wadhwani_iar_analysis.breakdowns import GroupSize
from wadhwani_iar_analysis.charts import chart_scales, charts
from wadhwani_iar_analysis.results import Group, Score


def test_shared_scales_show_negative_alpha_and_error_above_100() -> None:
    size = GroupSize(12, 6)
    first = {
        "wer": Score(200, "percent", size, size),
        "transcript-alpha": Score(-0.25, "alpha", size, size),
    }
    second = {
        "wer": Score(0, "percent", size, size),
        "transcript-alpha": Score(None, "alpha", size, size),
    }
    view = {("North",): Group({"independent": first, "reference": second})}
    scales = chart_scales(view)
    assert scales == {"percent": (0, 200), "alpha": (-0.3, 1)}
    (svg,) = charts(
        "Test chart", ("region",), {("North",): first, ("South",): second}, scales
    )
    root = ElementTree.fromstring(svg)
    labels = list(root.itertext())
    assert {"200.00%", "-0.2500", "0.00%", "N/A"} <= set(labels)
    assert "12/12 items · 6/6 children" in svg
    for rect in root.iter("{http://www.w3.org/2000/svg}rect"):
        assert float(rect.get("width")) >= 0


def test_pagination_keeps_each_score_once_and_leaves_gaps_blank() -> None:
    size = GroupSize(12, 6)
    scores = {"A": Score(48.5, "words_per_minute", size, size)}
    series = {
        (f"Region {r}", f"Task {t}"): scores
        for r in range(5)
        for t in range(18)
        if (r, t) != (0, 0)
    }
    svgs = charts("Fluency", ("region", "task"), series, {"words_per_minute": (0, 50)})
    assert len(svgs) == 4
    labels = [t for svg in svgs for t in ElementTree.fromstring(svg).itertext()]
    assert labels.count("48.50") == len(series)
    assert labels.count("—") == 1
    assert "0.00" not in labels
