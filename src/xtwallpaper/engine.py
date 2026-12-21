"""Image preparation and output quantization for e-paper targets."""
from __future__ import annotations
import numpy as np
from PIL import Image

# Starter dimensions only; verify exact resolution for the particular device/firmware.
DEVICE_PROFILES = {
    "Xteink X3 (528×792)": (528, 792),
    "Xteink X4 Classic / Pro (480×800)": (480, 800),
    # The standard model is advertised as 800×480; presets follow portrait mode.
    "Metalio E-Ink 4 (480×800)": (480, 800),
    "Metalio E-Ink 4 Plus (684×1216)": (684, 1216),
    "Custom": (528, 792),
}
OUTPUT_MODES = {
    "4 gray levels": ("gray", 4),
    "16 gray levels": ("gray", 16),
    "256 gray levels (8-bit PNG)": ("gray", 256),
    "Kaleido 4096 colors (12-bit RGB)": ("kaleido", 4096),
    "Spectra 6 palette": ("spectra6", 6),
    "Full-color RGB (Gallery 3 / generic)": ("rgb", 0),
}


def image_transform_geometry(source_size: tuple[int, int], settings: dict) -> dict:
    """Return the image rectangle on the output screen using render_image's geometry."""
    source_width, source_height = source_size
    rotation = int(settings.get("rotation", 0)) % 360
    if rotation not in (0, 90, 180, 270):
        raise ValueError("rotation must be a multiple of 90 degrees")
    rotated_size = (source_height, source_width) if rotation in (90, 270) else source_size
    screen_width, screen_height = settings["size"]
    fit_mode = settings.get("fit_mode", "Cover")
    fit = max if fit_mode == "Cover" else min
    factor = fit(screen_width / rotated_size[0], screen_height / rotated_size[1]) * settings.get("zoom", 100) / 100
    rendered_width = max(1, round(rotated_size[0] * factor))
    rendered_height = max(1, round(rotated_size[1] * factor))
    left = round((screen_width - rendered_width) / 2 + settings.get("offset_x", 0))
    top = round((screen_height - rendered_height) / 2 + settings.get("offset_y", 0))
    return {
        "left": left, "top": top,
        "width": rendered_width, "height": rendered_height,
        "rotated_width": rotated_size[0], "rotated_height": rotated_size[1],
    }


def source_point_to_screen(source_size: tuple[int, int], settings: dict, point: tuple[float, float]) -> tuple[float, float]:
    """Map a normalized source-image point (0..1) to output-screen coordinates."""
    source_width, source_height = source_size
    x = float(point[0]) * max(0, source_width - 1)
    y = float(point[1]) * max(0, source_height - 1)
    rotation = int(settings.get("rotation", 0)) % 360
    if rotation == 90:
        x, y = source_height - 1 - y, x
    elif rotation == 180:
        x, y = source_width - 1 - x, source_height - 1 - y
    elif rotation == 270:
        x, y = y, source_width - 1 - x
    geometry = image_transform_geometry(source_size, settings)
    sx = geometry["width"] / geometry["rotated_width"]
    sy = geometry["height"] / geometry["rotated_height"]
    return geometry["left"] + (x + .5) * sx - .5, geometry["top"] + (y + .5) * sy - .5


def screen_point_to_source(source_size: tuple[int, int], settings: dict, point: tuple[float, float]) -> tuple[float, float] | None:
    """Map an output-screen point inside the visible image back to normalized source coordinates."""
    source_width, source_height = source_size
    geometry = image_transform_geometry(source_size, settings)
    x, y = point
    if not (geometry["left"] <= x < geometry["left"] + geometry["width"] and
            geometry["top"] <= y < geometry["top"] + geometry["height"]):
        return None
    sx = geometry["width"] / geometry["rotated_width"]
    sy = geometry["height"] / geometry["rotated_height"]
    x = (x - geometry["left"] + .5) / sx - .5
    y = (y - geometry["top"] + .5) / sy - .5
    rotation = int(settings.get("rotation", 0)) % 360
    if rotation == 90:
        x, y = y, source_height - 1 - x
    elif rotation == 180:
        x, y = source_width - 1 - x, source_height - 1 - y
    elif rotation == 270:
        x, y = source_width - 1 - y, x
    return (min(1.0, max(0.0, x / max(1, source_width - 1))),
            min(1.0, max(0.0, y / max(1, source_height - 1))))


