#!/usr/bin/env python3
"""
Automated Stage-1 Sprite Extraction QA Auditor for unity-image-to-ui.
Checks extracted transparent PNGs for:
  1. Leftover rectangular/cream background boxes (opaque corner ratio on organic sprites)
  2. Rim thickness symmetry on circular & pill sprites (catches Sobel inner-edge clipping!)
  3. Edge smoothness & halo contamination against Dark-Blue & Warm-Cream split backgrounds
  4. Renders a 1:1 zoomed split-background inspection sheet (NEVER tiny thumbnails!)

Exit code: 0 if ALL sprites PASS, 1 if ANY sprite FAILS (agent MUST auto-fix and re-run!).
"""
import argparse
import glob
import json
import math
import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw


def check_sprite(path, kind="auto"):
    rgba = np.array(Image.open(path).convert("RGBA"))
    h, w = rgba.shape[:2]
    alpha = rgba[:, :, 3]
    rgb = rgba[:, :, :3]
    name = os.path.basename(path)

    # Infer kind from naming convention if auto
    if kind == "auto":
        ln = name.lower()
        if ln.startswith("bg_") or ln.endswith("_bg.png") or "_demo_" in ln:
            kind = "background"
        elif ln.startswith("fx_"):
            kind = "fx"
        elif "circle" in ln or "close" in ln or "settings" in ln or "plus" in ln or "avatar_ring" in ln:
            kind = "circle"
        elif "star" in ln or "heart" in ln or "coin" in ln or "gem" in ln or "mascot" in ln or "icon_" in ln:
            kind = "organic"
        elif "pill" in ln or "btn_" in ln:
            kind = "pill"
        elif "panel_" in ln or "dock" in ln or "badge_" in ln:
            kind = "panel"
        elif "ribbon_" in ln:
            kind = "ribbon"
        else:
            kind = "organic"

    issues = []
    metrics = {"name": name, "size": f"{w}x{h}", "kind": kind}

    if kind in ("background", "fx"):
        metrics["status"] = "PASS"
        metrics["issues"] = []
        return metrics

    # 1. Non-empty check
    fg = alpha > 20
    fg_ratio = float(fg.mean())
    metrics["fg_ratio"] = round(fg_ratio, 3)
    if fg_ratio < 0.05:
        issues.append(f"Sprite nearly empty (fg_ratio={fg_ratio:.3f})")

    # 2. Corner background-box leak check (catches leftover square cream background like mascot_fox_win!)
    # For circles, pills, organic mascots, icons, and ribbons, the 4 outer 6x6 corners MUST be mostly transparent!
    c_sz = max(4, min(10, w // 12, h // 12))
    corners = [
        alpha[:c_sz, :c_sz],
        alpha[:c_sz, -c_sz:],
        alpha[-c_sz:, :c_sz],
        alpha[-c_sz:, -c_sz:],
    ]
    corner_opaque = [float((c > 128).mean()) for c in corners]
    max_corner = max(corner_opaque)
    metrics["max_corner_opaque"] = round(max_corner, 3)
    if kind in ("circle", "pill", "panel", "ribbon") and max_corner > 0.35:
        issues.append(f"Opaque square corner detected (max_corner={max_corner:.2f}) — background not cleanly cut!")
    elif kind == "organic" and sum(1 for c in corner_opaque if c > 0.5) >= 3:
        issues.append(f"3+ opaque corners ({[round(c,2) for c in corner_opaque]}) — leftover rectangular background box!")

    # 3. Rim symmetry & completeness check for circles & pills
    if kind in ("circle", "pill"):
        ys, xs = np.where(alpha > 128)
        if len(xs) > 0:
            bw, bh = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
            if kind == "circle":
                aspect = abs(bw - bh) / max(bw, bh)
                metrics["circle_aspect_err"] = round(aspect, 3)
                if aspect > 0.06:
                    issues.append(f"Circle clipped asymmetrically ({bw}x{bh}, err={aspect:.3f})")
            # Check outer 4 cardinal border luminance/saturation symmetry (top vs bottom, left vs right)
            # A clipped rim has blue/red/green directly at edge on one side and gold on the opposite side!
            hsv = cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2HSV)
            cx_i, cy_i = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2
            top_px = hsv[min(h - 1, ys.min() + 3):min(h, ys.min() + 9), max(0, cx_i - 5):min(w, cx_i + 6), 0]
            bot_px = hsv[max(0, ys.max() - 8):max(1, ys.max() - 2), max(0, cx_i - 5):min(w, cx_i + 6), 0]
            lft_px = hsv[max(0, cy_i - 5):min(h, cy_i + 6), min(w - 1, xs.min() + 3):min(w, xs.min() + 9), 0]
            rgt_px = hsv[max(0, cy_i - 5):min(h, cy_i + 6), max(0, xs.max() - 8):max(1, xs.max() - 2), 0]
            # Circular hue distance between opposite rims
            def hue_diff(a, b):
                d = abs(float(np.median(a)) - float(np.median(b)))
                return min(d, 180.0 - d)
            hd_tb = hue_diff(top_px, bot_px)
            hd_lr = hue_diff(lft_px, rgt_px)
            metrics["rim_hue_diff_tb"] = round(hd_tb, 1)
            metrics["rim_hue_diff_lr"] = round(hd_lr, 1)
            if hd_tb > 22.0 or hd_lr > 22.0:
                issues.append(f"Outer rim color mismatch (TB={hd_tb:.1f}, LR={hd_lr:.1f}) — rim likely clipped on one side!")

    # 4. Edge jaggedness / stray speck check (disconnected tiny islands)
    n_cc, _, stats, _ = cv2.connectedComponentsWithStats((alpha > 40).astype(np.uint8), connectivity=8)
    tiny_specks = sum(1 for i in range(1, n_cc) if stats[i, cv2.CC_STAT_AREA] < 18)
    metrics["tiny_specks"] = tiny_specks
    if tiny_specks > 4:
        issues.append(f"{tiny_specks} stray disconnected pixel specks detected outside silhouette")

    # 5. Pale cream fringe halo check on outer semi-transparent pixels
    semi = (alpha > 15) & (alpha < 210)
    if np.any(semi):
        semi_hsv = cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2HSV)
        pale_cream_fringe = semi & (semi_hsv[:, :, 1] < 45) & (semi_hsv[:, :, 2] > 235)
        fringe_ratio = float(pale_cream_fringe.sum()) / float(semi.sum())
        metrics["pale_fringe_ratio"] = round(fringe_ratio, 3)
        # Skip icons that are intentionally white-edged
        if kind in ("circle", "pill", "panel", "ribbon") and fringe_ratio > 0.35:
            issues.append(f"High pale-cream outer fringe ratio ({fringe_ratio:.2f}) — tighten mask or decontaminate edges")

    # 6. Anti-Aliasing Health Check (catches hard binary 0->255 stairstepped cuts!)
    bin_fg = (alpha > 127).astype(np.uint8)
    perim_band = cv2.dilate(bin_fg, np.ones((3, 3), np.uint8)) - cv2.erode(bin_fg, np.ones((3, 3), np.uint8))
    perim_px = int(perim_band.sum())
    if perim_px > 40:
        aa_px = int(((alpha > 10) & (alpha < 245) & (perim_band > 0)).sum())
        aa_ratio = aa_px / float(perim_px)
        metrics["aa_ratio"] = round(aa_ratio, 3)
        if aa_ratio < 0.25:
            issues.append(f"Harsh un-antialiased binary edge (aa_ratio={aa_ratio:.2f} < 0.25) — use 4x supersampled smooth mask!")

    # 7. High-Frequency Contour Jagginess Check (catches lumpy/stairstepped GrabCut & threshold outlines!)
    cnts, _ = cv2.findContours(bin_fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if cnts:
        big = max(cnts, key=cv2.contourArea).reshape(-1, 2).astype(np.float32)
        if len(big) >= 40:
            # Measure RMS deviation between raw contour and Gaussian-smoothed contour (sigma=3.0 along arc)
            # Smooth curves have small deviation (~0.35..0.55px for grid quantization); lumpy/jagged edges jump > 0.85px!
            # Scale smoothing kernel gently for small geometric icons so crisp 90-deg roof/door corners aren't misread as jaggies
            sig = 2.5 if len(big) >= 300 else 1.6
            ksize = 13 if len(big) >= 300 else 9
            pad_n = ksize
            wrapped = np.vstack([big[-pad_n:], big, big[:pad_n]])
            gx = cv2.GaussianBlur(wrapped[:, 0:1], (1, ksize), sig)[pad_n:-pad_n, 0]
            gy = cv2.GaussianBlur(wrapped[:, 1:2], (1, ksize), sig)[pad_n:-pad_n, 0]
            dev = np.hypot(big[:, 0] - gx, big[:, 1] - gy)
            # Exclude genuine sharp corners (V-notches, roof peaks, 90-deg tips) using 85th percentile roughness!
            p85_jaggy = float(np.percentile(dev, 85))
            metrics["contour_jaggy_p85"] = round(p85_jaggy, 3)
            if p85_jaggy > 0.65:
                issues.append(f"Jagged/lumpy outer contour (jaggy_p85={p85_jaggy:.2f} > 0.65) — apply spline contour smoothing + 4x SS or SDF outline!")

    # 8. 45-Degree Rounded Corner Arc Integrity Check for pills & panels (catches shaved shoulders from wrong R_mask > R_actual!)
    if kind in ("pill", "panel"):
        # Walk along top-left 45-deg diagonal into mask and compare outer 2px rim luminance against top-center outer 2px rim
        ys_m, xs_m = np.where(alpha > 128)
        if len(xs_m) > 0:
            bx0, by0, bx1 = int(xs_m.min()), int(ys_m.min()), int(xs_m.max())
            cx_m = (bx0 + bx1) // 2
            hsv_all = cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2HSV)
            # Top-center outer dark rim luminance (first 3px inside top edge)
            top_v = float(np.min(hsv_all[by0:min(h, by0 + 4), max(0, cx_m - 3):min(w, cx_m + 4), 2]))
            # 45-deg diagonal first opaque pixel from (bx0, by0)
            diag_v = None
            for d in range(0, min(w, h) // 2):
                px, py = bx0 + d, by0 + d
                if px < w and py < h and alpha[py, px] > 200:
                    patch_v = hsv_all[py:min(h, py + 4), px:min(w, px + 4), 2]
                    diag_v = float(np.min(patch_v))
                    break
            if diag_v is not None:
                metrics["corner45_rim_v_diff"] = round(diag_v - top_v, 1)
                if (diag_v - top_v) > 55.0:
                    issues.append(f"45-deg corner outer rim faded/shaved (diag_v={diag_v:.0f} vs top_v={top_v:.0f}) — measure true 45-deg corner radius R_actual and ensure cap_w >= R_actual + 2!")

    # 9. Perimeter Outline Thickness Uniformity Check (catches shaved/paper-thin top or V-notch edges & uneven outline!)
    if kind in ("pill", "panel", "circle", "ribbon") and min(w, h) >= 80:
        dist_in = cv2.distanceTransform((alpha >= 128).astype(np.uint8), cv2.DIST_L2, 5)
        lum = 0.299 * rgb[:, :, 0].astype(np.float32) + 0.587 * rgb[:, :, 1].astype(np.float32) + 0.114 * rgb[:, :, 2].astype(np.float32)
        # Only evaluate sprites that actually have a dark cartoon outer outline (median rim lum < 165)
        outer_2px = (dist_in >= 0.5) & (dist_in <= 2.2) & (alpha >= 180)
        if outer_2px.sum() > 80 and float(np.median(lum[outer_2px])) < 165.0:
            # Sample dark-outline presence at 4 cardinal edge zones (Top, Bottom, Left, Right) within outer 2.5px
            ys_e, xs_e = np.where(outer_2px)
            x0e, x1e, y0e, y1e = xs_e.min(), xs_e.max(), ys_e.min(), ys_e.max()
            zones = {
                "top":    outer_2px & (np.arange(h)[:, None] <= y0e + max(6, int(0.18 * (y1e - y0e)))),
                "bottom": outer_2px & (np.arange(h)[:, None] >= y1e - max(6, int(0.18 * (y1e - y0e)))),
                "left":   outer_2px & (np.arange(w)[None, :] <= x0e + max(6, int(0.18 * (x1e - x0e)))),
                "right":  outer_2px & (np.arange(w)[None, :] >= x1e - max(6, int(0.18 * (x1e - x0e)))),
            }
            zone_lums = {}
            for zn, zm in zones.items():
                if zm.sum() >= 25:
                    zone_lums[zn] = float(np.median(lum[zm]))
            if len(zone_lums) >= 3:
                span = max(zone_lums.values()) - min(zone_lums.values())
                metrics["outline_lum_span"] = round(span, 1)
                if span > 65.0:
                    issues.append(f"Uneven/shaved outer outline across sides (lum span={span:.1f} > 65: {zone_lums}) — rebuild with 4x Euclidean SDF constant-width outline!")

    # 10. Top-Corner Pale Bleed & Interior Vertical Splice-Seam Check (catches white top-corner strips & leftover icon slivers on 9-slice pills/panels!)
    if kind in ("pill", "panel") and w >= 120 and h >= 80:
        dist_in10 = cv2.distanceTransform((alpha >= 128).astype(np.uint8), cv2.DIST_L2, 5)
        lum10 = 0.299 * rgb[:, :, 0].astype(np.float32) + 0.587 * rgb[:, :, 1].astype(np.float32) + 0.114 * rgb[:, :, 2].astype(np.float32)
        sat10 = cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2HSV)[:, :, 1].astype(np.float32)
        # 10a. Check top-left/top-right outer 5px rim vs top-center outer 5px rim for pale cream/white bleed strips
        ys10, xs10 = np.where(alpha >= 180)
        if len(xs10) > 0:
            x0b, x1b, y0b, y1b = int(xs10.min()), int(xs10.max()), int(ys10.min()), int(ys10.max())
            top_band = (np.arange(h)[:, None] >= y0b) & (np.arange(h)[:, None] <= min(h - 1, y0b + 6)) & (alpha >= 180)
            mid_x0 = x0b + int(0.35 * (x1b - x0b))
            mid_x1 = x0b + int(0.65 * (x1b - x0b))
            top_mid = top_band & (np.arange(w)[None, :] >= mid_x0) & (np.arange(w)[None, :] <= mid_x1)
            top_sides = top_band & ((np.arange(w)[None, :] < x0b + int(0.25 * (x1b - x0b))) | (np.arange(w)[None, :] > x1b - int(0.25 * (x1b - x0b))))
            if top_mid.sum() >= 30 and top_sides.sum() >= 30:
                mid_l = float(np.median(lum10[top_mid]))
                # High-percentile luminance of side top corners catches localized white corner strips
                side_p90 = float(np.percentile(lum10[top_sides], 90))
                side_s10 = float(np.percentile(sat10[top_sides], 15))
                metrics["top_corner_bleed_delta"] = round(side_p90 - mid_l, 1)
                if (side_p90 - mid_l) > 28.0 and side_p90 > 230.0 and side_s10 < 55.0:
                    issues.append(f"Pale/white bleed on top corners (side_p90={side_p90:.0f} vs top_mid={mid_l:.0f}) — measure exact Ref top edge Y before cropping!")

        # 10b. Check flat center horizontal gradient for sharp vertical splice seams / leftover icon slivers (only on wide blank pills/insets)
        if w >= 220 and (w / float(h)) >= 1.5:
            # Interior band strictly inside caps and vertical margins
            y_a, y_b = int(h * 0.30), int(h * 0.70)
            x_a, x_b = int(min(w * 0.25, h * 0.45)), w - int(min(w * 0.25, h * 0.45))
            if x_b > x_a + 20 and y_b > y_a + 10:
                patch = rgb[y_a:y_b, x_a:x_b].astype(np.float32)
                # Column-to-column vertical-edge energy (mean abs diff along full column height)
                col_diff = np.abs(patch[:, 1:, :] - patch[:, :-1, :]).mean(axis=(0, 2))
                max_seam = float(col_diff.max())
                med_seam = float(np.median(col_diff))
                metrics["interior_max_vseam"] = round(max_seam, 2)
                # Genuine smooth pills have col_diff < 2.0 everywhere; splice seams / icon slivers spike > 7.0!
                if max_seam > 8.5 and max_seam > (med_seam * 6.0 + 4.0):
                    seam_x = x_a + int(np.argmax(col_diff))
                    issues.append(f"Vertical splice seam / leftover icon sliver inside flat interior at x={seam_x} (col_diff={max_seam:.1f}) — re-extract from unobstructed column with smooth tone ramp!")

    # 11. Double-Outline / Trapped-Background-Gap Check (catches SDF circle/box misaligned by 2-6px that paints a 2nd outline outside the original outline!)
    if kind in ("pill", "panel", "circle", "ribbon", "organic") and not name.startswith(("icon_", "item_", "mascot_")) and min(w, h) >= 80:
        dist_in11 = cv2.distanceTransform((alpha >= 128).astype(np.uint8), cv2.DIST_L2, 5)
        lum11 = 0.299 * rgb[:, :, 0].astype(np.float32) + 0.587 * rgb[:, :, 1].astype(np.float32) + 0.114 * rgb[:, :, 2].astype(np.float32)
        gy11, gx11 = np.gradient(dist_in11)
        mag11 = np.hypot(gx11, gy11) + 1e-6
        nx11, ny11 = gx11 / mag11, gy11 / mag11
        eys, exs = np.where((dist_in11 >= 0.8) & (dist_in11 <= 1.8) & (alpha >= 180))
        y_top_cut = int(eys.min() + 0.35 * (eys.max() - eys.min())) if len(eys) > 0 else h
        dbl_hits, tot_rays = 0, 0
        top_hits, top_rays = 0, 0
        step_stride = max(1, len(eys) // 220)
        for y0_r, x0_r in zip(eys[::step_stride], exs[::step_stride]):
            vals = []
            coords = []
            for s_i in range(0, 10):
                xi = int(round(x0_r + nx11[y0_r, x0_r] * s_i))
                yi = int(round(y0_r + ny11[y0_r, x0_r] * s_i))
                if 0 <= xi < w and 0 <= yi < h and alpha[yi, xi] > 180:
                    vals.append(float(lum11[yi, xi]))
                    coords.append((yi, xi))
            if len(vals) < 9:
                continue
            tot_rays += 1
            is_top_arc = (y0_r <= y_top_cut)
            if is_top_arc:
                top_rays += 1
            if min(vals[:3]) >= 130.0:
                continue
            found_dbl = False
            for k in range(2, 5):
                if vals[k] > min(vals[:k]) + 32.0:
                    # Exclude genuine warm-gold/ivory 3D bezel highlights (R > 170, R >= G - 4, R - B > 25) — real trapped gaps are greenish (G>R+8), sky-blue (B>R), or neutral grey/white (R-B<15)!
                    ry_k, rx_k = coords[k]
                    rk, gk, bk = float(rgb[ry_k, rx_k, 0]), float(rgb[ry_k, rx_k, 1]), float(rgb[ry_k, rx_k, 2])
                    is_pure_gold_bezel = (rk > 170.0) and (rk >= gk - 4.0) and ((rk - bk) > 25.0)
                    if is_pure_gold_bezel:
                        continue
                    for m in range(k + 1, min(len(vals) - 1, k + 4)):
                        if vals[m] < vals[k] - 25.0 and vals[m] < 135.0:
                            if max(vals[m + 1:min(len(vals), m + 4)]) > vals[m] + 40.0:
                                found_dbl = True
                                break
                if found_dbl:
                    break
            if found_dbl:
                dbl_hits += 1
                if is_top_arc:
                    top_hits += 1
        if tot_rays >= 30:
            dbl_ratio = dbl_hits / float(tot_rays)
            top_ratio = top_hits / float(max(top_rays, 1))
            metrics["double_outline_ratio"] = round(dbl_ratio, 3)
            metrics["top_arc_double_outline_ratio"] = round(top_ratio, 3)
            if dbl_ratio > 0.10 or (top_rays >= 15 and top_ratio > 0.12):
                issues.append(f"Double-outline / trapped gap detected (overall={dbl_ratio*100:.1f}%, top_arc={top_ratio*100:.1f}%) — run auto-fit-circle/ellipse/pill so SDF stroke replaces original outline 1:1!")

    # 12. Isolated Icon Black-BG Pale/Tan Fringe Check (catches tan drop-shadow & cream halo that blends into warm UI cards but looks broken/jagged on Pure Black / Checkerboard!)
    if name.startswith(("icon_", "item_", "prop_")) and min(w, h) >= 48:
        dist_in12 = cv2.distanceTransform((alpha >= 128).astype(np.uint8), cv2.DIST_L2, 5)
        lum12 = 0.299 * rgb[:, :, 0].astype(np.float32) + 0.587 * rgb[:, :, 1].astype(np.float32) + 0.114 * rgb[:, :, 2].astype(np.float32)
        sat12 = cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2HSV)[:, :, 1].astype(np.float32)
        # Check outer 2.0px perimeter band of icons that have dark cartoon outlines (25th-percentile rim lum < 120)
        rim12 = (dist_in12 >= 0.5) & (dist_in12 <= 2.2) & (alpha >= 140)
        if rim12.sum() >= 60 and float(np.percentile(lum12[rim12], 25)) < 120.0:
            # Pale tan/cream/beige crust on outer edge: bright (lum > 165) AND low-to-mid saturation (sat < 125)
            pale_fringe = rim12 & (lum12 > 165.0) & (sat12 < 125.0)
            fringe_ratio = float(pale_fringe.sum()) / float(rim12.sum())
            metrics["isolated_blackbg_fringe_ratio"] = round(fringe_ratio, 3)
            if fringe_ratio > 0.14:
                issues.append(f"Pale/tan fringe crust on isolated icon edge ({fringe_ratio*100:.1f}% > 14%) — invisible on cream/tan cards but broken on Pure Black/Checkerboard! Erode inward 1.2-1.5px past shadow + 4x smooth dark outline!")

    metrics["status"] = "PASS" if len(issues) == 0 else "FAIL"
    metrics["issues"] = issues
    return metrics


