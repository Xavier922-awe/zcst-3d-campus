from collections import deque
from pathlib import Path
import io
import math
import random
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import requests

ROOT = Path(__file__).parent
TEX = ROOT / "textures"
HEADERS = {"User-Agent": "ZCST-Campus-3D-Pipeline/1.0 (CC0 asset fetch)"}


def download_bytes(url: str, timeout: int = 45) -> bytes:
    last_err = None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
            r.raise_for_status()
            return r.content
        except Exception as e:
            last_err = e
    raise RuntimeError(f"Failed to download {url}: {last_err}")


def save_normalized_jpg(raw: bytes, dest: Path, max_size: int = 1024, quality: int = 86, force: bool = False):
    if dest.is_file() and not force:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    if max(img.size) > max_size or max(img.size) != min(img.size):
        w, h = img.size
        scale = min(1.0, max_size / max(w, h))
        nw, nh = max(16, int(round(w * scale))), max(16, int(round(h * scale)))
        if (nw, nh) != (w, h):
            img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    img.save(dest, format="JPEG", quality=quality, optimize=True)


def fetch_polyhaven_tex(category: str, asset_id: str, max_size: int = 1024):
    out_dir = TEX / category
    out_dir.mkdir(parents=True, exist_ok=True)
    wanted = {
        "diff": ("Diffuse", f"{asset_id}_diff.jpg"),
        "nor_gl": ("nor_gl", f"{asset_id}_nor_gl.jpg"),
        "rough": ("Rough", f"{asset_id}_rough.jpg"),
    }
    if all((out_dir / fname).is_file() for _, fname in wanted.values()):
        return
    api_url = f"https://api.polyhaven.com/files/{asset_id}"
    meta = requests.get(api_url, headers=HEADERS, timeout=30).json()
    for kind, (key, fname) in wanted.items():
        dest = out_dir / fname
        if dest.is_file():
            continue
        node = meta.get(key)
        if not node:
            raise RuntimeError(f"Poly Haven {asset_id} missing map {key}")
        res_block = node.get("1k") or node.get("2k") or next(iter(node.values()))
        fmt_block = res_block.get("jpg") or res_block.get("png") or next(iter(res_block.values()))
        url = fmt_block["url"]
        print(f"[PH] {asset_id} {kind} <- {url}")
        save_normalized_jpg(download_bytes(url), dest, max_size=max_size)


def fetch_ambientcg_zip(category: str, asset_id: str, suffixes: dict, max_size: int = 1024):
    out_dir = TEX / category
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = {suf: out_dir / fname for suf, fname in suffixes.items()}
    if all(p.is_file() for p in targets.values()):
        return
    url = f"https://ambientcg.com/get?file={asset_id}_1K-JPG.zip"
    print(f"[aCG] {asset_id} <- {url}")
    data = download_bytes(url, timeout=60)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        for suf, dest in targets.items():
            if dest.is_file():
                continue
            match = next(
                (n for n in names if suf.lower() in n.lower() and n.lower().endswith((".jpg", ".jpeg", ".png"))),
                None,
            )
            if not match:
                print(f"[aCG] {asset_id} optional suffix {suf} not in zip, skipping.")
                continue
            save_normalized_jpg(zf.read(match), dest, max_size=max_size)