def centered_offsets(settings: dict, source_size: tuple[int, int] | None = None,
                     source_point: tuple[float, float] | None = None) -> tuple[float, float]:
    """Return offsets to center the image, or a source point, without changing zoom."""
    if source_point is None:
        return 0.0, 0.0
    if source_size is None:
        raise ValueError("source_size is required when centering a source point")
    point_x, point_y = source_point_to_screen(source_size, settings, source_point)
    screen_width, screen_height = settings["size"]
    return (settings.get("offset_x", 0) + screen_width / 2 - point_x,
            settings.get("offset_y", 0) + screen_height / 2 - point_y)
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32)
KERNELS = {
    "Floyd–Steinberg": [(1,0,7/16),(-1,1,3/16),(0,1,5/16),(1,1,1/16)],
    "Atkinson": [(1,0,1/8),(2,0,1/8),(-1,1,1/8),(0,1,1/8),(1,1,1/8),(0,2,1/8)],
    "Jarvis–Judice–Ninke": [(1,0,7/48),(2,0,5/48),(-2,1,3/48),(-1,1,5/48),(0,1,7/48),(1,1,5/48),(2,1,3/48),(-2,2,1/48),(-1,2,3/48),(0,2,5/48),(1,2,3/48),(2,2,1/48)],
    "Stucki": [(1,0,8/42),(2,0,4/42),(-2,1,2/42),(-1,1,4/42),(0,1,8/42),(1,1,4/42),(2,1,2/42),(-2,2,1/42),(-1,2,2/42),(0,2,4/42),(1,2,2/42),(2,2,1/42)],
    "Burkes": [(1,0,8/32),(2,0,4/32),(-2,1,2/32),(-1,1,4/32),(0,1,8/32),(1,1,4/32),(2,1,2/32)],
}
SPECTRA6 = np.array([[0,0,0],[255,255,255],[220,0,0],[255,230,0],[0,80,200],[0,150,70]], dtype=np.float32)

def _quantize_gray(image: Image.Image, levels: int, method: str) -> Image.Image:
    arr = np.asarray(image.convert("L"), dtype=np.float32).copy()
    if levels <= 1: return Image.fromarray(np.zeros(arr.shape, dtype=np.uint8), "L")
    step = 255.0 / (levels - 1)
    if method == "None":
        out = np.floor(arr / step + 0.5) * step
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "L")
    if method == "Bayer 4×4":
        yy, xx = np.indices(arr.shape)
        arr = np.clip(arr + (BAYER4[yy % 4, xx % 4] - 7.5) * (step / 16), 0, 255)
        return Image.fromarray(np.clip(np.rint(arr / step) * step, 0, 255).astype(np.uint8), "L")
    kernel = KERNELS.get(method)
    if not kernel:
        return Image.fromarray(np.clip(np.rint(arr / step) * step, 0, 255).astype(np.uint8), "L")
    h, w = arr.shape
    for y in range(h):
        for x in range(w):
            old = float(arr[y, x]); new = np.floor(old / step + 0.5) * step
            arr[y, x] = new; error = old - new
            for dx, dy, weight in kernel:
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and ny < h: arr[ny, nx] = np.clip(arr[ny, nx] + error * weight, 0, 255)
    return Image.fromarray(np.clip(np.rint(arr / step) * step, 0, 255).astype(np.uint8), "L")

def _round_u8(values: np.ndarray) -> np.ndarray:
    """Match Uint8ClampedArray assignment (round to nearest, ties to even)."""
    return np.clip(np.rint(values), 0, 255).astype(np.uint8)


def _median_interior(source: np.ndarray, radius: int) -> np.ndarray:
    """Apply the browser editor's median window while leaving the border untouched."""
    height, width = source.shape[:2]
    result = source.copy()
    if height <= radius * 2 or width <= radius * 2:
        return result
    windows = [source[y:height - 2 * radius + y, x:width - 2 * radius + x]
               for y in range(2 * radius + 1) for x in range(2 * radius + 1)]
    result[radius:height - radius, radius:width - radius] = np.median(np.stack(windows), axis=0).astype(np.uint8)
    return result


