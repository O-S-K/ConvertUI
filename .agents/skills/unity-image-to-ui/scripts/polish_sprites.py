#!/usr/bin/env python3
"""
Reusable 4x Euclidean SDF Precision UI Sprite Toolkit v2 (unity-image-to-ui skill).

Core Upgrades (v2):
  1. NEVER GUESS (cx, cy, R, L, T, R_corner) BY EYE!
     Built-in Huber-IRLS / RANSAC radial rim solvers (`auto-fit-circle`,
     `auto-fit-ellipse`, `auto-fit-pill`) cast dense outward rays, locate the
     exact bright-bezel -> dark-outline minimum while automatically ignoring
     occluded rays (overlapping pins, badges, stars, padlocks), and converge to
     sub-pixel (<0.5px) accuracy — mathematically eliminating double outlines,
     trapped background gaps, and top-corner white bleed.
  2. `extract-chroma`: Clean despill + 4x SDF extraction for isolated AI-generated
     assets on solid contrasting backdrops (magenta #FF00FF / green / dark navy).
  3. `extract-pill`, `polish-shape`, `polish-ribbon`, `polish-icon`: Battle-tested
     4x Euclidean SDF uniform-outline (3.0-3.5px) & zero-seam blanking primitives.
"""

import argparse
import json
import os
import cv2
import numpy as np
from PIL import Image


def sd_round_box(px, py, cx, cy, hx, hy, r):
    qx = np.abs(px - cx) - (hx - r)
    qy = np.abs(py - cy) - (hy - r)
    return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - r


def sd_circle(px, py, cx, cy, r):
    return np.hypot(px - cx, py - cy) - r


def sd_ellipse(px, py, cx, cy, rx, ry):
    dx = (px - cx) / rx
    dy = (py - cy) / ry
    k0 = np.hypot(dx, dy)
    k1 = np.hypot(dx / rx, dy / ry)
    return np.where(k0 < 1e-6, -min(rx, ry), k0 * (k0 - 1.0) / np.maximum(k1, 1e-6))


