#!/usr/bin/env python3
"""Generate raster brand assets from the canonical icon geometry."""

from pathlib import Path
import shutil

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent
WEB_BRAND = ROOT.parents[2] / "apps" / "dsa-web" / "public" / "brand"
WEB_PUBLIC = WEB_BRAND.parent
SIZES = (16, 32, 48, 64, 128, 180, 256, 512)
SCALE = 4


def scaled(points):
    return tuple(round(value * SCALE) for value in points)


def draw_icon(size: int) -> Image.Image:
    canvas = Image.new("RGBA", (512 * SCALE, 512 * SCALE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(scaled((32, 32, 480, 480)), radius=112 * SCALE, fill="#101828")

    draw.ellipse(scaled((63, 213, 227, 377)), fill="#E5484D")
    draw.ellipse(scaled((135, 190, 275, 330)), fill="#E5484D")
    draw.ellipse(scaled((178, 253, 302, 377)), fill="#E5484D")
    draw.rounded_rectangle(scaled((108, 286, 266, 390)), radius=52 * SCALE, fill="#E5484D")
    draw.ellipse(scaled((132, 272, 194, 334)), fill="#101828")
    draw.line(
        [(166 * SCALE, 370 * SCALE), (224 * SCALE, 374 * SCALE), (270 * SCALE, 352 * SCALE),
         (308 * SCALE, 313 * SCALE), (399 * SCALE, 202 * SCALE)],
        fill="#F5B942",
        width=42 * SCALE,
        joint="curve",
    )
    draw.polygon(
        [(375 * SCALE, 179 * SCALE), (447 * SCALE, 148 * SCALE), (434 * SCALE, 225 * SCALE)],
        fill="#F5B942",
    )
    for x, y in ((264, 342), (331, 285)):
        draw.ellipse(scaled((x - 12, y - 12, x + 12, y + 12)), fill="#FFFFFF")

    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    WEB_BRAND.mkdir(parents=True, exist_ok=True)
    images = {}
    for size in SIZES:
        image = draw_icon(size)
        images[size] = image
        image.save(ROOT / f"icon-{size}.png", format="PNG", optimize=True)

    images[256].save(
        ROOT / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    for name in ("icon.svg", "logo-light.svg", "logo-dark.svg", "favicon.ico"):
        shutil.copy2(ROOT / name, WEB_BRAND / name)
    for size in SIZES:
        shutil.copy2(ROOT / f"icon-{size}.png", WEB_BRAND / f"icon-{size}.png")
    shutil.copy2(ROOT / "icon.svg", WEB_PUBLIC / "favicon.svg")
    shutil.copy2(ROOT / "favicon.ico", WEB_PUBLIC / "favicon.ico")


if __name__ == "__main__":
    main()
