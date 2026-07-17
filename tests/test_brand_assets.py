from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "assets" / "dsa_vi"
WEB_BRAND = ROOT / "apps" / "dsa-web" / "public" / "brand"
SIZES = (16, 32, 48, 64, 128, 180, 256, 512)


def test_brand_svgs_are_parseable() -> None:
    for name in ("icon.svg", "logo-light.svg", "logo-dark.svg"):
        root = ET.parse(ASSETS / name).getroot()
        assert root.tag.endswith("svg")


def test_png_dimensions_and_web_copies() -> None:
    for size in SIZES:
        name = f"icon-{size}.png"
        with Image.open(ASSETS / name) as image:
            assert image.size == (size, size)
            assert image.mode == "RGBA"
        assert (WEB_BRAND / name).read_bytes() == (ASSETS / name).read_bytes()


def test_favicon_contains_common_sizes() -> None:
    with Image.open(ASSETS / "favicon.ico") as image:
        sizes = image.info.get("sizes", set())
    assert {(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)} <= sizes


def test_web_vector_and_favicon_copies_match() -> None:
    for name in ("icon.svg", "logo-light.svg", "logo-dark.svg", "favicon.ico"):
        assert (WEB_BRAND / name).read_bytes() == (ASSETS / name).read_bytes()
    assert (ROOT / "apps" / "dsa-web" / "public" / "favicon.svg").read_bytes() == (
        ASSETS / "icon.svg"
    ).read_bytes()