def bleed_alpha_rgb(rgb: np.ndarray, alpha: np.ndarray, passes: int = 8) -> np.ndarray:
    """Dilate foreground RGB colors into transparent background pixels to prevent dark halo on mipmaps."""
    out = rgb.copy().astype(np.float32)
    mask = alpha > 24
    for _ in range(passes):
        if mask.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(mask.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            shifted_m = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
            shifted_c = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            acc += shifted_c * shifted_m[..., None]
            cnt += shifted_m.astype(np.float32)
        fill = (~mask) & (cnt > 0)
        if not fill.any():
            break
        out[fill] = acc[fill] / cnt[fill, None]
        mask = mask | fill
    return np.clip(out, 0, 255).astype(np.uint8)


def extract_green_leaf_sprites(rgba_img: Image.Image, nor_img: Image.Image, rough_img: Image.Image, max_y_frac: float = 1.0, min_green_diff: int = 8):
    """Extract isolated green leaf sprites (RGBA + normal + roughness crops) using per-component alpha masking."""
    work_rgba = rgba_img.resize((512, 512), Image.Resampling.BILINEAR)
    arr = np.array(work_rgba)
    r, g, b, a = arr[..., 0].astype(int), arr[..., 1].astype(int), arr[..., 2].astype(int), arr[..., 3]
    y_limit = int(512 * max_y_frac)
    # Detect components strictly from alpha + overall green hue (do not punch holes inside leaf veins)
    mask = (a > 160) & (g >= r - 2) & (g > b + min_green_diff)
    mask[y_limit:, :] = False

    labels = np.zeros(mask.shape, dtype=np.int32)
    comps = []
    cid = 0
    for y in range(y_limit):
        for x in range(512):
            if mask[y, x] and labels[y, x] == 0:
                cid += 1
                q = deque([(y, x)])
                labels[y, x] = cid
                minx = maxx = x
                miny = maxy = y
                area = 0
                while q:
                    cy, cx = q.popleft()
                    area += 1
                    if cx < minx: minx = cx
                    if cx > maxx: maxx = cx
                    if cy < miny: miny = cy
                    if cy > maxy: maxy = cy
                    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < y_limit and 0 <= nx < 512 and mask[ny, nx] and labels[ny, nx] == 0:
                            labels[ny, nx] = cid
                            q.append((ny, nx))
                if area >= 600:
                    comps.append((cid, minx * 2, miny * 2, (maxx + 1) * 2, (maxy + 1) * 2, area))

    comps.sort(key=lambda t: t[5], reverse=True)
    sprites = []
    w_full, h_full = rgba_img.size
    nor_full = nor_img.resize((w_full, h_full), Image.Resampling.BILINEAR)
    rough_full = rough_img.resize((w_full, h_full), Image.Resampling.BILINEAR)
    for comp_id, x0, y0, x1, y1, _ in comps[:10]:
        # Skip flower calyx region in shrub_01 top-left
        if max_y_frac < 0.9 and x0 < 420 and y0 < 240:
            continue
        sp_rgba = rgba_img.crop((x0, y0, x1, y1))
        sp_arr = np.array(sp_rgba)
        comp_crop_512 = Image.fromarray(((labels[y0 // 2 : y1 // 2, x0 // 2 : x1 // 2] == comp_id).astype(np.uint8) * 255), mode="L")
        comp_crop = np.array(comp_crop_512.resize(sp_rgba.size, Image.Resampling.BILINEAR)) > 160
        sr, sg, sb, sa = sp_arr[..., 0].astype(int), sp_arr[..., 1].astype(int), sp_arr[..., 2].astype(int), sp_arr[..., 3]
        # Exclude flat UV-gutter pixels by checking local 3x3 luminance variation
        lum = (0.3 * sr + 0.59 * sg + 0.11 * sb).astype(np.float32)
        gx_l = np.abs(np.roll(lum, 1, axis=1) - np.roll(lum, -1, axis=1))
        gy_l = np.abs(np.roll(lum, 1, axis=0) - np.roll(lum, -1, axis=0))
        textured = (gx_l + gy_l) > 2.2
        valid = comp_crop & (sa > 160) & textured
        # Fill tiny interior smooth pixels inside real leaf via morphological closing
        valid_img = Image.fromarray((valid.astype(np.uint8) * 255), mode="L").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
        valid = (np.array(valid_img) > 128) & comp_crop & (sa > 160)
        if valid.sum() < 2400:
            continue
        if ((sr > 180) & (sg > 180) & (sb > 140) & valid).mean() > 0.02:
            continue
        sp_nor = nor_full.crop((x0, y0, x1, y1))
        nor_arr = np.array(sp_nor)[..., :2].astype(np.float32)
        if float(nor_arr[valid].std()) < 4.5:
            continue
        sp_arr[..., 3] = np.where(valid, sa, 0)
        sp_rgba = Image.fromarray(sp_arr, mode="RGBA")
        sp_rough = rough_full.crop((x0, y0, x1, y1))
        sprites.append((sp_rgba, sp_nor, sp_rough))
    return sprites


def compose_foliage_cluster(
    sprites,
    out_rgba: Path,
    out_nor: Path,
    out_rough: Path,
    seed: int,
    count: int = 58,
    scale_range=(0.24, 0.42),
    bright_range=(0.82, 1.15),
    spread: float = 0.38,
):
    S = 1024
    rng = random.Random(seed)
    canvas_rgb = Image.new("RGB", (S, S), (46, 94, 34))
    canvas_a = Image.new("L", (S, S), 0)
    canvas_nor = Image.new("RGB", (S, S), (128, 128, 255))
    canvas_rough = Image.new("L", (S, S), 145)

    # Subtle woody branchlets radiating inside the cluster
    draw_rgb = ImageDraw.Draw(canvas_rgb)
    draw_a = ImageDraw.Draw(canvas_a)
    for b_i in range(5):
        ang = -math.pi / 2 + (b_i - 2) * 0.42 + rng.uniform(-0.15, 0.15)
        x0, y0 = 512, 920
        x1 = int(512 + math.cos(ang) * 440)
        y1 = int(920 + math.sin(ang) * 520)
        draw_rgb.line([(x0, y0), (x1, y1)], fill=(68, 54, 36), width=10)
        draw_a.line([(x0, y0), (x1, y1)], fill=255, width=10)

    # Scatter overlapping rotated leaves to form a lush natural botanical spray
    for i in range(count):
        sp_rgba, sp_nor, sp_rough = rng.choice(sprites)
        # Distribute in a slightly rounded cluster centered at (512, 500)
        r_dist = (rng.random() ** 0.55) * (S * spread)
        theta = rng.uniform(0, 2 * math.pi)
        cx = 512 + math.cos(theta) * r_dist
        cy = 500 + math.sin(theta) * r_dist * 0.96

        sc = rng.uniform(*scale_range) * (S / max(sp_rgba.size))
        nw = max(24, int(sp_rgba.width * sc))
        nh = max(24, int(sp_rgba.height * sc))

        rot = math.degrees(theta) + 90 + rng.uniform(-42, 42)
        flip = rng.random() < 0.5

        sub_rgba = sp_rgba.resize((nw, nh), Image.Resampling.LANCZOS)
        sub_nor = sp_nor.resize((nw, nh), Image.Resampling.BILINEAR)
        sub_rough = sp_rough.resize((nw, nh), Image.Resampling.BILINEAR)
        if flip:
            sub_rgba = sub_rgba.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            sub_nor = sub_nor.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            sub_rough = sub_rough.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

        # Brightness variation for natural canopy depth (inner darker, outer sunlit)
        depth_factor = 0.78 + 0.30 * (i / max(1, count - 1))
        br = rng.uniform(*bright_range) * depth_factor
        rgb_only = ImageEnhance.Brightness(sub_rgba.convert("RGB")).enhance(br)
        a_only = sub_rgba.getchannel("A")
        sub_rgba_tinted = Image.merge("RGBA", (*rgb_only.split(), a_only))

        rot_rgba = sub_rgba_tinted.rotate(rot, expand=True, resample=Image.Resampling.BICUBIC)
        rot_a = rot_rgba.getchannel("A")
        rot_nor = sub_nor.rotate(rot, expand=True, resample=Image.Resampling.BILINEAR, fillcolor=(128, 128, 255))
        rot_rough = sub_rough.rotate(rot, expand=True, resample=Image.Resampling.BILINEAR, fillcolor=145)

        px = int(cx - rot_rgba.width / 2)
        py = int(cy - rot_rgba.height / 2)

        canvas_rgb.paste(rot_rgba.convert("RGB"), (px, py), rot_a)
        # Union alpha cleanly
        patch_a = Image.new("L", (S, S), 0)
        patch_a.paste(rot_a, (px, py))
        a_arr = np.maximum(np.array(canvas_a), np.array(patch_a))
        canvas_a = Image.fromarray(a_arr, mode="L")
        canvas_nor.paste(rot_nor, (px, py), rot_a)
        canvas_rough.paste(rot_rough, (px, py), rot_a)

    rgb_arr = bleed_alpha_rgb(np.array(canvas_rgb), np.array(canvas_a), passes=8)
    rgba = np.dstack([rgb_arr, np.array(canvas_a)])
    Image.fromarray(rgba, mode="RGBA").save(out_rgba, format="PNG", optimize=True)
    canvas_nor.resize((512, 512), Image.Resampling.LANCZOS).save(out_nor, format="JPEG", quality=85, optimize=True)
    canvas_rough.resize((512, 512), Image.Resampling.LANCZOS).save(out_rough, format="JPEG", quality=85, optimize=True)


def fetch_polyhaven_leaf_card(asset_id: str, prefix: str, base_url_tpl: str, max_y_frac: float, seed: int, count: int):
    out_dir = TEX / "foliage"
    out_dir.mkdir(parents=True, exist_ok=True)
    atlas_rgba_path = out_dir / f"{prefix}_atlas_rgba.png"
    atlas_nor_path = out_dir / f"{prefix}_atlas_nor_gl.jpg"
    atlas_rough_path = out_dir / f"{prefix}_atlas_rough.jpg"

    rgba_path = out_dir / f"{prefix}_rgba.png"
    nor_path = out_dir / f"{prefix}_nor_gl.jpg"
    rough_path = out_dir / f"{prefix}_rough.jpg"

    if not atlas_rgba_path.is_file():
        print(f"[PH-Foliage] {asset_id} -> {prefix} atlas")
        diff_raw = download_bytes(base_url_tpl.format(part="diff"))
        alpha_raw = download_bytes(base_url_tpl.format(part="alpha"))
        nor_raw = download_bytes(base_url_tpl.format(part="nor_gl"))
        rough_raw = download_bytes(base_url_tpl.format(part="rough"))

        diff_img = Image.open(io.BytesIO(diff_raw)).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        alpha_img = Image.open(io.BytesIO(alpha_raw)).convert("L").resize((1024, 1024), Image.Resampling.LANCZOS)
        rgba = np.dstack([np.array(diff_img), np.array(alpha_img)])
        Image.fromarray(rgba, mode="RGBA").save(atlas_rgba_path, format="PNG", optimize=True)
        save_normalized_jpg(nor_raw, atlas_nor_path, max_size=512, quality=85, force=True)
        save_normalized_jpg(rough_raw, atlas_rough_path, max_size=512, quality=85, force=True)

    atlas_rgba = Image.open(atlas_rgba_path).convert("RGBA")
    atlas_nor = Image.open(atlas_nor_path).convert("RGB")
    atlas_rough = Image.open(atlas_rough_path).convert("L")
    sprites = extract_green_leaf_sprites(atlas_rgba, atlas_nor, atlas_rough, max_y_frac=max_y_frac)
    if not sprites:
        raise RuntimeError(f"No green leaf sprites extracted from {atlas_rgba_path}")
    print(f"[Cluster-Foliage] Compositing {prefix} cluster from {len(sprites)} real leaf sprites...")
    compose_foliage_cluster(
        sprites,
        rgba_path,
        nor_path,
        rough_path,
        seed=seed,
        count=count,
        scale_range=(0.24, 0.42),
        spread=0.34,
    )


def generate_palm_frond_maps():
    out_dir = TEX / "foliage"
    out_dir.mkdir(parents=True, exist_ok=True)
    rgba_path = out_dir / "palm_frond_rgba.png"
    nor_path = out_dir / "palm_frond_nor_gl.png"
    rough_path = out_dir / "palm_frond_rough.png"
    if rgba_path.is_file() and nor_path.is_file() and rough_path.is_file():
        return

    print("[Synth-Foliage] Generating 1024x1024 Royal Palm pinnate frond RGBA/Normal/Roughness...")
    S = 1024
    col_img = Image.new("RGB", (S, S), (58, 104, 34))
    alpha_img = Image.new("L", (S, S), 0)
    height_img = Image.new("L", (S, S), 0)

    cdraw = ImageDraw.Draw(col_img)
    adraw = ImageDraw.Draw(alpha_img)
    hdraw = ImageDraw.Draw(height_img)

    rng = random.Random(20261130)

    def spine_x(t: float) -> float:
        return 512.0 + 10.0 * math.sin(math.pi * t)

    spine_pts = [(spine_x(i / 64.0), 1004.0 - (i / 64.0) * 958.0) for i in range(65)]

    num_pairs = 42
    for idx in range(num_pairs):
        t = 0.08 + 0.90 * (idx / (num_pairs - 1))
        cx = spine_x(t)
        cy = 1004.0 - t * 958.0
        envelope = math.sin(math.pi * min(1.0, max(0.0, (t - 0.03) / 0.97))) ** 0.58
        base_len = 435.0 * envelope + 35.0 * (1.0 - t)
        blade_w = 18.0 * (0.55 + 0.45 * envelope)

        for side in (-1.0, 1.0):
            ang_deg = 64.0 - 44.0 * t + rng.uniform(-3.5, 3.5)
            ang = math.radians(ang_deg)
            dx = side * math.sin(ang)
            dy = -math.cos(ang)
            nx, ny = -dy, dx

            L = base_len * rng.uniform(0.92, 1.07)
            steps = 16
            left_pts, right_pts, center_pts = [], [], []
            for s_i in range(steps + 1):
                u = s_i / steps
                droop = 0.14 * L * (u ** 1.8) * side * 0.25
                px = cx + dx * L * u + droop
                py = cy + dy * L * u + 0.07 * L * (u ** 2)
                w = blade_w * math.sin(math.pi * (u ** 0.72)) * (1.0 - 0.25 * u)
                if u < 0.08:
                    w = max(w, blade_w * 0.32)
                left_pts.append((px + nx * w, py + ny * w))
                right_pts.append((px - nx * w, py - ny * w))
                center_pts.append((px, py))

            poly = left_pts + list(reversed(right_pts))
            g_var = rng.randint(-10, 14)
            base_c = (
                max(20, min(180, int(52 + 24 * t + g_var * 0.6))),
                max(40, min(210, int(102 + 28 * t + g_var))),
                max(15, min(120, int(26 + 14 * t + g_var * 0.3))),
            )
            mid_c = (min(210, base_c[0] + 18), min(230, base_c[1] + 24), min(150, base_c[2] + 8))
            cdraw.polygon(poly, fill=base_c)
            cdraw.line(center_pts, fill=mid_c, width=3)
            adraw.polygon(poly, fill=255)
            hdraw.polygon(poly, fill=145)
            hdraw.line(center_pts, fill=210, width=3)

    for i in range(len(spine_pts) - 1):
        t = i / (len(spine_pts) - 1)
        w = max(4, int(round(20 * (1.0 - 0.78 * t))))
        rc = (int(112 - 22 * t), int(142 - 12 * t), int(48 - 10 * t))
        cdraw.line([spine_pts[i], spine_pts[i + 1]], fill=rc, width=w)
        adraw.line([spine_pts[i], spine_pts[i + 1]], fill=255, width=w)
        hdraw.line([spine_pts[i], spine_pts[i + 1]], fill=245, width=w)

    height_smooth = height_img.filter(ImageFilter.GaussianBlur(radius=1.4))
    h_arr = np.array(height_smooth, dtype=np.float32) / 255.0

    gx = np.zeros_like(h_arr)
    gy = np.zeros_like(h_arr)
    gx[:, 1:-1] = (h_arr[:, 2:] - h_arr[:, :-2]) * 2.8
    gy[1:-1, :] = (h_arr[:-2, :] - h_arr[2:, :]) * 2.8
    nz = np.ones_like(h_arr)
    norm = np.sqrt(gx * gx + gy * gy + nz * nz)
    nor_arr = np.clip(
        np.dstack([(-gx / norm) * 0.5 + 0.5, (-gy / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5]) * 255.0,
        0,
        255,
    ).astype(np.uint8)
    Image.fromarray(nor_arr, mode="RGB").resize((512, 512), Image.Resampling.LANCZOS).save(nor_path, optimize=True)

    rough_arr = np.clip(155.0 - h_arr * 45.0, 95, 185).astype(np.uint8)
    Image.fromarray(rough_arr, mode="L").resize((512, 512), Image.Resampling.LANCZOS).save(rough_path, optimize=True)

    rgb_arr = bleed_alpha_rgb(np.array(col_img), np.array(alpha_img), passes=8)
    rgba = np.dstack([rgb_arr, np.array(alpha_img)])
    Image.fromarray(rgba, mode="RGBA").save(rgba_path, format="PNG", optimize=True)


def main():
    TEX.mkdir(parents=True, exist_ok=True)
    ph_assets = [
        ("brick", "red_brick", 1024),
        ("stone", "granite_tile", 1024),
        ("stone", "concrete_floor_worn_001", 1024),
        ("plaster", "white_plaster_02", 1024),
        ("plaster", "painted_plaster_wall", 1024),
        ("asphalt", "asphalt_02", 1024),
        ("paving", "floor_tiles_06", 1024),
        ("grass", "leafy_grass", 1024),
        ("roof", "roof_09", 1024),
        ("bark", "palm_tree_bark", 512),
        ("bark", "bark_brown_02", 512),
    ]
    for cat, aid, sz in ph_assets:
        fetch_polyhaven_tex(cat, aid, max_size=sz)

    fetch_ambientcg_zip(
        "paving",
        "Terrazzo013",
        {"_Color.": "Terrazzo013_diff.jpg", "_NormalGL.": "Terrazzo013_nor_gl.jpg", "_Roughness.": "Terrazzo013_rough.jpg"},
        max_size=1024,
    )
    fetch_ambientcg_zip(
        "roof",
        "RoofingTiles013A",
        {"_Color.": "RoofingTiles013A_diff.jpg", "_NormalGL.": "RoofingTiles013A_nor_gl.jpg", "_Roughness.": "RoofingTiles013A_rough.jpg"},
        max_size=1024,
    )
    fetch_ambientcg_zip(
        "grass",
        "Grass004",
        {"_Color.": "Grass004_diff.jpg", "_NormalGL.": "Grass004_nor_gl.jpg", "_Roughness.": "Grass004_rough.jpg"},
        max_size=1024,
    )
    fetch_ambientcg_zip(
        "glass",
        "Facade005",
        {
            "_Color.": "Facade005_diff.jpg",
            "_NormalGL.": "Facade005_nor_gl.jpg",
            "_Roughness.": "Facade005_rough.jpg",
            "_Metalness.": "Facade005_metal.jpg",
        },
        max_size=1024,
    )

    fetch_polyhaven_leaf_card(
        "island_tree_01",
        "banyan_leaf",
        "https://dl.polyhaven.org/file/ph-assets/Models/png/1k/island_tree_01/island_tree_01_leaves_{part}_1k.png",
        max_y_frac=1.0,
        seed=101,
        count=64,
    )
    fetch_polyhaven_leaf_card(
        "shrub_01",
        "shrub_leaf",
        "https://dl.polyhaven.org/file/ph-assets/Models/png/1k/shrub_01/shrub_01_{part}_1k.png",
        max_y_frac=0.72,
        seed=202,
        count=68,
    )
    generate_palm_frond_maps()

    # Create albedo-normalized bright diffuse maps so glTF MULTIPLY tinting yields true bright stucco/metal/tile shades
    norm_specs = [
        (TEX / "plaster/white_plaster_02_diff.jpg", TEX / "plaster/white_plaster_bright_diff.jpg", 0.89, 0.45),
        (TEX / "plaster/painted_plaster_wall_diff.jpg", TEX / "plaster/painted_plaster_bright_diff.jpg", 0.90, 0.50),
        (TEX / "roof/RoofingTiles013A_diff.jpg", TEX / "roof/RoofingTiles013A_bright_diff.jpg", 0.58, 0.90),
    ]
    for src, dst, target_mean, contrast in norm_specs:
        im = Image.open(src).convert("RGB")
        arr = np.array(im, dtype=np.float32) / 255.0
        cur_mean = float(arr.mean())
        # Compress contrast around cur_mean, then lift to target_mean
        arr = (arr - cur_mean) * contrast + target_mean
        arr = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(arr, mode="RGB").save(dst, format="JPEG", quality=86, optimize=True)

    optimize_existing_textures()
    generate_signage_textures()

    files = sorted(p.relative_to(TEX) for p in TEX.rglob("*") if p.is_file() and "_atlas_" not in p.name)
    total_kb = sum((TEX / f).stat().st_size for f in files) / 1024
    print(f"Prepared {len(files)} active texture files ({total_kb:.1f} KB total) under {TEX}")


def optimize_existing_textures():
    """Cap diffuse maps at 1024x1024 and normal/roughness maps at 512x512 (768x768 for brick/paving) for WebP size budget."""
    for p in sorted(TEX.rglob("*")):
        if not p.is_file() or "_atlas_" in p.name or "signage" in p.parts:
            continue
        if p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        rel = p.relative_to(TEX).as_posix().lower()
        is_non_color = any(k in p.stem.lower() for k in ("_nor_gl", "_rough", "_metal"))
        if is_non_color:
            limit = 768 if (rel.startswith("brick/") or rel.startswith("paving/")) else 512
        else:
            limit = 1024
        im = Image.open(p)
        w, h = im.size
        if max(w, h) > limit:
            scale = limit / max(w, h)
            nw, nh = max(16, int(round(w * scale))), max(16, int(round(h * scale)))
            im = im.resize((nw, nh), Image.Resampling.LANCZOS)
            if p.suffix.lower() in (".jpg", ".jpeg"):
                im.convert("RGB").save(p, format="JPEG", quality=84, optimize=True)
            else:
                im.save(p, format="PNG", optimize=True)
            print(f"[Resize] {rel}: {w}x{h} -> {nw}x{nh}")


def _font(size: int, bold: bool = True):
    path = r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\simhei.ttf"
    return ImageFont.truetype(path, size)


def _draw_centered_text(draw: ImageDraw.ImageDraw, box, text: str, font, fill, stroke_width=0, stroke_fill=None):
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    draw.text((cx, cy), text, font=font, fill=fill, anchor="mm", stroke_width=stroke_width, stroke_fill=stroke_fill)


def _make_nameplate(dest: Path, title: str, subtitle: str = "", bg=(24, 48, 88), border=(218, 178, 86), fg=(252, 248, 235), size=(768, 256)):
    w, h = size
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    # Subtle vertical metallic sheen gradient
    arr = np.array(img, dtype=np.float32)
    grad = np.linspace(1.12, 0.86, h)[:, None, None]
    arr = np.clip(arr * grad, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(img)
    pad = 12
    draw.rectangle((pad, pad, w - pad, h - pad), outline=border, width=6)
    draw.rectangle((pad + 10, pad + 10, w - pad - 10, h - pad - 10), outline=(border[0], border[1], border[2]), width=2)
    if subtitle:
        f_main = _font(int(h * 0.34), bold=True)
        f_sub = _font(int(h * 0.13), bold=False)
        _draw_centered_text(draw, (0, 8, w, int(h * 0.68)), title, f_main, fg)
        _draw_centered_text(draw, (0, int(h * 0.62), w, h - 14), subtitle, f_sub, border)
    else:
        fsize = int(h * (0.44 if len(title) <= 4 else 0.34 if len(title) <= 6 else 0.27))
        f_main = _font(fsize, bold=True)
        _draw_centered_text(draw, (0, 0, w, h), title, f_main, fg)
    img.save(dest, format="PNG", optimize=True)


def generate_signage_textures():
    sdir = TEX / "signage"
    sdir.mkdir(parents=True, exist_ok=True)

    # 1. east_gate_plaque.png: Brushed mirror stainless steel + gold "珠海科技学院"
    w, h = 1024, 256
    base = np.zeros((h, w, 3), dtype=np.uint8)
    y_grad = 198 + 28 * np.sin(np.linspace(0, math.pi * 3.0, h))[:, None]
    x_grad = 14 * np.sin(np.linspace(0, math.pi * 5.0, w))[None, :]
    val = np.clip(y_grad + x_grad, 150, 240).astype(np.uint8)
    base[..., 0] = val
    base[..., 1] = np.clip(val.astype(int) + 2, 0, 255).astype(np.uint8)
    base[..., 2] = np.clip(val.astype(int) + 6, 0, 255).astype(np.uint8)
    plaque = Image.fromarray(base, mode="RGB")
    d = ImageDraw.Draw(plaque)
    d.rectangle((8, 8, w - 9, h - 9), outline=(120, 128, 138), width=5)
    d.rectangle((18, 18, w - 19, h - 19), outline=(196, 158, 62), width=3)
    _draw_centered_text(d, (0, 0, w, h - 12), "珠海科技学院", _font(104, True), (218, 166, 44), stroke_width=3, stroke_fill=(118, 82, 16))
    _draw_centered_text(d, (0, h - 56, w, h - 16), "ZHUHAI COLLEGE OF SCIENCE AND TECHNOLOGY", _font(22, False), (52, 64, 82))
    plaque.save(sdir / "east_gate_plaque.png", format="PNG", optimize=True)

    # 2. globe_ring_slogan.png: Cobalt blue center band + silver rim edges + white slogan text
    w, h = 2048, 128
    ring = Image.new("RGB", (w, h), (16, 108, 198))
    d = ImageDraw.Draw(ring)
    d.rectangle((0, 0, w, 16), fill=(210, 218, 226))
    d.rectangle((0, h - 16, w, h), fill=(210, 218, 226))
    d.line((0, 17, w, 17), fill=(245, 248, 252), width=2)
    d.line((0, h - 18, w, h - 18), fill=(245, 248, 252), width=2)
    slogan = "建设一流创新性、应用型大学  ·  大力实施人才强校战略"
    f_ring = _font(32, True)
    _draw_centered_text(d, (0, 16, w // 2, h - 16), slogan, f_ring, (255, 255, 255))
    _draw_centered_text(d, (w // 2, 16, w, h - 16), slogan, f_ring, (255, 255, 255))
    ring.save(sdir / "globe_ring_slogan.png", format="PNG", optimize=True)

    # 3. east_gate_channel.png: Two stacked panels: top half 人行通道, bottom half 迎新通道
    w, h = 1024, 256
    ch = Image.new("RGB", (w, h), (12, 118, 96))
    d = ImageDraw.Draw(ch)
    for idx_row, label in enumerate(("人行通道", "迎新通道")):
        y0 = idx_row * (h // 2)
        y1 = y0 + (h // 2)
        d.rectangle((0, y0, w, y1), fill=(10, 112, 92))
        d.rectangle((24, y0 + 16, w - 24, y1 - 16), fill=(18, 92, 182), outline=(235, 244, 255), width=4)
        _draw_centered_text(d, (24, y0 + 16, w - 24, y1 - 16), label, _font(62, True), (255, 255, 255))
    ch.save(sdir / "east_gate_channel.png", format="PNG", optimize=True)

    # 4. Building nameplates
    nameplates = [
        ("nameplate_library.png", "图书馆", "LIBRARY", (134, 48, 34), (235, 198, 110), (252, 248, 238)),
        ("nameplate_mingde.png", "明德楼", "MINGDE BUILDING", (26, 56, 102), (218, 178, 86), (255, 252, 242)),
        ("nameplate_bowen.png", "博文楼", "BOWEN BUILDING", (26, 56, 102), (218, 178, 86), (255, 252, 242)),
        ("nameplate_zhishan.png", "至善楼", "ZHISHAN BUILDING", (26, 56, 102), (218, 178, 86), (255, 252, 242)),
        ("nameplate_guoxue.png", "国学院", "SCHOOL OF CHINESE STUDIES", (110, 42, 28), (222, 184, 96), (252, 246, 230)),
        ("nameplate_canteen1.png", "第一饭堂", "FIRST CANTEEN", (142, 62, 30), (242, 206, 128), (255, 252, 244)),
        ("nameplate_meiyuan.png", "梅园宿舍区", "MEIYUAN RESIDENCE", (148, 54, 46), (240, 204, 122), (255, 252, 245)),
        ("nameplate_lanyuan.png", "兰园宿舍区", "LANYUAN RESIDENCE", (24, 88, 132), (235, 202, 122), (255, 252, 245)),
    ]
    for fname, title, sub, bg, bd, fg in nameplates:
        _make_nameplate(sdir / fname, title, sub, bg=bg, border=bd, fg=fg, size=(768, 256))

    for i in range(1, 6):
        _make_nameplate(sdir / f"nameplate_mei{i}.png", f"梅{['一','二','三','四','五'][i-1]}", "MEIYUAN", bg=(156, 60, 44), border=(246, 224, 168), fg=(255, 255, 255), size=(512, 256))
        _make_nameplate(sdir / f"nameplate_lan{i}.png", f"兰园{i}栋", "LANYUAN", bg=(24, 94, 152), border=(240, 224, 172), fg=(255, 255, 255), size=(512, 256))

    # 5. clock_face.png: Bowen Building circular clock face (19.jpg)
    S = 512
    clk = Image.new("RGB", (S, S), (166, 72, 46))
    d = ImageDraw.Draw(clk)
    cx = cy = S // 2
    d.ellipse((16, 16, S - 16, S - 16), fill=(216, 218, 222), outline=(92, 54, 38), width=8)
    d.ellipse((34, 34, S - 34, S - 34), fill=(248, 246, 238), outline=(44, 52, 64), width=6)
    for m_i in range(60):
        ang = math.radians(m_i * 6 - 90)
        r_out = 202
        r_in = 174 if m_i % 5 == 0 else 190
        w_tick = 8 if m_i % 5 == 0 else 3
        d.line((cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in, cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out), fill=(28, 36, 48), width=w_tick)
    # 10:10 clock hands
    for ang_deg, length, width in ((-148, 125, 14), (-30, 168, 10)):
        ang = math.radians(ang_deg)
        d.line((cx - math.cos(ang) * 20, cy - math.sin(ang) * 20, cx + math.cos(ang) * length, cy + math.sin(ang) * length), fill=(24, 32, 44), width=width)
    d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=(180, 140, 50), outline=(24, 32, 44), width=3)
    clk.save(sdir / "clock_face.png", format="PNG", optimize=True)

    # 6. campus_wayfinding.png & real #0b4da2 traffic-blue bilingual campus road signs (图09, 20, 24)
    def _draw_road_box(dr, x0, y0, x1, y1, text, f_box, fill=(14, 114, 72)):
        dr.rounded_rectangle((x0, y0, x1, y1), radius=6, fill=fill, outline=(255, 255, 255), width=3)
        _draw_centered_text(dr, (x0 + 4, y0 + 2, x1 - 4, y1 - 2), text, f_box, (255, 255, 255))

    def _draw_traffic_sign_base(compass_label: str):
        tw, th = 1024, 640
        img = Image.new("RGB", (tw, th), (11, 77, 162))
        dr = ImageDraw.Draw(img)
        dr.rounded_rectangle((14, 14, tw - 14, th - 14), radius=24, outline=(255, 255, 255), width=10)
        # Top-left compass badge (e.g. "西▲", "北▲", "南▲")
        dr.text((54, 48), compass_label, font=_font(44, True), fill=(255, 255, 255))
        dr.polygon([(118, 50), (104, 82), (132, 82)], fill=(255, 255, 255))
        return img, dr

    # 6a. road_sign_yefeng.png (图09: 西▲, T-junction 翠榕路 <- | -> 紫荆路, stem 椰风路)
    img, dr = _draw_traffic_sign_base("西")
    # T-junction thick white arrows
    dr.rectangle((482, 238, 542, 600), fill=(255, 255, 255))  # vertical stem
    dr.rectangle((110, 238, 914, 298), fill=(255, 255, 255))  # horizontal bar
    dr.polygon([(52, 268), (126, 212), (126, 324)], fill=(255, 255, 255))   # left arrowhead
    dr.polygon([(972, 268), (898, 212), (898, 324)], fill=(255, 255, 255))  # right arrowhead
    # Road names
    dr.text((160, 134), "翠榕路", font=_font(46, True), fill=(255, 255, 255))
    dr.text((162, 190), "Cuirong Lu", font=_font(26, False), fill=(235, 245, 255))
    dr.text((640, 134), "紫荆路", font=_font(46, True), fill=(255, 255, 255))
    dr.text((642, 190), "Zijing Lu", font=_font(26, False), fill=(235, 245, 255))
    dr.text((312, 504), "椰风路", font=_font(40, True), fill=(255, 255, 255))
    dr.text((306, 554), "Yefeng Lu", font=_font(24, False), fill=(235, 245, 255))
    # Building boxes
    fb = _font(26, True)
    _draw_road_box(dr, 54, 342, 434, 404, "明德楼（一教）", fb)
    _draw_road_box(dr, 54, 418, 434, 480, "劳动教育实践基地", fb)
    _draw_road_box(dr, 588, 322, 964, 374, "博文楼（二教）· 敏学楼（实验楼）", _font(22, True))
    _draw_road_box(dr, 588, 386, 964, 438, "弘毅楼（六教）· 至善楼（三教）", _font(22, True))
    _draw_road_box(dr, 588, 450, 964, 502, "图书馆  LIBRARY", fb)
    img.save(sdir / "road_sign_yefeng.png", format="PNG", optimize=True)

    # 6b. road_sign_dangui.png (图20: 北▲, Cross-junction 珠科大路 / 丹桂路 / 紫薇路)
    img, dr = _draw_traffic_sign_base("北")
    dr.rectangle((482, 114, 542, 600), fill=(255, 255, 255))  # vertical stem
    dr.polygon([(512, 48), (458, 124), (566, 124)], fill=(255, 255, 255))   # top arrowhead
    dr.rectangle((110, 348, 914, 404), fill=(255, 255, 255))  # horizontal bar
    dr.polygon([(52, 376), (124, 326), (124, 426)], fill=(255, 255, 255))   # left arrowhead
    dr.polygon([(972, 376), (900, 326), (900, 426)], fill=(255, 255, 255))  # right arrowhead
    dr.text((570, 56), "珠科大路 Zhuke Dalu", font=_font(32, True), fill=(255, 255, 255))
    dr.text((132, 266), "丹桂路", font=_font(40, True), fill=(255, 255, 255))
    dr.text((132, 310), "Dangui Lu", font=_font(24, False), fill=(235, 245, 255))
    dr.text((684, 266), "紫薇路", font=_font(40, True), fill=(255, 255, 255))
    dr.text((684, 310), "Ziwei Lu", font=_font(24, False), fill=(235, 245, 255))
    _draw_road_box(dr, 568, 108, 964, 162, "博文楼（二教）· 明德楼（一教）", _font(22, True))
    _draw_road_box(dr, 568, 174, 964, 228, "至善楼（三教）· 图书馆", _font(24, True))
    _draw_road_box(dr, 54, 434, 444, 492, "膳香园 · 梅园 · 桂园", _font(26, True))
    _draw_road_box(dr, 578, 434, 964, 492, "正心楼（健康学院）", _font(24, True))
    _draw_road_box(dr, 578, 504, 964, 562, "格物楼（国学院）", _font(24, True))
    img.save(sdir / "road_sign_dangui.png", format="PNG", optimize=True)

    # 6c. road_sign_cuirong.png (图24: 南▲, Cross-junction 珠科大路 / 翠榕路)
    img, dr = _draw_traffic_sign_base("南")
    dr.rectangle((482, 114, 542, 600), fill=(255, 255, 255))
    dr.polygon([(512, 48), (458, 124), (566, 124)], fill=(255, 255, 255))
    dr.rectangle((110, 348, 914, 404), fill=(255, 255, 255))
    dr.polygon([(52, 376), (124, 326), (124, 426)], fill=(255, 255, 255))
    dr.polygon([(972, 376), (900, 326), (900, 426)], fill=(255, 255, 255))
    dr.text((570, 56), "珠科大路 Zhuke Dalu", font=_font(32, True), fill=(255, 255, 255))
    dr.text((132, 266), "翠榕路", font=_font(40, True), fill=(255, 255, 255))
    dr.text((132, 310), "Cuirong Lu", font=_font(24, False), fill=(235, 245, 255))
    dr.text((666, 266), "翠榕路", font=_font(40, True), fill=(255, 255, 255))
    dr.text((666, 310), "Cuirong Lu", font=_font(24, False), fill=(235, 245, 255))
    _draw_road_box(dr, 568, 108, 964, 162, "教师公寓1-2栋 · 学术交流中心", _font(22, True))
    _draw_road_box(dr, 568, 174, 964, 228, "松园 · 桂园", _font(26, True))
    _draw_road_box(dr, 54, 434, 444, 492, "劳动教育实践基地 · 知味园", _font(22, True))
    _draw_road_box(dr, 578, 434, 964, 492, "明德楼（一教）· 至善楼（三教）", _font(22, True))
    img.save(sdir / "road_sign_cuirong.png", format="PNG", optimize=True)

    # Also update campus_wayfinding.png to authentic #0b4da2 traffic-blue style
    img.save(sdir / "campus_wayfinding.png", format="PNG", optimize=True)

    # 6d. Academic building 1:1 facade wall signs (图10-15, 17-19, 23)
    def _make_tile_bg(tw, th, base_rgb, mortar_rgb, step_x=64, step_y=32):
        bg = Image.new("RGB", (tw, th), base_rgb)
        dr = ImageDraw.Draw(bg)
        for yy in range(0, th, step_y):
            dr.line((0, yy, tw, yy), fill=mortar_rgb, width=1)
        for row, yy in enumerate(range(0, th, step_y)):
            off = (step_x // 2) if (row % 2 == 1) else 0
            for xx in range(off, tw, step_x):
                dr.line((xx, yy, xx, min(th, yy + step_y)), fill=mortar_rgb, width=1)
        return bg, dr

    # wall_sign_mingde.png (图17-19: Light cream ceramic tile end wall + 5-line crisp bold signage)
    img, dr = _make_tile_bg(1024, 512, (232, 226, 214), (208, 200, 188), step_x=72, step_y=36)
    lines_md = [
        ("明德楼", 112, True, 96),
        ("MINGDE BUILDING", 42, True, 198),
        ("（第一教学楼）", 52, True, 268),
        ("THE FIRST", 34, True, 340),
        ("TEACHING BUILDING", 34, True, 388),
    ]
    for txt, fsz, bld, yc in lines_md:
        f = _font(fsz, bld)
        _draw_centered_text(dr, (44, yc - fsz // 2 + 4, 984, yc + fsz // 2 + 12), txt, f, (92, 86, 78))
        _draw_centered_text(dr, (40, yc - fsz // 2, 980, yc + fsz // 2 + 8), txt, f, (252, 250, 246), stroke_width=2, stroke_fill=(110, 102, 94))
    img.save(sdir / "wall_sign_mingde.png", format="PNG", optimize=True)

    # wall_sign_bowen.png (图13-15: Terracotta red brick tower top + 2-column crisp white signage)
    img, dr = _make_tile_bg(1024, 384, (148, 68, 52), (124, 54, 42), step_x=64, step_y=28)
    # Left column: 博文楼 / BOWEN BUILDING
    for txt, fsz, yc in (("博文楼", 104, 134), ("BOWEN BUILDING", 36, 248)):
        f = _font(fsz, True)
        _draw_centered_text(dr, (28, yc - fsz // 2 + 4, 496, yc + fsz // 2 + 10), txt, f, (72, 28, 22))
        _draw_centered_text(dr, (24, yc - fsz // 2, 492, yc + fsz // 2 + 6), txt, f, (255, 252, 246), stroke_width=2, stroke_fill=(88, 36, 28))
    # Right column: (第二教学楼) / THE SECOND / TEACHING BUILDING
    for txt, fsz, yc in (("（第二教学楼）", 56, 120), ("THE SECOND", 34, 210), ("TEACHING BUILDING", 34, 266)):
        f = _font(fsz, True)
        _draw_centered_text(dr, (504, yc - fsz // 2 + 4, 1004, yc + fsz // 2 + 10), txt, f, (72, 28, 22))
        _draw_centered_text(dr, (500, yc - fsz // 2, 1000, yc + fsz // 2 + 6), txt, f, (255, 252, 246), stroke_width=2, stroke_fill=(88, 36, 28))
    img.save(sdir / "wall_sign_bowen.png", format="PNG", optimize=True)

    # wall_sign_zhishan.png (图10-12: Salmon-terracotta brick right stair wing + 5-line crisp white signage)
    img, dr = _make_tile_bg(1024, 512, (162, 82, 64), (138, 66, 52), step_x=64, step_y=28)
    lines_zs = [
        ("至善楼", 112, True, 96),
        ("ZHISHAN BUILDING", 40, True, 198),
        ("（第三教学楼）", 52, True, 268),
        ("THE THIRD", 34, True, 340),
        ("TEACHING BUILDING", 34, True, 388),
    ]
    for txt, fsz, bld, yc in lines_zs:
        f = _font(fsz, bld)
        _draw_centered_text(dr, (44, yc - fsz // 2 + 4, 984, yc + fsz // 2 + 12), txt, f, (78, 32, 24))
        _draw_centered_text(dr, (40, yc - fsz // 2, 980, yc + fsz // 2 + 8), txt, f, (255, 252, 246), stroke_width=2, stroke_fill=(96, 40, 30))
    img.save(sdir / "wall_sign_zhishan.png", format="PNG", optimize=True)

    # sign_foreign_lang.png (图10-11: Warm cream facade + burgundy-red 外国语学院)
    img, dr = _make_tile_bg(768, 256, (234, 226, 212), (212, 204, 190), step_x=64, step_y=32)
    _draw_centered_text(dr, (20, 26, 748, 152), "外国语学院", _font(88, True), (144, 26, 38), stroke_width=1, stroke_fill=(96, 16, 24))
    _draw_centered_text(dr, (20, 154, 748, 224), "SCHOOL OF FOREIGN LANGUAGES", _font(32, True), (144, 26, 38))
    img.save(sdir / "sign_foreign_lang.png", format="PNG", optimize=True)

    # wall_sign_songyuan3.png (图23: Soft dusty-pink brick stair tower + 松园 3 栋)
    img, dr = _make_tile_bg(512, 320, (186, 126, 118), (160, 104, 96), step_x=48, step_y=24)
    _draw_centered_text(dr, (16, 38, 496, 198), "松园 3 栋", _font(84, True), (246, 250, 255), stroke_width=3, stroke_fill=(38, 62, 104))
    _draw_centered_text(dr, (16, 200, 496, 274), "SONGYUAN RESIDENCE 3", _font(28, True), (244, 248, 255))
    img.save(sdir / "wall_sign_songyuan3.png", format="PNG", optimize=True)

    # campus_map_green.png (图01-02: Emerald-green campus map board at East Gate entrance)
    mw, mh = 1024, 640
    mp = Image.new("RGB", (mw, mh), (0, 146, 102))
    dr = ImageDraw.Draw(mp)
    dr.rectangle((14, 14, mw - 14, mh - 14), outline=(245, 252, 248), width=6)
    dr.rectangle((14, 14, mw - 14, 96), fill=(0, 112, 78))
    _draw_centered_text(dr, (20, 18, mw - 20, 92), "珠海科技学院校园导览图 · CAMPUS MAP", _font(38, True), (255, 255, 255))
    # Stylized campus map roads, lake & landmark dots
    dr.rounded_rectangle((46, 122, mw - 46, mh - 42), radius=14, fill=(232, 244, 236), outline=(255, 255, 255), width=4)
    dr.ellipse((420, 260, 620, 410), fill=(88, 172, 224), outline=(56, 134, 188), width=3)  # lotus lake
    dr.line((80, 480, 940, 480), fill=(242, 198, 72), width=16)   # Zhuke Avenue
    dr.line((260, 150, 260, 560), fill=(255, 255, 255), width=12) # Cuirong Lu
    dr.line((720, 150, 720, 560), fill=(255, 255, 255), width=12) # Zijing Lu
    dr.line((120, 240, 880, 240), fill=(255, 255, 255), width=10) # Dangui Lu
    for lx, ly, lb, col in (
        (850, 480, "东门广场", (210, 44, 44)),
        (520, 210, "图书馆", (196, 62, 42)),
        (260, 390, "明德楼", (28, 92, 168)),
        (430, 440, "博文楼", (28, 92, 168)),
        (660, 390, "至善楼", (28, 92, 168)),
        (190, 200, "梅园/松园", (0, 136, 92)),
        (780, 200, "国学院", (142, 72, 34)),
    ):
        dr.ellipse((lx - 10, ly - 10, lx + 10, ly + 10), fill=col, outline=(255, 255, 255), width=3)
        dr.text((lx + 14, ly - 14), lb, font=_font(22, True), fill=(24, 42, 38))
    mp.save(sdir / "campus_map_green.png", format="PNG", optimize=True)

    # 7. welcome_banner.png: 珠海科技学院 · 2026 级新生报到服务区
    w, h = 1536, 256
    bn = Image.new("RGB", (w, h), (18, 76, 152))
    arr = np.array(bn, dtype=np.float32)
    x_f = np.linspace(0.0, 1.0, w)[None, :, None]
    c_left = np.array([16.0, 74.0, 156.0])
    c_right = np.array([28.0, 118.0, 188.0])
    arr[:] = c_left * (1.0 - x_f) + c_right * x_f
    bn = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    d = ImageDraw.Draw(bn)
    d.rectangle((10, 10, w - 10, h - 10), outline=(244, 202, 88), width=8)
    d.rectangle((22, 22, w - 22, h - 22), outline=(255, 255, 255), width=2)
    _draw_centered_text(d, (0, 20, w, 168), "珠海科技学院 · 2026 级新生报到服务区", _font(64, True), (255, 255, 255), stroke_width=2, stroke_fill=(10, 42, 92))
    _draw_centered_text(d, (0, 162, w, 232), "WELCOME TO ZCST  ·  爱国  ·  勤奋  ·  和谐  ·  创新", _font(28, True), (248, 214, 106))
    bn.save(sdir / "welcome_banner.png", format="PNG", optimize=True)

    # 8. welcome_board.png: 迎新报到流程与校训展板
    w, h = 768, 1024
    bd = Image.new("RGB", (w, h), (246, 249, 255))
    d = ImageDraw.Draw(bd)
    d.rectangle((0, 0, w, 176), fill=(18, 76, 152))
    d.rectangle((0, 176, w, 190), fill=(224, 178, 62))
    _draw_centered_text(d, (0, 16, w, 110), "2026 级新生报到指南", _font(54, True), (255, 255, 255))
    _draw_centered_text(d, (0, 112, w, 168), "珠海科技学院迎新服务站", _font(30, False), (242, 214, 128))

    steps = [
        ("01  入校核验", "携带录取通知书与身份证，由东门迎新通道入校。"),
        ("02  地球仪打卡", "前往东门地球仪广场，向「珠小科」核对报到材料。"),
        ("03  服务区报到", "在迎新报到服务区领取校园一卡通及院系资料袋。"),
        ("04  宿舍入住", "前往梅园 / 兰园宿管站领取钥匙，开启大学生活。"),
    ]
    for idx_s, (st_title, st_desc) in enumerate(steps):
        y0 = 225 + idx_s * 145
        d.rounded_rectangle((40, y0, w - 40, y0 + 122), radius=16, fill=(255, 255, 255), outline=(186, 206, 234), width=3)
        d.rounded_rectangle((56, y0 + 16, 254, y0 + 58), radius=8, fill=(20, 92, 172))
        _draw_centered_text(d, (56, y0 + 16, 254, y0 + 58), st_title, _font(26, True), (255, 255, 255))
        d.text((58, y0 + 72), st_desc, font=_font(24, False), fill=(36, 48, 68))

    # Motto footer box
    d.rounded_rectangle((40, 820, w - 40, 980), radius=18, fill=(18, 76, 152), outline=(228, 182, 64), width=5)
    _draw_centered_text(d, (40, 832, w - 40, 892), "珠海科技学院校训", _font(28, False), (244, 212, 116))
    _draw_centered_text(d, (40, 892, w - 40, 968), "爱国 · 勤奋 · 和谐 · 创新", _font(48, True), (255, 255, 255))
    bd.save(sdir / "welcome_board.png", format="PNG", optimize=True)

    # 9. bus_stop_board.png: 珠科智慧校园巴士站点牌
    w, h = 1024, 640
    bs = Image.new("RGB", (w, h), (244, 248, 253))
    d = ImageDraw.Draw(bs)
    d.rectangle((0, 0, w, 136), fill=(18, 56, 112))
    d.rectangle((0, 136, w, 148), fill=(16, 168, 132))
    _draw_centered_text(d, (0, 14, w, 82), "珠科智慧校园巴士 · 校内环线站", _font(48, True), (255, 255, 255))
    _draw_centered_text(d, (0, 82, w, 128), "ZCST SMART CAMPUS SHUTTLE  ·  1 元扫码乘车", _font(24, False), (186, 236, 224))

    d.rounded_rectangle((36, 174, w - 36, 474), radius=18, fill=(255, 255, 255), outline=(196, 212, 232), width=3)
    _draw_centered_text(d, (52, 186, w - 52, 234), "主环线停靠站点（双向循环 · 约 8–12 分钟/班）", _font(28, True), (22, 62, 118))
    # Route line + 6 station nodes
    line_y = 320
    d.line((96, line_y, w - 96, line_y), fill=(16, 168, 132), width=10)
    stops = ["东门广场", "明德/博文楼", "图书馆", "知味园(一饭)", "膳香园(新饭)", "五环体育馆"]
    for idx_st, st_name in enumerate(stops):
        sx = int(112 + idx_st * ((w - 224) / 5.0))
        d.ellipse((sx - 18, line_y - 18, sx + 18, line_y + 18), fill=(255, 255, 255), outline=(18, 86, 168), width=6)
        d.ellipse((sx - 7, line_y - 7, sx + 7, line_y + 7), fill=(16, 168, 132))
        _draw_centered_text(d, (sx - 76, line_y + 30, sx + 76, line_y + 92), st_name, _font(24, True), (32, 44, 64))
        _draw_centered_text(d, (sx - 30, line_y - 54, sx + 30, line_y - 24), f"0{idx_st + 1}", _font(22, True), (18, 86, 168))

    d.rounded_rectangle((36, 498, w - 36, 606), radius=14, fill=(22, 62, 118))
    _draw_centered_text(d, (48, 508, w - 48, 554), "微信搜索关注「同路行」公众号  ·  实时查看校巴位置", _font(28, True), (255, 255, 255))
    _draw_centered_text(d, (48, 554, w - 48, 598), "运营时间 07:20 – 22:10  |  招手即停 / 站点候车", _font(24, False), (206, 232, 255))
    bs.save(sdir / "bus_stop_board.png", format="PNG", optimize=True)

    # 10. Canteen & Campus Shop Lightbox Signage (26.jpg 膳香园 & 27.jpg 知味园)
    # 10a. 膳香园 (新饭 1306711848)
    _make_nameplate(sdir / "canteen_shanxiangyuan.png", "膳 香 园", "SHANXIANGYUAN · 珠海科技学院", bg=(156, 48, 36), border=(244, 224, 186), fg=(255, 250, 240), size=(1024, 320))
    # 10b. 知味园 · 第一饭堂 (170640776)
    _make_nameplate(sdir / "canteen_zhiweiyuan.png", "知 味 园 · 第一饭堂", "ZHIWEIYUAN CANTEEN 1", bg=(118, 66, 42), border=(238, 212, 168), fg=(255, 248, 236), size=(1024, 320))
    # 10c. 益百家超市 & 爆蔗甘蔗茶 (膳香园外侧商铺)
    _make_nameplate(sdir / "shop_yibaijia.png", "益百家超市", "YIBAIJIA SUPERMARKET", bg=(24, 96, 168), border=(255, 255, 255), fg=(255, 255, 255), size=(768, 256))
    _make_nameplate(sdir / "shop_baozhe.png", "爆蔗 · 甘蔗茶", "FRESH SUGARCANE TEA", bg=(28, 128, 72), border=(248, 226, 118), fg=(255, 252, 238), size=(768, 256))
    # 10d. 塔斯汀 / 一点点 / 盛客超市 (知味园左侧红底门头商铺, 27.jpg)
    _make_nameplate(sdir / "shop_tastien.png", "塔斯汀 · 中国汉堡", "TASTIEN CHINESE BURGER", bg=(192, 32, 36), border=(248, 220, 140), fg=(255, 255, 255), size=(768, 256))
    _make_nameplate(sdir / "shop_alittle.png", "一 点 点  alittle tea", "鲜奶 · 奶茶 · 果茶", bg=(196, 36, 40), border=(255, 255, 255), fg=(255, 255, 255), size=(768, 256))
    _make_nameplate(sdir / "shop_shengke.png", "盛 客 超 市", "SHENGKE CAMPUS MART", bg=(186, 28, 34), border=(250, 216, 120), fg=(255, 255, 255), size=(768, 256))

    # 10e. McDonald's 麦当劳校园店 (27.jpg: 黑底白字 + 右侧黄色大 M 拱门)
    mw, mh = 1024, 320
    mc = Image.new("RGB", (mw, mh), (22, 24, 28))
    md = ImageDraw.Draw(mc)
    md.rectangle((0, mh - 12, mw, mh), fill=(255, 198, 28))
    # White "McDonald's" text on left-center
    _draw_centered_text(md, (40, 56, 700, 228), "McDonald's", _font(96, True), (255, 255, 255))
    _draw_centered_text(md, (40, 218, 700, 286), "McCafé  ·  麦当劳校园店", _font(32, True), (236, 236, 236))
    # Classic Yellow Golden Arches "M" on the right
    arch_x, arch_y = 830, 165
    for dx in (-44, 44):
        md.arc((arch_x + dx - 44, arch_y - 96, arch_x + dx + 44, arch_y + 110), start=180, end=360, fill=(255, 200, 22), width=20)
    md.rectangle((arch_x - 88, arch_y + 6, arch_x - 68, arch_y + 72), fill=(255, 200, 22))
    md.rectangle((arch_x - 10, arch_y + 6, arch_x + 10, arch_y + 72), fill=(255, 200, 22))
    md.rectangle((arch_x + 68, arch_y + 6, arch_x + 88, arch_y + 72), fill=(255, 200, 22))
    mc.save(sdir / "shop_mcdonalds.png", format="PNG", optimize=True)

    # 11. sign_hongyi_building.png: 弘毅楼 HONGYI BUILDING + 校徽 (东北侧红砖墙角立体大字)
    hw, hh = 1024, 384
    hy = Image.new("RGB", (hw, hh), (148, 72, 54))
    hd = ImageDraw.Draw(hy)
    # Subtle brick mortar lines
    for y_row in range(0, hh, 24):
        hd.line((0, y_row, hw, y_row), fill=(134, 64, 48), width=2)
    # Circular white-and-red school emblem on left
    cx, cy, r = 185, 192, 118
    hd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(250, 248, 245), outline=(176, 36, 42), width=10)
    hd.ellipse((cx - 82, cy - 82, cx + 82, cy + 82), fill=(176, 36, 42))
    hd.ellipse((cx - 46, cy - 46, cx + 46, cy + 46), fill=(250, 248, 245))
    _draw_centered_text(hd, (330, 62, 980, 232), "弘毅楼", _font(118, True), (255, 252, 248), stroke_width=3, stroke_fill=(96, 42, 32))
    _draw_centered_text(hd, (330, 228, 980, 316), "HONGYI BUILDING", _font(46, True), (252, 246, 240))
    hy.save(sdir / "sign_hongyi_building.png", format="PNG", optimize=True)


if __name__ == "__main__":
    main()
