#!/usr/bin/env python3
"""
Automated Stage-2 Unity Render vs Reference Demo QA Auditor for unity-image-to-ui.
Computes objective visual similarity, pixel-diff heatmap, high-res 50% Ghost Overlay,
and optional per-label text bounding-box alignment deltas (dcx, dcy, dw, dh).

Exit code: 0 if ALL visual & text gates PASS, 1 if ANY gate FAILS (agent MUST auto-fix and re-run!).
"""
import argparse
import json
import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw


def measure_text_box(rgb, x0, y0, x1, y1, mode="white"):
    crop = rgb[y0:y1, x0:x1]
    hsv = cv2.cvtColor(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2HSV)
    if mode == "white":
        m = (hsv[:, :, 1] < 65) & (hsv[:, :, 2] > 210)
    else:
        m = hsv[:, :, 2] < 165
    n, lbl, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    clean = np.zeros_like(m, dtype=np.uint8)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] >= 18:
            clean[lbl == i] = 1
    ys, xs = np.where(clean > 0)
    if len(xs) == 0:
        return None
    ax0, ax1 = x0 + int(xs.min()), x0 + int(xs.max())
    ay0, ay1 = y0 + int(ys.min()), y0 + int(ys.max())
    return (ax1 - ax0 + 1, ay1 - ay0 + 1, (ax0 + ax1) / 2.0, (ay0 + ay1) / 2.0)