def _adjust(img: Image.Image, settings: dict) -> Image.Image:
    """Apply the same per-pixel adjustments as the browser editor."""
    original_mode = img.mode
    arr = np.asarray(img, dtype=np.float64)
    brightness = max(.01, 1 + settings.get("brightness", 0) / 100)
    contrast = max(.01, 1 + settings.get("contrast", 0) / 100)
    gamma = max(.1, settings.get("gamma", 100) / 100)
    arr = arr * brightness
    arr = (arr - 128) * contrast + 128
    arr = 255 * np.power(np.clip(arr, 0, 255) / 255, 1 / gamma)
    pixels = _round_u8(arr)
    noise = settings.get("noise_reduction", 0)
    if noise:
        pixels = _median_interior(pixels, 1 if noise < 60 else 2)
    sharpness = settings.get("sharpness", 0)
    if sharpness and pixels.ndim >= 2 and pixels.shape[0] > 2 and pixels.shape[1] > 2:
        source = pixels.astype(np.float64)
        center = source[1:-1, 1:-1]
        average = (source[1:-1, :-2] + source[1:-1, 2:] + source[:-2, 1:-1] + source[2:, 1:-1]) / 4
        pixels = pixels.copy()
        pixels[1:-1, 1:-1] = _round_u8(np.clip(center + (center - average) * sharpness / 50, 0, 255))
    return Image.fromarray(pixels, mode=original_mode)


def _grayscale_canvas(image: Image.Image) -> Image.Image:
    """Match the web editor's rounded Rec. 601 conversion before adjustment."""
    rgb = np.asarray(image.convert("RGB"), dtype=np.float64)
    gray = np.floor(rgb[..., 0] * .299 + rgb[..., 1] * .587 + rgb[..., 2] * .114 + .5).astype(np.uint8)
    return Image.fromarray(gray, mode="L")

def render_image(source: Image.Image, settings: dict, *, preview: bool = False, pre_quantization: bool = False) -> Image.Image:
    """Render to the selected output profile. Set pre_quantization=True to return the adjusted image before dithering/palette quantization."""
    width, height = settings["size"]
    fit_mode = settings.get("fit_mode", "Cover")
    bg = (0, 0, 0) if fit_mode == "Fit (black bars)" else (255, 255, 255)
    canvas = Image.new("RGB", (width, height), bg)
    src = source.convert("RGB")
    if settings.get("rotation", 0): src = src.rotate(-int(settings["rotation"]), expand=True, resample=Image.Resampling.BICUBIC)
    geometry = image_transform_geometry(source.size, settings)
    src = src.resize((geometry["width"], geometry["height"]), Image.Resampling.LANCZOS)
    canvas.paste(src, (geometry["left"], geometry["top"]))
    mode = settings.get("output_mode", "4 gray levels")
    kind, _ = OUTPUT_MODES.get(mode, ("gray", 4))
    if kind == "gray":
        img = _adjust(_grayscale_canvas(canvas), settings)
        if pre_quantization:
            return img.convert("L")
        levels = OUTPUT_MODES[mode][1]
        return _quantize_gray(img, levels, "None" if preview else settings.get("dither", "Atkinson")) if levels < 256 else img.convert("L")
    img = _adjust(canvas, settings)
    if pre_quantization:
        return img.convert("RGB")
    if kind == "kaleido":
        # 16 quantization steps per RGB channel => 16^3 = 4096 possible RGB values.
        arr = np.asarray(img, dtype=np.uint16)
        arr = np.clip(np.floor(arr / 17.0 + 0.5) * 17, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, "RGB")
    if kind == "spectra6":
        arr = np.asarray(img, dtype=np.float32).reshape(-1, 3)
        # Nearest color in a simple six-color palette; controller-specific palettes may differ.
        idx = np.sum((arr[:, None, :] - SPECTRA6[None, :, :]) ** 2, axis=2).argmin(axis=1)
        return Image.fromarray(SPECTRA6[idx].reshape(height, width, 3).astype(np.uint8), "RGB")
    return img.convert("RGB")


def histogram_data(image: Image.Image, plot_height: int) -> tuple[np.ndarray, np.ndarray]:
    """Return 256 luminance bins and display heights with square-root scaling.

    The square-root display scale keeps dominant bins from visually flattening
    less frequent tones. Raw counts remain available for validation/tooltips.
    The tallest non-empty bin always reaches ``plot_height``.
    """
    gray = np.asarray(image.convert("L"), dtype=np.uint8).ravel()
    counts = np.bincount(gray, minlength=256)[:256]
    peak = int(counts.max()) if counts.size else 0
    if peak <= 0 or plot_height <= 0:
        return counts, np.zeros(256, dtype=np.int32)
    normalized = np.sqrt(counts.astype(np.float64) / peak)
    heights = np.rint(normalized * int(plot_height)).astype(np.int32)
    heights[counts > 0] = np.maximum(1, heights[counts > 0])
    return counts, heights

def four_level_dither(image: Image.Image, method: str = "Atkinson") -> Image.Image:
    """Backward-compatible helper for classic four-level grayscale output."""
    return _quantize_gray(image, 4, method)
