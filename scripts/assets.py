#!/usr/bin/env python3
"""
[INPUT]: Logo artwork and icon background from config/branding.json.
[OUTPUT]: Application icons, monochrome glyphs and default account avatars.
[POS]: the single brand-asset generator for MeowX-Custom; SOURCE is the upstream checkout to update.
[PROTOCOL]: Update this header on change, then check AGENTS.md

Usage: python3 scripts/assets.py SOURCE
Requires Pillow.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path


try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
except ImportError as exc:
    raise SystemExit("Pillow is required: python3 -m pip install Pillow") from exc


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "branding.json"

RESAMPLING = Image.Resampling.LANCZOS
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate MeowX brand assets from config/branding.json")
    parser.add_argument("source", type=Path, metavar="SOURCE", help="MeowX v0.6.4 source directory")
    return parser.parse_args()


def load_logo_path() -> Path:
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing branding configuration: {CONFIG_PATH}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {CONFIG_PATH}: {exc}") from exc

    logo = config.get("logo")
    if not isinstance(logo, str) or not logo.strip():
        raise SystemExit(f"{CONFIG_PATH} must contain a non-empty string key named 'logo'")

    logo_path = Path(logo).expanduser()
    if not logo_path.is_absolute():
        logo_path = PROJECT_ROOT / logo_path
    logo_path = logo_path.resolve()
    if not logo_path.is_file():
        raise SystemExit(f"Configured logo does not exist: {logo_path}")
    return logo_path


def validate_source(source: Path) -> Path:
    source = source.expanduser().resolve()
    required = (
        "pubspec.yaml",
        "assets/images",
        "android/app/src/main/res",
        "linux/packaging",
        "windows/runner/resources",
        "windows/packaging/exe/inno_setup.iss",
    )
    missing = [item for item in required if not (source / item).exists()]
    if missing:
        raise SystemExit(f"SOURCE is not the expected MeowX tree; missing: {', '.join(missing)}")
    return source


def edge_color(image: Image.Image) -> tuple[int, int, int]:
    rgb = image.convert("RGB")
    width, height = rgb.size
    edge = [rgb.getpixel((x, y)) for x in range(width) for y in (0, height - 1)]
    edge.extend(rgb.getpixel((x, y)) for y in range(height) for x in (0, width - 1))
    return tuple(sorted(pixel[channel] for pixel in edge)[len(edge) // 2] for channel in range(3))


def square_art(image: Image.Image, icon_background: tuple[int, int, int], side: int = 1024) -> Image.Image:
    if image.getchannel("A").getextrema()[0] < 255:
        bounds = image.getchannel("A").point(lambda value: 255 if value >= 240 else 0).getbbox()
        if bounds is None:
            raise SystemExit("The configured logo has no opaque artwork")
        art = Image.new("RGBA", image.size, icon_background + (255,))
        art.alpha_composite(image)
        return ImageOps.pad(art.crop(bounds), (side, side), RESAMPLING, color=icon_background + (255,))
    image = image.convert("RGB")
    background = edge_color(image)
    contained = ImageOps.contain(image, (side, side), RESAMPLING)
    canvas = Image.new("RGB", (side, side), background)
    canvas.paste(contained, ((side - contained.width) // 2, (side - contained.height) // 2))
    return canvas.convert("RGBA")


def percentile(histogram: list[int], fraction: float) -> int:
    target = sum(histogram) * fraction
    count = 0
    for value, occurrences in enumerate(histogram):
        count += occurrences
        if count >= target:
            return value
    return len(histogram) - 1


def largest_component(mask: Image.Image) -> Image.Image:
    mask = mask.convert("L")
    width, height = mask.size
    source = mask.load()
    visited = bytearray(width * height)
    largest: list[int] = []

    for y in range(height):
        for x in range(width):
            start = y * width + x
            if visited[start] or source[x, y] == 0:
                continue
            visited[start] = 1
            queue = deque([start])
            component: list[int] = []
            while queue:
                index = queue.popleft()
                component.append(index)
                px, py = index % width, index // width
                for ny in range(max(0, py - 1), min(height, py + 2)):
                    for nx in range(max(0, px - 1), min(width, px + 2)):
                        neighbor = ny * width + nx
                        if not visited[neighbor] and source[nx, ny] != 0:
                            visited[neighbor] = 1
                            queue.append(neighbor)
            if len(component) > len(largest):
                largest = component

    if not largest:
        raise SystemExit("Could not isolate a monochrome logo from the configured image")

    result = Image.new("L", mask.size, 0)
    pixels = result.load()
    for index in largest:
        pixels[index % width, index // width] = 255
    return result


def extract_glyph(image: Image.Image, *, flat_logo: bool = False) -> Image.Image:
    work = image.convert("RGB")
    work.thumbnail((1024, 1024), RESAMPLING)
    gray = ImageOps.grayscale(work)
    if flat_logo:
        # Compositing the light tile keeps its dark glyph distinct from the transparent margin.
        mask = gray.point(lambda value: max(0, min(255, (150 - value) * 255 // 80)))
    else:
        radius = max(6, round(min(gray.size) / 32))
        local_background = gray.filter(ImageFilter.GaussianBlur(radius))
        dark_detail = ImageChops.subtract(local_background, gray).filter(ImageFilter.GaussianBlur(0.8))
        threshold = min(32, max(18, percentile(dark_detail.histogram(), 0.92)))
        mask = dark_detail.point(lambda value: 255 if value >= threshold else 0)
        mask = largest_component(mask)
        mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    box = mask.point(lambda value: 255 if value >= 80 else 0).getbbox()
    if box is None:
        raise SystemExit("The extracted monochrome logo is empty")
    glyph = mask.crop(box)
    if glyph.width < work.width * 0.25 or glyph.height < work.height * 0.15:
        raise SystemExit("The extracted monochrome logo is too small; check the configured image")
    return glyph


def main() -> None:
    import subprocess
    import sys

    source = validate_source(parse_args().source)
    bg = tuple(bytes.fromhex(json.loads(CONFIG_PATH.read_text())["colors"]["iconBackground"].lstrip("#")))
    with Image.open(load_logo_path()) as original:
        image = ImageOps.exif_transpose(original).convert("RGBA")
        flat_logo = image.getchannel("A").getextrema()[0] < 255
        art = square_art(image, bg)
        glyph = extract_glyph(art if flat_logo else image, flat_logo=flat_logo)
    brand = source / "design/brand"
    for name in ("icon-art-light", "icon-art-dark", "icon-m-light", "icon-m-dark"):
        art.convert("RGB").save(brand / f"{name}.png")
    # Upstream extracts its monochrome mask from the black-on-white left half.
    sheet = Image.new("L", (glyph.width * 2, glyph.height), 255)
    sheet.paste(ImageOps.invert(glyph), (0, 0))
    sheet.paste(glyph, (glyph.width, 0))
    sheet.save(brand / "glyph-solid.png")
    generator = source / "scripts/make-brand-assets.py"
    code = generator.read_text()
    start, end = code.index("def full_art("), code.index("def glyph_alpha()")
    code = code[:start] + f"LIGHT_BG = DARK_BG = {bg!r}\n\ndef full_art(path, bg, side=1024):\n    return Image.open(path).convert('RGBA').resize((side, side), Image.LANCZOS)\n\n" + code[end:]
    # The generator locates its resource tree relative to its own file.
    adapted = generator.with_name("make-custom-assets.py")
    adapted.write_text(code)
    subprocess.run([sys.executable, adapted], check=True)
    res = source / "android/app/src/main/res"
    images = source / "assets/images"
    for theme, icon in (("light", "icon_light_256.png"), ("dark", "icon_256.png")):
        (images / f"brand_head_{theme}_256.png").write_bytes((images / icon).read_bytes())
    for variant in ("x_ink", "x_duo", "x_gradient"):
        for folder in res.glob("mipmap-*"):
            if folder.name == "mipmap-anydpi-v26":
                xml = (folder / "ic_launcher_m_light.xml").read_text()
                (folder / f"ic_launcher_{variant}.xml").write_text(xml)
            else:
                for layer in ("fg", "mono"):
                    target = folder / f"ic_launcher_{layer}_{variant}.png"
                    if target.exists(): target.write_bytes((folder / f"ic_launcher_{layer}_m_light.png").read_bytes())
                bg_file = folder / f"ic_launcher_bg_{variant}.png"
                if bg_file.exists():
                    with Image.open(bg_file) as current: size = current.size
                    Image.new("RGB", size, bg).save(bg_file)
        (images / f"app_icon_{variant}_256.png").write_bytes((images / "app_icon_m_light_256.png").read_bytes())
    (images / "icon_template.png").write_bytes((images / "icon_black.png").read_bytes())


if __name__ == "__main__":
    main()