def render_split_qa_sheet(paths, results, out_path):
    cols = 2
    cw, ch = 800, 300
    rows = max(1, math.ceil(len(paths) / cols))
    qa = Image.new("RGB", (cols * cw, rows * ch), (20, 24, 34))
    dr = ImageDraw.Draw(qa)

    for i, (path, res) in enumerate(zip(paths, results)):
        r, c = divmod(i, cols)
        ox, oy = c * cw, r * ch
        dr.rectangle([ox + 8, oy + 32, ox + cw // 2, oy + ch - 8], fill=(22, 68, 128))
        dr.rectangle([ox + cw // 2, oy + 32, ox + cw - 8, oy + ch - 8], fill=(255, 245, 224))
        sp = Image.open(path).convert("RGBA")
        sw, sh = sp.size
        sc = min((cw - 40) / sw, (ch - 52) / sh, 1.8 if max(sw, sh) < 110 else 1.0)
        nw, nh = max(1, int(sw * sc)), max(1, int(sh * sc))
        sp_r = sp.resize((nw, nh), Image.Resampling.LANCZOS) if abs(sc - 1.0) > 0.01 else sp
        sub = qa.crop((ox, oy, ox + cw, oy + ch)).convert("RGBA")
        sub.alpha_composite(sp_r, ((cw - nw) // 2, 32 + (ch - 40 - nh) // 2))
        qa.paste(sub.convert("RGB"), (ox, oy))
        st_col = (120, 245, 165) if res["status"] == "PASS" else (255, 105, 105)
        border_col = (70, 95, 115) if res["status"] == "PASS" else (235, 65, 65)
        dr.rectangle([ox + 8, oy + 32, ox + cw - 8, oy + ch - 8], outline=border_col, width=2)
        dr.text((ox + 12, oy + 8), f"[{res['status']}] {res['name']} ({res['size']}, {res['kind']})", fill=st_col)

    qa.save(out_path)


def main():
    ap = argparse.ArgumentParser(description="Automated Stage-1 Sprite Extraction QA Gate")
    ap.add_argument("inputs", nargs="+", help="PNG files or directories to audit")
    ap.add_argument("--qa-sheet", default=None, help="Optional path to save 1:1 split-background QA sheet PNG")
    ap.add_argument("--json-out", default=None, help="Optional JSON report path")
    args = ap.parse_args()

    paths = []
    for inp in args.inputs:
        if os.path.isdir(inp):
            for p in sorted(glob.glob(os.path.join(inp, "**", "*.png"), recursive=True)):
                if not os.path.basename(p).startswith("_"):
                    paths.append(p)
        elif os.path.isfile(inp):
            paths.append(inp)

    if not paths:
        print("ERROR: No PNG files found to audit.")
        sys.exit(2)

    results = [check_sprite(p) for p in paths]
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = len(results) - passed

    print(f"=== SPRITE EXTRACTION QA AUDIT: {passed}/{len(results)} PASSED, {failed} FAILED ===")
    for r in results:
        tag = "PASS" if r["status"] == "PASS" else "FAIL"
        print(f"  [{tag}] {r['name']:28s} ({r['size']:9s} | {r['kind']:10s})")
        for iss in r["issues"]:
            print(f"         -> FIX REQUIRED: {iss}")

    if args.qa_sheet:
        render_split_qa_sheet(paths, results, args.qa_sheet)
        print("Saved 1:1 split-bg QA sheet:", args.qa_sheet)

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump({"passed": passed, "failed": failed, "results": results}, f, indent=2)

    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
