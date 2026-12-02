#!/usr/bin/env python3
"""
[INPUT]: reads config/branding.json and its logo image; writes into a MeowX v0.6.4 source tree.
[OUTPUT]: generates desktop, tray, internal, macOS, Android, Linux, and Windows brand assets.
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
from typing import Callable

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
except ImportError as exc:
    raise SystemExit("Pillow is required: python3 -m pip install Pillow") from exc


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "branding.json"

RESAMPLING = Image.Resampling.LANCZOS
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
TRAY_ICO_SIZES = [(16, 16), (20, 20), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)]

CREAM = (247, 241, 234)
INK = (46, 41, 51)
ROSE = (201, 81, 111)
SAKURA = (246, 185, 204)
BLACK = (18, 18, 18)
WHITE = (255, 255, 255)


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
        "macos/Runner/Assets.xcassets/AppIcon.appiconset",
        "windows/runner/resources",
        "windows/packaging/exe/inno_setup.iss",
    )
    missing = [item for item in required if not (source / item).exists()]
    if missing:
        raise SystemExit(f"SOURCE is not the expected MeowX tree; missing: {', '.join(missing)}")
    return source


def save(image: Image.Image, path: Path, **options: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, **options)


def edge_color(image: Image.Image) -> tuple[int, int, int]:
    rgb = image.convert("RGB")
    width, height = rgb.size
    edge = [rgb.getpixel((x, y)) for x in range(width) for y in (0, height - 1)]
    edge.extend(rgb.getpixel((x, y)) for y in range(height) for x in (0, width - 1))
    return tuple(sorted(pixel[channel] for pixel in edge)[len(edge) // 2] for channel in range(3))


def square_art(image: Image.Image, side: int = 1024) -> Image.Image:
    image = ImageOps.exif_transpose(image).convert("RGB")
    background = edge_color(image)
    contained = ImageOps.contain(image, (side, side), RESAMPLING)
    canvas = Image.new("RGB", (side, side), background)
    canvas.paste(contained, ((side - contained.width) // 2, (side - contained.height) // 2))
    return canvas.convert("RGBA")


def rounded(image: Image.Image, radius_ratio: float = 0.22) -> Image.Image:
    image = image.convert("RGBA")
    width, height = image.size
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, width - 1, height - 1),
        radius=round(min(width, height) * radius_ratio),
        fill=255,
    )
    image.putalpha(mask)
    return image


def circle(image: Image.Image) -> Image.Image:
    image = image.convert("RGBA")
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, image.width - 1, image.height - 1), fill=255)
    image.putalpha(mask)
    return image


def centered(image: Image.Image, side: int, fill: float, background: tuple[int, int, int, int] = (0, 0, 0, 0)) -> Image.Image:
    scale = side * fill / max(image.size)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    resized = image.resize(size, RESAMPLING).convert("RGBA")
    canvas = Image.new("RGBA", (side, side), background)
    canvas.alpha_composite(resized, ((side - resized.width) // 2, (side - resized.height) // 2))
    return canvas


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


def extract_glyph(image: Image.Image) -> Image.Image:
    work = ImageOps.exif_transpose(image).convert("RGB")
    work.thumbnail((1024, 1024), RESAMPLING)
    gray = ImageOps.grayscale(work)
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


def glyph_image(glyph: Image.Image, side: int, color: tuple[int, int, int], fill: float) -> Image.Image:
    solid = Image.new("RGBA", glyph.size, color + (255,))
    solid.putalpha(glyph)
    return centered(solid, side, fill)


def gradient(side: int, first: tuple[int, int, int], second: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGBA", (side, side))
    pixels = image.load()
    denominator = max(1, 2 * (side - 1))
    for y in range(side):
        for x in range(side):
            position = (x + y) / denominator
            pixels[x, y] = tuple(round(first[i] + (second[i] - first[i]) * position) for i in range(3)) + (255,)
    return image


def save_densities(
    source: Path,
    factory: Callable[[int], Image.Image],
    name: str,
    folder: str,
    dp: int,
) -> None:
    resource_root = source / "android/app/src/main/res"
    for density, scale in DENSITIES.items():
        save(factory(round(dp * scale)), resource_root / f"{folder}-{density}" / f"{name}.png", optimize=True)


def adaptive_xml(background: str, foreground: str, monochrome: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        f'    <background android:drawable="{background}" />\n'
        f'    <foreground android:drawable="@mipmap/{foreground}" />\n'
        f'    <monochrome android:drawable="@mipmap/{monochrome}" />\n'
        "</adaptive-icon>\n"
    )


def make_android(source: Path, art: Image.Image, glyph: Image.Image, background: tuple[int, int, int]) -> None:
    resource_root = source / "android/app/src/main/res"
    anydpi = resource_root / "mipmap-anydpi-v26"

    save_densities(source, lambda side: centered(art, side, 0.70), "ic_launcher_fg_light", "mipmap", 108)
    save_densities(source, lambda side: centered(art, side, 0.70), "ic_launcher_fg_dark", "mipmap", 108)
    save_densities(source, lambda side: glyph_image(glyph, side, WHITE, 0.58), "ic_launcher_mono", "mipmap", 108)

    default_xml = {
        "ic_launcher_light.xml": ("@color/ic_launcher_bg_light", "ic_launcher_fg_light"),
        "ic_launcher_round_light.xml": ("@color/ic_launcher_bg_light", "ic_launcher_fg_light"),
        "ic_launcher.xml": ("@color/ic_launcher_bg_dark", "ic_launcher_fg_dark"),
        "ic_launcher_round.xml": ("@color/ic_launcher_bg_dark", "ic_launcher_fg_dark"),
    }
    for filename, (bg, foreground) in default_xml.items():
        (anydpi / filename).write_text(adaptive_xml(bg, foreground, "ic_launcher_mono"), encoding="utf-8")

    variants = {
        "m_dark": (INK, WHITE),
        "m_light": (CREAM, BLACK),
        "x_duo": (CREAM, ROSE),
        "x_ink": (INK, ROSE),
        "x_gradient": (None, CREAM),
    }
    images = source / "assets/images"
    for name, (solid_background, foreground_color) in variants.items():
        background_factory = (
            (lambda side, color=solid_background: Image.new("RGBA", (side, side), color + (255,)))
            if solid_background is not None
            else (lambda side: gradient(side, SAKURA, ROSE))
        )
        prefix = "ic_launcher"
        if name.startswith("m_"):
            background_reference = f"@color/{prefix}_bg_{name}"
        else:
            save_densities(source, background_factory, f"{prefix}_bg_{name}", "mipmap", 108)
            background_reference = f"@mipmap/{prefix}_bg_{name}"
        save_densities(
            source,
            lambda side, color=foreground_color: glyph_image(glyph, side, color, 0.58),
            f"{prefix}_fg_{name}",
            "mipmap",
            108,
        )
        save_densities(
            source,
            lambda side: glyph_image(glyph, side, WHITE, 0.58),
            f"{prefix}_mono_{name}",
            "mipmap",
            108,
        )
        (anydpi / f"{prefix}_{name}.xml").write_text(
            adaptive_xml(
                background_reference,
                f"{prefix}_fg_{name}",
                f"{prefix}_mono_{name}",
            ),
            encoding="utf-8",
        )

        preview = background_factory(1024)
        preview.alpha_composite(glyph_image(glyph, 1024, foreground_color, 0.58))
        save(rounded(preview).resize((256, 256), RESAMPLING), images / f"app_icon_{name}_256.png", optimize=True)

    colors = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<resources>\n"
        f'    <color name="ic_launcher_bg_light">#{background[0]:02X}{background[1]:02X}{background[2]:02X}</color>\n'
        f'    <color name="ic_launcher_bg_dark">#{background[0]:02X}{background[1]:02X}{background[2]:02X}</color>\n'
        f'    <color name="ic_launcher_bg_m_dark">#{INK[0]:02X}{INK[1]:02X}{INK[2]:02X}</color>\n'
        f'    <color name="ic_launcher_bg_m_light">#{CREAM[0]:02X}{CREAM[1]:02X}{CREAM[2]:02X}</color>\n'
        "</resources>\n"
    )
    (resource_root / "values/ic_launcher_colors.xml").write_text(colors, encoding="utf-8")

    save_densities(source, lambda side: centered(circle(art), side, 192 / 288), "splash_text_light", "drawable", 288)
    save_densities(source, lambda side: centered(circle(art), side, 192 / 288), "splash_text_dark", "drawable", 288)
    save_densities(source, lambda side: glyph_image(glyph, side, WHITE, 0.90), "ic", "drawable", 24)
    save(glyph_image(glyph, 550, BLACK, 0.78), resource_root / "drawable/ic_shortcut_black.png", optimize=True)
    save(glyph_image(glyph, 550, WHITE, 0.78), resource_root / "drawable/ic_shortcut_white.png", optimize=True)

    banner = Image.new("RGBA", (640, 360), background + (255,))
    banner_icon = rounded(art).resize((300, 300), RESAMPLING)
    banner.alpha_composite(banner_icon, (170, 30))
    save(banner.convert("RGB").resize((320, 180), RESAMPLING), resource_root / "drawable-xhdpi/tv_banner.png", optimize=True)


def make_internal_and_desktop(source: Path, art: Image.Image, glyph: Image.Image) -> None:
    images = source / "assets/images"
    app_icon = rounded(art)
    app_icon_256 = app_icon.resize((256, 256), RESAMPLING)

    for filename in ("icon.png", "icon_light.png"):
        save(app_icon, images / filename, optimize=True)
    for filename in ("icon_256.png", "icon_light_256.png", "brand_head_dark_256.png", "brand_head_light_256.png"):
        save(app_icon_256, images / filename, optimize=True)

    black_glyph = glyph_image(glyph, 1024, BLACK, 0.82)
    white_glyph = glyph_image(glyph, 1024, WHITE, 0.82)
    for filename, image in (
        ("icon_black.png", black_glyph.resize((550, 550), RESAMPLING)),
        ("icon_white.png", white_glyph.resize((550, 550), RESAMPLING)),
        ("icon_black_macOS.png", black_glyph),
        ("icon_light_macOS.png", white_glyph),
        ("icon_template.png", black_glyph),
    ):
        save(image, images / filename, optimize=True)

    color_ico = app_icon.resize((256, 256), RESAMPLING)
    for filename in ("icon.ico", "icon_light.ico"):
        save(color_ico, images / filename, sizes=TRAY_ICO_SIZES)
    save(black_glyph.resize((256, 256), RESAMPLING), images / "icon_black.ico", sizes=TRAY_ICO_SIZES)
    save(white_glyph.resize((256, 256), RESAMPLING), images / "icon_white.ico", sizes=TRAY_ICO_SIZES)

    windows_icon = source / "windows/runner/resources/app_icon.ico"
    save(color_ico, windows_icon, sizes=ICO_SIZES)

    macos_icons = source / "macos/Runner/Assets.xcassets/AppIcon.appiconset"
    for side in (16, 32, 64, 128, 256, 512, 1024):
        save(app_icon.resize((side, side), RESAMPLING), macos_icons / f"app_icon_{side}.png", optimize=True)


def main() -> None:
    args = parse_args()
    source = validate_source(args.source)
    logo_path = load_logo_path()
    try:
        with Image.open(logo_path) as opened:
            original = opened.copy()
    except OSError as exc:
        raise SystemExit(f"Cannot read configured logo {logo_path}: {exc}") from exc

    art = square_art(original)
    glyph = extract_glyph(original)
    background = edge_color(art)

    make_internal_and_desktop(source, art, glyph)
    make_android(source, art, glyph, background)
    print(f"Generated MeowX brand assets in {source} from {logo_path}")


if __name__ == "__main__":
    main()