def main():
    ap = argparse.ArgumentParser(description="Automated Stage-2 Unity vs Demo Pixel-Lock QA Gate")
    ap.add_argument("--demo", required=True, help="Target-resolution reference demo PNG (e.g. 1080x1920)")
    ap.add_argument("--unity", required=True, help="Captured Unity Game View PNG")
    ap.add_argument("--roi", default=None, help="Optional crop box 'x0,y0,x1,y1' for popup/card region")
    ap.add_argument("--clean-bg", default=None, help="Optional cleaned UI-free BG PNG to compute TRUE UI-Zone-Only Similarity (prevents blank-BG inflation!)")
    ap.add_argument("--min-sim", type=float, default=95.0, help="Minimum similarity % inside ROI (default 95.0)")
    ap.add_argument("--min-ui-sim", type=float, default=85.0, help="Minimum UI-Zone-Only similarity % when --clean-bg is supplied (default 85.0)")
    ap.add_argument("--min-edge", type=float, default=75.0, help="Minimum Canny EdgeRecall % inside ROI (default 75.0)")
    ap.add_argument("--labels-json", default=None, help="Optional JSON list of {name, box:[x0,y0,x1,y1], mode:'white'|'dark', arched:bool}")
    ap.add_argument("--max-pos-err", type=float, default=3.5, help="Max allowed |dcx| or |dcy| in px (default 3.5)")
    ap.add_argument("--max-h-err", type=int, default=4, help="Max allowed |dh| in px for flat text (default 4)")
    ap.add_argument("--out-sheet", default=None, help="Path to save high-res 4-panel QA sheet (Unity | Ghost | Diff | Demo)")
    args = ap.parse_args()

    demo_rgb = cv2.cvtColor(cv2.imread(args.demo), cv2.COLOR_BGR2RGB)
    uni_rgb = cv2.cvtColor(cv2.imread(args.unity), cv2.COLOR_BGR2RGB)
    if demo_rgb.shape != uni_rgb.shape:
        uni_rgb = cv2.resize(uni_rgb, (demo_rgb.shape[1], demo_rgb.shape[0]), interpolation=cv2.INTER_LANCZOS4)

    H, W = demo_rgb.shape[:2]
    if args.roi:
        x0, y0, x1, y1 = [int(v) for v in args.roi.split(",")]
    else:
        x0, y0, x1, y1 = 0, 0, W, H

    d_roi = demo_rgb[y0:y1, x0:x1].astype(np.float32)
    u_roi = uni_rgb[y0:y1, x0:x1].astype(np.float32)
    diff = np.abs(d_roi - u_roi)
    mae = float(diff.mean())
    sim_pct = (1.0 - mae / 255.0) * 100.0

    # Also compute edge-alignment score (Canny overlap on ROI)
    d_gray = cv2.cvtColor(d_roi.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    u_gray = cv2.cvtColor(u_roi.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    d_edge = cv2.Canny(d_gray, 60, 150) > 0
    u_edge = cv2.Canny(u_gray, 60, 150) > 0
    # Dilate edges by 2px so 1px antialiasing doesn't penalize exact alignment
    d_dil = cv2.dilate(d_edge.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    u_dil = cv2.dilate(u_edge.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    edge_recall = float((d_edge & u_dil).sum()) / max(1, int(d_edge.sum())) * 100.0
    edge_prec = float((u_edge & d_dil).sum()) / max(1, int(u_edge.sum())) * 100.0

    failures = []
    if sim_pct < args.min_sim:
        failures.append(f"ROI Similarity {sim_pct:.2f}% < threshold {args.min_sim:.2f}% (MAE={mae:.2f}/255)")
    if edge_recall < args.min_edge:
        failures.append(f"EdgeRecall {edge_recall:.1f}% < threshold {args.min_edge:.1f}% (misaligned text/buttons!)")

    print(f"=== UNITY RENDER QA AUDIT ({os.path.basename(args.unity)}) ===")
    print(f"  ROI [{x0},{y0}..{x1},{y1}] -> Similarity: {sim_pct:.2f}% (MAE={mae:.2f}/255) | EdgeRecall={edge_recall:.1f}% EdgePrec={edge_prec:.1f}%")

    if args.clean_bg and os.path.isfile(args.clean_bg):
        bg_rgb = cv2.cvtColor(cv2.imread(args.clean_bg), cv2.COLOR_BGR2RGB)
        if bg_rgb.shape != demo_rgb.shape:
            bg_rgb = cv2.resize(bg_rgb, (W, H), interpolation=cv2.INTER_LANCZOS4)
        b_roi = bg_rgb[y0:y1, x0:x1].astype(np.float32)
        ui_mask = (np.mean(np.abs(d_roi - b_roi), axis=2) > 10.0) | (np.mean(np.abs(u_roi - b_roi), axis=2) > 10.0)
        ui_px = int(ui_mask.sum())
        if ui_px > 50:
            ui_mae = float(diff[ui_mask].mean())
            ui_sim = (1.0 - ui_mae / 255.0) * 100.0
            ui_cov = ui_px / float(ui_mask.size) * 100.0
            print(f"  UI-ZONE-ONLY ({ui_cov:.1f}% of screen) -> True UI Similarity: {ui_sim:.2f}% (UI MAE={ui_mae:.2f}/255)")
            if ui_sim < args.min_ui_sim:
                failures.append(f"UI-Zone-Only Similarity {ui_sim:.2f}% < threshold {args.min_ui_sim:.2f}% (blank BG was hiding misaligned UI!)")

    # Per-label text verification
    if args.labels_json and os.path.isfile(args.labels_json):
        with open(args.labels_json, "r", encoding="utf-8") as f:
            labels = json.load(f)
        for item in labels:
            name = item["name"]
            bx0, by0, bx1, by1 = item["box"]
            mode = item.get("mode", "white")
            arched = bool(item.get("arched", False))
            dr = measure_text_box(demo_rgb, bx0, by0, bx1, by1, mode)
            du = measure_text_box(uni_rgb, bx0, by0, bx1, by1, mode)
            if not dr or not du:
                failures.append(f"Text '{name}' not detected in demo or Unity crop")
                print(f"  [FAIL] Text {name:14s}: NOT DETECTED")
                continue
            dw, dh = du[0] - dr[0], du[1] - dr[1]
            dcx, dcy = du[2] - dr[2], du[3] - dr[3]
            ok = (abs(dcx) <= args.max_pos_err) and (abs(dcy) <= (args.max_pos_err * 2.5 if arched else args.max_pos_err))
            if not arched:
                ok = ok and (abs(dh) <= args.max_h_err)
            st = "PASS" if ok else "FAIL"
            print(f"  [{st}] Text {name:14s} | dcx={dcx:+5.1f} dcy={dcy:+5.1f} dw={dw:+4d} dh={dh:+4d}")
            if not ok:
                failures.append(f"Text '{name}' drift: dcx={dcx:+.1f}, dcy={dcy:+.1f}, dw={dw:+d}, dh={dh:+d}")

    # Render High-Res 4-Panel Verification Sheet (Unity Live | 50% Ghost | Amplified Diff Heatmap | Demo Ref)
    if args.out_sheet:
        im_r = Image.fromarray(demo_rgb[y0:y1, x0:x1])
        im_u = Image.fromarray(uni_rgb[y0:y1, x0:x1])
        im_g = Image.blend(im_r, im_u, 0.5)
        # Amplified 3x diff heatmap (dark blue = identical, bright red/yellow = drift!)
        diff_mag = np.clip(diff.mean(axis=2) * 3.5, 0, 255).astype(np.uint8)
        heat_bgr = cv2.applyColorMap(diff_mag, cv2.COLORMAP_INFERNO)
        im_h = Image.fromarray(cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB))

        tw = 520
        th = int(round(im_r.height * tw / im_r.width))
        gap, hdr = 12, 42
        sheet = Image.new("RGB", (4 * tw + 5 * gap, th + hdr + gap), (18, 22, 30))
        drw = ImageDraw.Draw(sheet)
        panels = [
            ("1. UNITY LIVE", im_u, (130, 245, 175)),
            ("2. 50% GHOST OVERLAY", im_g, (130, 220, 255)),
            (f"3. DIFF HEATMAP (Sim {sim_pct:.1f}%)", im_h, (255, 145, 120)),
            ("4. DEMO REF", im_r, (255, 225, 130)),
        ]
        for idx, (lbl, im, col) in enumerate(panels):
            px = gap + idx * (tw + gap)
            sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (px, hdr))
            drw.text((px + 6, 12), lbl, fill=col)
        sheet.save(args.out_sheet)
        print("Saved 4-panel high-res QA sheet:", args.out_sheet)

    if failures:
        print(f"RESULT: FAIL ({len(failures)} gate(s) failed — MUST FIX AND RE-RUN!)")
        for fl in failures:
            print("  -", fl)
        sys.exit(1)
    else:
        print("RESULT: ALL GATES PASSED!")
        sys.exit(0)


if __name__ == "__main__":
    main()