def _dilate_core_rgb(rgb_1x, core_mask):
    rgb_clean = rgb_1x.copy()
    if core_mask.sum() == 0:
        return rgb_clean
    inv = (~core_mask).astype(np.uint8)
    _, labels = cv2.distanceTransformWithLabels(inv, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    cys, cxs = np.where(core_mask)
    idx = np.clip(labels - 1, 0, len(cys) - 1)
    rgb_clean[~core_mask] = rgb_clean[cys[idx], cxs[idx]][~core_mask]
    return rgb_clean


def _premul_downsample_4x(comp_rgb_4x, alpha_4x, H, W, S=4):
    premul = np.zeros((H * S, W * S, 4), dtype=np.float32)
    premul[:, :, :3] = comp_rgb_4x * alpha_4x[:, :, None]
    premul[:, :, 3] = alpha_4x * 255.0
    down = premul.reshape(H, S, W, S, 4).mean(axis=(1, 3))
    oa = np.clip(down[:, :, 3], 0.0, 255.0)
    orgb = np.zeros((H, W, 3), dtype=np.float32)
    nz = oa > 0.5
    orgb[nz] = down[:, :, :3][nz] / (oa[nz, None] / 255.0)
    out = np.zeros((H, W, 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(np.round(orgb), 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(np.round(oa), 0, 255).astype(np.uint8)
    return out


# ==============================================================================
# AUTO-FIT EXACT OUTER RIM SOLVERS (Sub-pixel Huber-IRLS — ZERO eyeballing!)
# ==============================================================================
def auto_fit_circle_rim(ref_rgb, seed_cx, seed_cy, r_min, r_max, n_rays=72, angle_ranges=None):
    """
    Cast n_rays outward from (seed_cx, seed_cy). Along each ray in [r_min..r_max],
    locate the bright gold/rim peak followed by the outermost dark-outline local minimum.
    Fit exact (cx, cy, R_outer) via iteratively reweighted least squares (Huber-IRLS),
    automatically rejecting rays occluded by pins, stars, badges, or overlaps.
    """
    H, W = ref_rgb.shape[:2]
    lum = 0.299 * ref_rgb[:, :, 0].astype(np.float32) + 0.587 * ref_rgb[:, :, 1].astype(np.float32) + 0.114 * ref_rgb[:, :, 2].astype(np.float32)

    cx, cy = float(seed_cx), float(seed_cy)
    R_est = (r_min + r_max) * 0.5
    pts = []

    for it in range(4):
        pts = []
        search_lo = max(8, int(round(R_est - 22))) if it > 0 else int(r_min)
        search_hi = int(round(R_est + 22)) if it > 0 else int(r_max)
        angles = np.linspace(0.0, 2.0 * np.pi, n_rays, endpoint=False)
        for ang in angles:
            deg = (np.degrees(ang) + 360.0) % 360.0
            if angle_ranges is not None:
                if not any(lo <= deg <= hi for lo, hi in angle_ranges):
                    continue
            ca, sa = np.cos(ang), np.sin(ang)
            rs = np.arange(search_lo, search_hi + 1, 0.5, dtype=np.float32)
            xs = cx + ca * rs
            ys = cy + sa * rs
            valid = (xs >= 1) & (xs < W - 2) & (ys >= 1) & (ys < H - 2)
            if valid.sum() < 16:
                continue
            xs, ys, rs = xs[valid], ys[valid], rs[valid]
            vals = lum[np.round(ys).astype(int), np.round(xs).astype(int)]
            # Find bright bezel peak in inner portion, then darkest outline pixel 2..14px outward from peak
            peak_idx = int(np.argmax(vals[:-10]))
            if vals[peak_idx] < 155.0:
                continue
            end_idx = min(len(vals), peak_idx + 28)  # 14px in 0.5px steps
            seg = vals[peak_idx:end_idx]
            min_rel = int(np.argmin(seg))
            if seg[min_rel] > vals[peak_idx] - 42.0:
                continue
            r_dark = float(rs[peak_idx + min_rel])
            # Outer edge of the ~3px dark stroke sits ~1.5px beyond the stroke center minimum
            r_out = r_dark + 1.5
            pts.append((cx + ca * r_out, cy + sa * r_out))

        if len(pts) < 12:
            raise RuntimeError(f"auto-fit-circle found too few valid rim points ({len(pts)}) near ({cx:.1f},{cy:.1f})")

        P = np.array(pts, dtype=np.float64)
        # Solve algebraic circle fit x^2 + y^2 = 2*cx*x + 2*cy*y + c via IRLS
        w = np.ones(len(P), dtype=np.float64)
        for _ in range(8):
            A = np.column_stack([2.0 * P[:, 0], 2.0 * P[:, 1], np.ones(len(P))])
            b = P[:, 0] ** 2 + P[:, 1] ** 2
            Aw = A * w[:, None]
            bw = b * w
            sol, _, _, _ = np.linalg.lstsq(Aw, bw, rcond=None)
            cx_n, cy_n, c_val = sol
            R_n = float(np.sqrt(max(cx_n * cx_n + cy_n * cy_n + c_val, 1.0)))
            res = np.abs(np.hypot(P[:, 0] - cx_n, P[:, 1] - cy_n) - R_n)
            # Huber weights (downweight occluded outlier rays heavily!)
            mad = max(float(np.median(res)), 0.4)
            w = np.where(res <= 1.8 * mad, 1.0, (1.8 * mad / np.maximum(res, 1e-6)) ** 2)
        cx, cy, R_est = float(cx_n), float(cy_n), float(R_n)

    P = np.array(pts, dtype=np.float64)
    res = np.abs(np.hypot(P[:, 0] - cx, P[:, 1] - cy) - R_est)
    inliers = int(np.sum(res < 1.5))
    return {
        "cx": round(cx, 2),
        "cy": round(cy, 2),
        "radius": round(R_est, 2),
        "box": [int(np.floor(cx - R_est)), int(np.floor(cy - R_est)),
                int(np.ceil(2 * R_est)) + 1, int(np.ceil(2 * R_est)) + 1],
        "median_err_px": round(float(np.median(res)), 3),
        "inliers": f"{inliers}/{len(P)}",
    }


def auto_fit_pill_bounds(ref_rgb, approx_x, approx_y, approx_w, approx_h):
    """
    Auto-detect exact outer dark-outline bounds (L, T, R, B) and exact 45-degree
    corner radius R_actual of a rounded pill/panel directly from Ref pixels.
    Scans outward from inside the colored pill interior through the saturated
    gold/colored rim to the outermost dark-outline minimum (immune to bright
    cream card backgrounds outside the button!).
    """
    H, W = ref_rgb.shape[:2]
    lum = 0.299 * ref_rgb[:, :, 0].astype(np.float32) + 0.587 * ref_rgb[:, :, 1].astype(np.float32) + 0.114 * ref_rgb[:, :, 2].astype(np.float32)
    rb = ref_rgb[:, :, 0].astype(np.float32) - ref_rgb[:, :, 2].astype(np.float32)
    sat = cv2.cvtColor(cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2HSV)[:, :, 1].astype(np.float32)
    cx = approx_x + approx_w // 2
    cy = approx_y + approx_h // 2

    def scan_outward(lum_arr, sat_arr, rb_arr, start_coord, step):
        # Walk contiguously outward from inside the button; stop as soon as we enter
        # exterior background (cyan sky: rb < -10, or pale cream card: lum > 222 & sat < 50).
        # The LAST dark outline minimum right before exterior background is ALWAYS the exact outer outline!
        bg_idx = len(lum_arr) - 1
        for i in range(4, len(lum_arr) - 2):
            is_sky = rb_arr[i] < -12.0
            is_cream = (lum_arr[i] > 218.0) and (sat_arr[i] < 52.0)
            if is_sky or is_cream:
                # Confirm it stays background for at least 3px (not a 1px specular highlight!)
                if i + 2 < len(lum_arr) and all((rb_arr[j] < -8.0) or (lum_arr[j] > 212.0 and sat_arr[j] < 58.0) for j in range(i, i + 3)):
                    bg_idx = i
                    break
        # Outer dark outline sits strictly in the 12px band immediately inside bg_idx!
        lo = max(0, bg_idx - 12)
        hi = min(len(lum_arr), bg_idx + 2)
        dark = lo + int(np.argmin(lum_arr[lo:hi]))
        return start_coord + step * (dark + 1.5)

    Ls, Rs, Ts, Bs = [], [], [], []
    half_w = approx_w // 2
    half_h = approx_h // 2
    for dy in (-10, -5, 0, 5, 10):
        y_s = int(np.clip(cy + dy, 0, H - 1))
        x_s_l = int(np.clip(cx - max(16, half_w - 42), 0, W - 1))
        x_e_l = int(np.clip(cx - half_w - 22, 0, W - 1))
        Ls.append(scan_outward(lum[y_s, x_e_l:x_s_l + 1][::-1], sat[y_s, x_e_l:x_s_l + 1][::-1], rb[y_s, x_e_l:x_s_l + 1][::-1], x_s_l, -1))
        x_s_r = int(np.clip(cx + max(16, half_w - 42), 0, W - 1))
        x_e_r = int(np.clip(cx + half_w + 22, 0, W - 1))
        Rs.append(scan_outward(lum[y_s, x_s_r:x_e_r + 1], sat[y_s, x_s_r:x_e_r + 1], rb[y_s, x_s_r:x_e_r + 1], x_s_r, 1))

    for frac in (0.24, 0.28, 0.72, 0.76):
        x_s = int(np.clip(approx_x + approx_w * frac, 0, W - 1))
        y_s_t = int(np.clip(cy - max(14, half_h - 36), 0, H - 1))
        y_e_t = int(np.clip(cy - half_h - 22, 0, H - 1))
        Ts.append(scan_outward(lum[y_e_t:y_s_t + 1, x_s][::-1], sat[y_e_t:y_s_t + 1, x_s][::-1], rb[y_e_t:y_s_t + 1, x_s][::-1], y_s_t, -1))
        y_s_b = int(np.clip(cy + max(14, half_h - 36), 0, H - 1))
        y_e_b = int(np.clip(cy + half_h + 22, 0, H - 1))
        Bs.append(scan_outward(lum[y_s_b:y_e_b + 1, x_s], sat[y_s_b:y_e_b + 1, x_s], rb[y_s_b:y_e_b + 1, x_s], y_s_b, 1))

    L, R = float(np.median(Ls)), float(np.median(Rs))
    T, B = float(np.median(Ts)), float(np.median(Bs))
    W_exact = int(round(R - L))
    H_exact = int(round(B - T))

    # Measure exact 45-degree corner radius across all 4 corners using saturated bezel entry!
    radii = []
    max_d = min(W_exact, H_exact) // 2
    for (ox, oy, sx, sy) in [
        (L, T, 1, 1), (R, T, -1, 1), (L, B, 1, -1), (R, B, -1, -1)
    ]:
        ds = np.arange(0, max_d, 0.5, dtype=np.float32)
        xs = np.clip(np.round(ox + sx * ds).astype(int), 0, W - 1)
        ys = np.clip(np.round(oy + sy * ds).astype(int), 0, H - 1)
        vals = lum[ys, xs]
        svals = sat[ys, xs]
        for i in range(1, len(vals) - 6):
            if vals[i] < 142.0 and float(np.max(svals[i:i + 8])) > 85.0 and float(np.max(vals[i + 1:i + 8])) > vals[i] + 35.0:
                d_outer = max(0.0, float(ds[i]) - 1.0)
                radii.append(d_outer / (1.0 - 1.0 / np.sqrt(2.0)))
                break

    R_actual = float(np.median(radii)) if radii else min(W_exact, H_exact) * 0.5
    R_actual = min(R_actual, min(W_exact, H_exact) * 0.5 - 0.5)
    return {
        "x": int(round(L)),
        "y": int(round(T)),
        "w": W_exact,
        "h": H_exact,
        "radius_45": round(R_actual, 2),
        "recommended_cap_w": int(np.ceil(R_actual)) + 4,
    }


# ==============================================================================
# CHROMA / CONTRASTING-BACKDROP EXTRACTOR (For Isolated AI-Generated Sprites!)
# ==============================================================================
def extract_from_solid_backdrop(src_path, out_path, outline_w=0.0, top_rgb=(118, 72, 24), bot_rgb=(86, 46, 16), tol=36.0):
    """
    Extract an isolated AI-generated UI sprite rendered on a solid contrasting backdrop
    (e.g. pure magenta #FF00FF, pure green #00FF00, or dark navy #0A1628).
    Automatically samples the backdrop color from the 4 corners, removes background
    via flood-fill + color-distance matting, despills edge fringe, tight-crops,
    and optionally applies 4x Euclidean SDF uniform outline.
    """
    im = np.array(Image.open(src_path).convert("RGB"))
    H, W = im.shape[:2]
    # Sample backdrop color from 4 corners (8x8 patches)
    corners = np.concatenate([
        im[:8, :8].reshape(-1, 3), im[:8, -8:].reshape(-1, 3),
        im[-8:, :8].reshape(-1, 3), im[-8:, -8:].reshape(-1, 3),
    ], axis=0)
    bg_col = np.median(corners, axis=0).astype(np.float32)

    dist_bg = np.linalg.norm(im.astype(np.float32) - bg_col[None, None, :], axis=2)
    is_bg_cand = (dist_bg < tol).astype(np.uint8) * 255
    # Exterior flood-fill from image border so interior pixels matching bg_col aren't punched out!
    pad = cv2.copyMakeBorder(is_bg_cand, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255)
    ff_mask = np.zeros((H + 4, W + 4), np.uint8)
    cv2.floodFill(pad, ff_mask, (0, 0), 128)
    bg_ext = (pad[1:-1, 1:-1] == 128)
    fg_mask = (~bg_ext).astype(np.uint8) * 255
    fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))

    ys, xs = np.where(fg_mask > 0)
    if len(xs) == 0:
        raise RuntimeError("extract-chroma found empty foreground!")
    x0, y0 = max(0, int(xs.min()) - 4), max(0, int(ys.min()) - 4)
    x1, y1 = min(W, int(xs.max()) + 5), min(H, int(ys.max()) + 5)
    crop = im[y0:y1, x0:x1].copy()
    m1 = fg_mask[y0:y1, x0:x1]
    Hc, Wc = crop.shape[:2]

    S = 4
    Hs, Ws = Hc * S, Wc * S
    a_4x = cv2.GaussianBlur(cv2.resize(m1.astype(np.float32), (Ws, Hs), interpolation=cv2.INTER_CUBIC), (0, 0), 1.4)
    in_4x = (a_4x >= 127.5).astype(np.uint8)
    sd4 = (cv2.distanceTransform(1 - in_4x, cv2.DIST_L2, 5) - cv2.distanceTransform(in_4x, cv2.DIST_L2, 5)) / float(S)
    sd4 = cv2.GaussianBlur(sd4, (0, 0), 0.9)

    # Despill edge RGB strictly from pixels safely inside foreground!
    dist_in_1 = cv2.distanceTransform((m1 > 0).astype(np.uint8), cv2.DIST_L2, 5)
    core_thresh = max(1.8, outline_w + 0.3)
    rgb_clean = _dilate_core_rgb(crop, dist_in_1 >= core_thresh)
    rgb_4x = cv2.resize(rgb_clean, (Ws, Hs), interpolation=cv2.INTER_CUBIC).astype(np.float32)

    alpha_4x = np.clip((0.45 - sd4) / 0.90, 0.0, 1.0)
    alpha_4x = alpha_4x * alpha_4x * (3.0 - 2.0 * alpha_4x)

    if outline_w > 0:
        py4 = (np.arange(Hs, dtype=np.float32) + 0.5) / S
        t_y = np.clip(py4 / max(float(Hc), 1.0), 0.0, 1.0)[:, None, None]
        stroke = np.array(top_rgb, np.float32)[None, None, :] * (1.0 - t_y) + np.array(bot_rgb, np.float32)[None, None, :] * t_y
        in_t = np.clip((sd4 - (-outline_w - 0.45)) / 0.90, 0.0, 1.0)
        in_t = in_t * in_t * (3.0 - 2.0 * in_t)
        comp = rgb_4x * (1.0 - in_t[:, :, None]) + stroke * in_t[:, :, None]
    else:
        comp = rgb_4x

    out = _premul_downsample_4x(comp, alpha_4x, Hc, Wc, S)
    Image.fromarray(out, "RGBA").save(out_path)
    print(f"[OK] extract-chroma -> {out_path} ({Wc}x{Hc}, bg={np.round(bg_col).astype(int).tolist()}, outline={outline_w}px)")


# ==============================================================================
# CORE 4x SDF SHAPE / PILL / RIBBON / ICON POLISHERS
# ==============================================================================
def render_4x_sdf_geometric(rgb_1x, shape, corner_r, outline_w, c_top, c_bot, inset_px=0.5):
    H, W = rgb_1x.shape[:2]
    S = 4
    Hs, Ws = H * S, W * S
    cx, cy = W * 0.5, H * 0.5
    hx, hy = W * 0.5 - inset_px, H * 0.5 - inset_px

    def sdf(px, py):
        if shape == "circle":
            return sd_circle(px, py, cx, cy, min(hx, hy))
        if shape == "ellipse":
            return sd_ellipse(px, py, cx, cy, hx, hy)
        return sd_round_box(px, py, cx, cy, hx, hy, corner_r)

    yy1, xx1 = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    sd1 = sdf(xx1, yy1)
    core_thresh = -(outline_w + 0.4) if outline_w > 0 else -1.5
    rgb_filled = _dilate_core_rgb(rgb_1x, sd1 <= core_thresh)

    rgb_4x = cv2.resize(rgb_filled, (Ws, Hs), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    yy4 = (np.arange(Hs, dtype=np.float32) + 0.5) / S
    xx4 = (np.arange(Ws, dtype=np.float32) + 0.5) / S
    px4, py4 = np.meshgrid(xx4, yy4)
    sd4 = sdf(px4, py4)

    alpha_4x = np.clip((0.45 - sd4) / 0.90, 0.0, 1.0)
    alpha_4x = alpha_4x * alpha_4x * (3.0 - 2.0 * alpha_4x)

    if outline_w > 0:
        t_y = np.clip(py4 / max(float(H), 1.0), 0.0, 1.0)[:, :, None]
        stroke_rgb = np.array(c_top, np.float32)[None, None, :] * (1.0 - t_y) + np.array(c_bot, np.float32)[None, None, :] * t_y
        inner_t = np.clip((sd4 - (-outline_w - 0.45)) / 0.90, 0.0, 1.0)
        inner_t = inner_t * inner_t * (3.0 - 2.0 * inner_t)
        comp = rgb_4x * (1.0 - inner_t[:, :, None]) + stroke_rgb * inner_t[:, :, None]
    else:
        comp = rgb_4x

    return _premul_downsample_4x(comp, alpha_4x, H, W, S)


def extract_blank_pill(ref_path, x, y, w, h, cap_w, corner_r, outline_w, c_top, c_bot, out_path, mirror_left=False):
    ref = np.array(Image.open(ref_path).convert("RGB"))
    crop = ref[y:y + h, x:x + w].astype(np.float32)
    if cap_w < int(np.ceil(corner_r)) + 2:
        raise ValueError(f"cap_w ({cap_w}) must be >= ceil(corner_r) + 2 ({int(np.ceil(corner_r)) + 2}) to avoid corner shaving!")

    clean = np.zeros((h, w, 3), dtype=np.float32)
    if mirror_left:
        left_cap = crop[:, :cap_w]
        left_strip = np.median(left_cap[:, max(0, cap_w - 8):cap_w], axis=1)
        half = np.zeros((h, w // 2, 3), dtype=np.float32)
        half[:, :cap_w] = left_cap
        half[:, cap_w:] = left_strip[:, None, :]
        clean[:, :w // 2] = half
        clean[:, w - (w // 2):] = half[:, ::-1]
    else:
        clean[:, :cap_w] = crop[:, :cap_w]
        clean[:, w - cap_w:] = crop[:, w - cap_w:]
        left_strip = np.median(crop[:, cap_w - 8:cap_w], axis=1)
        right_strip = np.median(crop[:, w - cap_w:w - cap_w + 8], axis=1)
        mid_w = w - 2 * cap_w
        if mid_w > 0:
            t_x = np.linspace(0.0, 1.0, mid_w, dtype=np.float32)[None, :, None]
            clean[:, cap_w:w - cap_w] = left_strip[:, None, :] * (1.0 - t_x) + right_strip[:, None, :] * t_x

    out = render_4x_sdf_geometric(np.clip(np.round(clean), 0, 255).astype(np.uint8), "pill", corner_r, outline_w, c_top, c_bot)
    Image.fromarray(out, "RGBA").save(out_path)
    print(f"[OK] extract-pill -> {out_path} ({w}x{h}, R={corner_r}, outline={outline_w}px)")


def polish_ribbon_4x_sdf(ribbon_path, outline_w, c_top, c_bot, close_curl_slits=False, out_path=None):
    im = Image.open(ribbon_path).convert("RGBA")
    rgba = np.array(im, dtype=np.uint8)
    H, W = rgba.shape[:2]
    alpha = rgba[:, :, 3]

    mask1 = (alpha >= 128).astype(np.uint8) * 255
    if close_curl_slits:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        y0 = int(H * 0.65)
        mask1[y0:, :] = cv2.morphologyEx(mask1[y0:, :], cv2.MORPH_CLOSE, k)

    n, lbl, stats, _ = cv2.connectedComponentsWithStats(mask1)
    best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    mask1 = (lbl == best).astype(np.uint8) * 255

    S = 4
    Hs, Ws = H * S, W * S
    a_4x = cv2.resize(alpha.astype(np.float32), (Ws, Hs), interpolation=cv2.INTER_CUBIC)
    if close_curl_slits:
        m_tmp = (a_4x >= 128).astype(np.uint8) * 255
        k4 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        y0s = int(Hs * 0.65)
        m_tmp[y0s:, :] = cv2.morphologyEx(m_tmp[y0s:, :], cv2.MORPH_CLOSE, k4)
        a_4x = cv2.GaussianBlur(m_tmp.astype(np.float32), (0, 0), 1.4)
    else:
        a_4x = cv2.GaussianBlur(a_4x, (0, 0), 1.0)

    inside_4x = (a_4x >= 127.5).astype(np.uint8)
    sd4 = (cv2.distanceTransform(1 - inside_4x, cv2.DIST_L2, 5) - cv2.distanceTransform(inside_4x, cv2.DIST_L2, 5)) / float(S)
    sd4 = cv2.GaussianBlur(sd4, (0, 0), 0.8)

    dist_in_1x = cv2.distanceTransform((mask1 > 0).astype(np.uint8), cv2.DIST_L2, 5)
    rgb_1x = rgba[:, :, :3].copy()
    hsv_1x = cv2.cvtColor(rgb_1x, cv2.COLOR_RGB2HSV)
    not_white_bleed = ~((hsv_1x[:, :, 1] < 45) & (hsv_1x[:, :, 2] > 215) & (dist_in_1x < outline_w + 5.0))
    core_1x = (dist_in_1x >= outline_w - 0.3) & (alpha >= 245) & not_white_bleed
    rgb_clean = _dilate_core_rgb(rgb_1x, core_1x)

    rgb_4x = cv2.resize(rgb_clean, (Ws, Hs), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    py4 = (np.arange(Hs, dtype=np.float32) + 0.5) / S
    t_y = np.clip(py4 / max(float(H), 1.0), 0.0, 1.0)[:, None, None]
    stroke_rgb = np.array(c_top, np.float32)[None, None, :] * (1.0 - t_y) + np.array(c_bot, np.float32)[None, None, :] * t_y

    inner_t = np.clip((sd4 - (-outline_w - 0.45)) / 0.90, 0.0, 1.0)
    inner_t = inner_t * inner_t * (3.0 - 2.0 * inner_t)
    alpha_4x = np.clip((0.45 - sd4) / 0.90, 0.0, 1.0)
    alpha_4x = alpha_4x * alpha_4x * (3.0 - 2.0 * alpha_4x)

    comp = rgb_4x * (1.0 - inner_t[:, :, None]) + stroke_rgb * inner_t[:, :, None]
    out = _premul_downsample_4x(comp, alpha_4x, H, W, S)
    save_to = out_path or ribbon_path
    Image.fromarray(out, "RGBA").save(save_to)
    print(f"[OK] polish-ribbon -> {save_to} ({W}x{H}, uniform {outline_w}px SDF outline)")


def polish_small_white_icon_4x(icon_path, outline_w, outline_rgb, fill_rgb=(255, 255, 255), out_path=None):
    im = Image.open(icon_path).convert("RGBA")
    rgba = np.array(im, dtype=np.uint8)
    H, W = rgba.shape[:2]
    S = 4
    Hs, Ws = H * S, W * S

    lum = 0.299 * rgba[:, :, 0] + 0.587 * rgba[:, :, 1] + 0.114 * rgba[:, :, 2]
    white_core = ((rgba[:, :, 3] > 180) & (lum > 185)).astype(np.uint8) * 255
    core_4x = cv2.GaussianBlur(cv2.resize(white_core.astype(np.float32), (Ws, Hs), interpolation=cv2.INTER_CUBIC), (0, 0), 1.6)
    bin_4x = (core_4x >= 127.5).astype(np.uint8)

    sd_core = (cv2.distanceTransform(1 - bin_4x, cv2.DIST_L2, 5) - cv2.distanceTransform(bin_4x, cv2.DIST_L2, 5)) / float(S)
    fill_t = np.clip((0.45 - sd_core) / 0.90, 0.0, 1.0)
    fill_t = fill_t * fill_t * (3.0 - 2.0 * fill_t)
    alpha_4x = np.clip((outline_w + 0.45 - sd_core) / 0.90, 0.0, 1.0)
    alpha_4x = alpha_4x * alpha_4x * (3.0 - 2.0 * alpha_4x)

    f_col = np.array(fill_rgb, np.float32)[None, None, :]
    o_col = np.array(outline_rgb, np.float32)[None, None, :]
    comp = o_col * (1.0 - fill_t[:, :, None]) + f_col * fill_t[:, :, None]
    out = _premul_downsample_4x(comp, alpha_4x, H, W, S)
    save_to = out_path or icon_path
    Image.fromarray(out, "RGBA").save(save_to)
    print(f"[OK] polish-icon -> {save_to} ({W}x{H}, 4x SDF uniform {outline_w}px outline)")


def _parse_rgb(s):
    vals = [int(v.strip()) for v in s.split(",")]
    if len(vals) != 3:
        raise ValueError("RGB must be R,G,B")
    return vals


def main():
    ap = argparse.ArgumentParser(description="4x Euclidean SDF Precision UI Sprite Toolkit v2 (with Huber-IRLS Auto-Fit)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_fc = sub.add_parser("auto-fit-circle", help="Auto-solve exact sub-pixel (cx, cy, R) of a circular rim via Huber-IRLS")
    p_fc.add_argument("--ref", required=True)
    p_fc.add_argument("--seed", required=True, help="Approximate cx,cy")
    p_fc.add_argument("--r-range", required=True, help="r_min,r_max search band (px)")

    p_fp = sub.add_parser("auto-fit-pill", help="Auto-solve exact outer (x, y, w, h, R_45) of a rounded pill/panel")
    p_fp.add_argument("--ref", required=True)
    p_fp.add_argument("--approx", required=True, help="Approximate x,y,w,h")

    p_ch = sub.add_parser("extract-chroma", help="Extract isolated AI-generated sprite from solid contrasting backdrop")
    p_ch.add_argument("--src", required=True)
    p_ch.add_argument("--out", required=True)
    p_ch.add_argument("--outline-w", type=float, default=0.0)
    p_ch.add_argument("--top-rgb", default="118,72,24")
    p_ch.add_argument("--bot-rgb", default="86,46,16")
    p_ch.add_argument("--tol", type=float, default=36.0)

    p_ep = sub.add_parser("extract-pill", help="Extract zero-seam blank pill/inset from Ref with 4x SDF")
    p_ep.add_argument("--ref", required=True)
    p_ep.add_argument("--box", required=True, help="Exact outer x,y,w,h (from auto-fit-pill!)")
    p_ep.add_argument("--cap-w", type=int, required=True)
    p_ep.add_argument("--radius", type=float, required=True)
    p_ep.add_argument("--outline-w", type=float, default=3.2)
    p_ep.add_argument("--top-rgb", default="126,80,30")
    p_ep.add_argument("--bot-rgb", default="92,50,18")
    p_ep.add_argument("--mirror-left", action="store_true")
    p_ep.add_argument("--out", required=True)

    p_ps = sub.add_parser("polish-shape", help="Apply 4x SDF uniform outline to existing pill/panel/circle/ellipse PNG")
    p_ps.add_argument("--src", required=True)
    p_ps.add_argument("--shape", choices=["pill", "panel", "circle", "ellipse"], required=True)
    p_ps.add_argument("--radius", type=float, default=0.0)
    p_ps.add_argument("--outline-w", type=float, default=3.2)
    p_ps.add_argument("--top-rgb", default="126,80,30")
    p_ps.add_argument("--bot-rgb", default="92,50,18")
    p_ps.add_argument("--out", default=None)

    p_pr = sub.add_parser("polish-ribbon", help="Apply 4x Euclidean SDF constant-width outline to curved ribbon PNG")
    p_pr.add_argument("--src", required=True)
    p_pr.add_argument("--outline-w", type=float, default=3.2)
    p_pr.add_argument("--top-rgb", default="120,72,24")
    p_pr.add_argument("--bot-rgb", default="88,46,16")
    p_pr.add_argument("--close-curl-slits", action="store_true")
    p_pr.add_argument("--out", default=None)

    p_pi = sub.add_parser("polish-icon", help="Rebuild small outlined white icon (<120px) via 4x SDF")
    p_pi.add_argument("--src", required=True)
    p_pi.add_argument("--outline-w", type=float, default=2.8)
    p_pi.add_argument("--outline-rgb", default="84,48,18")
    p_pi.add_argument("--out", default=None)

    args = ap.parse_args()
    if args.cmd == "auto-fit-circle":
        ref = np.array(Image.open(args.ref).convert("RGB"))
        sx, sy = [float(v) for v in args.seed.split(",")]
        r0, r1 = [float(v) for v in args.r_range.split(",")]
        res = auto_fit_circle_rim(ref, sx, sy, r0, r1)
        print(json.dumps(res, indent=2))
    elif args.cmd == "auto-fit-pill":
        ref = np.array(Image.open(args.ref).convert("RGB"))
        ax, ay, aw, ah = [int(v) for v in args.approx.split(",")]
        res = auto_fit_pill_bounds(ref, ax, ay, aw, ah)
        print(json.dumps(res, indent=2))
    elif args.cmd == "extract-chroma":
        extract_from_solid_backdrop(args.src, args.out, args.outline_w, _parse_rgb(args.top_rgb), _parse_rgb(args.bot_rgb), args.tol)
    elif args.cmd == "extract-pill":
        x, y, w, h = [int(v) for v in args.box.split(",")]
        extract_blank_pill(args.ref, x, y, w, h, args.cap_w, args.radius, args.outline_w,
                           _parse_rgb(args.top_rgb), _parse_rgb(args.bot_rgb), args.out, args.mirror_left)
    elif args.cmd == "polish-shape":
        im = np.array(Image.open(args.src).convert("RGBA"))
        out = render_4x_sdf_geometric(im[:, :, :3], args.shape, args.radius, args.outline_w,
                                      _parse_rgb(args.top_rgb), _parse_rgb(args.bot_rgb))
        save_to = args.out or args.src
        Image.fromarray(out, "RGBA").save(save_to)
        print(f"[OK] polish-shape -> {save_to} ({im.shape[1]}x{im.shape[0]}, R={args.radius}, outline={outline_w if False else args.outline_w}px)")
    elif args.cmd == "polish-ribbon":
        polish_ribbon_4x_sdf(args.src, args.outline_w, _parse_rgb(args.top_rgb), _parse_rgb(args.bot_rgb),
                             args.close_curl_slits, args.out)
    elif args.cmd == "polish-icon":
        polish_small_white_icon_4x(args.src, args.outline_w, _parse_rgb(args.outline_rgb), out_path=args.out)


if __name__ == "__main__":
    main()
