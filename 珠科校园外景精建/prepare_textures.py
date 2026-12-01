from collections import deque
from pathlib import Path
import io
import math
import random
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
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

    files = sorted(p.relative_to(TEX) for p in TEX.rglob("*") if p.is_file() and "_atlas_" not in p.name)
    total_kb = sum((TEX / f).stat().st_size for f in files) / 1024
    print(f"Prepared {len(files)} active texture files ({total_kb:.1f} KB total) under {TEX}")


if __name__ == "__main__":
    main()
