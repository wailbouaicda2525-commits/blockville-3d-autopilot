"""Design system: six colours, one grid, three curves — and it must stay that way."""
import pytest

from PIL import Image

import doc_visual_system as vs


def luminance(hex_color: str) -> float:
    def channel(value: float) -> float:
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = [channel(c / 255) for c in vs.hex_rgb(hex_color)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    high, low = max(la, lb), min(la, lb)
    return (high + 0.05) / (low + 0.05)


def test_the_system_is_small_enough_to_hold_in_working_memory():
    assert len(vs.TOKENS["color"]) == 6
    assert len(vs.TOKENS["type"]) == 6
    assert vs.TOKENS["grid"]["columns"] == 12
    assert len(vs.TOKENS["motion"]) == 3


def test_every_colour_is_a_valid_hex():
    for name, value in vs.TOKENS["color"].items():
        assert value.startswith("#") and len(value) == 7, name
        assert vs.hex_rgb(value) and len(vs.hex_rgb(value)) == 3


@pytest.mark.parametrize("token", ["ink", "archive", "stamp", "ash"])
def test_body_colours_pass_wcag_aa_on_paper(token):
    assert contrast(vs.TOKENS["color"][token], vs.TOKENS["color"]["paper"]) >= 4.5


def test_brass_is_decorative_only():
    # it fails AA on purpose, so it may never carry text on paper
    assert contrast(vs.TOKENS["color"]["brass"], vs.TOKENS["color"]["paper"]) < 4.5


def test_colour_lookup_accepts_a_name_or_a_hex():
    assert vs._color("stamp") == vs.hex_rgb("#B3261E")
    assert vs._color("#000000") == (0, 0, 0)


def test_letter_spacing_widens_text():
    face = vs.font("bold", 28)
    plain = face.getlength("BLOCKVILLE")
    assert vs._tracked_width("BLOCKVILLE", face, 6.0) > plain


def test_wrap_respects_the_column_width():
    face = vs.font("black", vs.TOKENS["type"]["h2"])
    lines = vs.wrap("How Hitler Took Power in Eleven Months Without a Single Coup", face, 830)
    assert len(lines) > 1
    assert all(face.getlength(line) <= 830 for line in lines)


def test_paper_is_deterministic_and_warm():
    first = vs.paper(320, 180)
    second = vs.paper(320, 180)
    assert first.tobytes() == second.tobytes()
    r, g, b = first.getpixel((160, 90))
    assert r > g > b, "paper must stay warm, not grey"


def test_fonts_fall_back_instead_of_crashing():
    for family in ("black", "bold", "serif", "serif-light", "mono"):
        assert vs.font(family, 24).size == 24


def test_every_frame_is_full_hd(tmp_path):
    paths = vs.build_previews(tmp_path)
    assert [p.name for p in paths] == [
        "01-title.png", "02-lower-third.png", "03-quote.png",
        "04-stat.png", "05-sources.png",
    ]
    for path in paths:
        with Image.open(path) as frame:
            assert frame.size == (1920, 1080)


def test_a_frame_is_not_an_empty_canvas():
    frame = vs.frame_title({"title": "T", "thesis": "A test thesis.", "period": "1933"})
    colours = frame.getcolors(maxcolors=100000)
    assert colours is not None and len(colours) > 500


def test_stamp_fits_inside_the_frame():
    frame = vs.frame_title({"title": "Short", "thesis": "T", "period": "1933"})
    right_edge = frame.crop((1824, 0, 1920, 1080))
    # the stamp is red; nothing red should reach the last 96 px of the frame
    pixels = getattr(right_edge, "get_flattened_data", right_edge.getdata)()
    red_pixels = sum(1 for r, g, b in pixels if r > 140 and g < 90 and b < 80)
    assert red_pixels == 0


def test_cli_tokens_and_preview(tmp_path, capsys):
    assert vs.main(["--tokens"]) == 0
    assert "EDE6D6" in capsys.readouterr().out
    assert vs.main(["--preview", str(tmp_path)]) == 0
    assert vs.main([]) == 2
