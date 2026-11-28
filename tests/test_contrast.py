"""WCAG 2.2 AA contrast of the design tokens, light and dark, measured from the shipped tokens.css."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

CSS = (Path(__file__).resolve().parents[1] / "src" / "tenderlens" / "static" / "css" / "tokens.css").read_text()


def blocks() -> dict[str, dict[str, str]]:
    light_end = CSS.index("@media (prefers-color-scheme: dark)")
    light = CSS[:light_end]
    first_dark = CSS[light_end:].split("}", 1)[0]
    return {"light": dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})", light)), "dark": dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})", first_dark))}


def lum(hexv: str) -> float:
    c = [int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


TEXT = [("ink", "paper"), ("ink", "surface"), ("ink", "surface2"), ("ink2", "paper"), ("ink2", "surface"), ("ink2", "surface2"), ("primary", "paper"),
        ("primary", "surface"), ("on-primary", "primary"), ("link", "paper"), ("link", "surface"), ("primary-ink", "primary-soft"),
        ("indicator", "indicator-bg"), ("ok", "ok-bg"), ("citizen", "citizen-bg"), ("synth", "synth-bg"), ("danger", "danger-bg"), ("danger", "surface"),
        ("heat-ink0", "heat0"), ("heat-ink1", "heat1"), ("heat-ink2", "heat2"), ("heat-ink3", "heat3"), ("heat-ink4", "heat4")]
UI = [("focus", "paper"), ("focus", "surface"), ("rule-strong", "surface"), ("rule-strong", "paper")]


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_tokens_parse(scheme):
    assert len(blocks()[scheme]) > 30


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("fg,bg", TEXT)
def test_text_pairs_meet_4_5(scheme, fg, bg):
    t = blocks()[scheme]
    assert ratio(t[fg], t[bg]) >= 4.5, (scheme, fg, bg, round(ratio(t[fg], t[bg]), 2))


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("fg,bg", UI)
def test_ui_pairs_meet_3(scheme, fg, bg):
    t = blocks()[scheme]
    assert ratio(t[fg], t[bg]) >= 3.0, (scheme, fg, bg, round(ratio(t[fg], t[bg]), 2))
