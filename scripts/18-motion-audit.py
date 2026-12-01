#!/usr/bin/env python3
"""18-motion-audit.py — 成片运动质检（G-MOTION 闸门，内置原生实现，无外部依赖）。

用法：python3 scripts/18-motion-audit.py <视频.mp4> [--blink-heat out/blink-heat.png] [--no-fail]
  1) 冻结检测：vox-explainer/motion_check 同算法，阈值按电影级慢运镜标定（0.15@320x180，
     原 1.0@160x90 会误杀慢运镜；真冻结 diff≈0）——任何 >0.5s 真正停住的画面判 FAIL
  2) 闪烁检测：perspective-illusion/blink_map 同算法，流式分块防 OOM——
     镜头近静止帧里的逐像素亮度抖变，blink>5% 静止帧的像素数 >2000 判 FAIL（--blink-max 可调）
退出码：0 通过；1 失败；2 输入/依赖缺失。
"""
import os, sys, shutil, subprocess, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
# 两个检测器已在本文件内原生实现（freeze_scan / blink_scan），不依赖任何外部 vendor。

def ffmpeg():
    ff = os.environ.get("FFMPEG") or os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg")
    if not ff:
        try:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            ff = "ffmpeg"
    return ff

def blink_scan(ff, video, heat_path, W=320, H=180, chunk=240):
    """流式分块版 blink_map：逐像素亮度符号翻转=闪烁，只统计镜头近静止帧。
    与 vendored blink_map.py 同算法，但内存 O(chunk×W×H)，长片不会 OOM。"""
    import numpy as np
    from PIL import Image
    raw = subprocess.run([ff, "-loglevel", "error", "-i", video,
                          "-vf", f"scale={W}:{H}:flags=area,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    fsz = W * H
    n = len(raw) // fsz
    if n < 4:
        return None
    heat = np.zeros((H, W), np.float64)
    n_still = 0
    worst = []
    prev2 = prev1 = None
    for s in range(0, n, chunk):
        e = min(s + chunk, n)
        f = np.frombuffer(raw[s * fsz:e * fsz], np.uint8).reshape(-1, H, W).astype(np.float32)
        if prev2 is not None:
            f = np.concatenate([prev2, prev1, f], 0)
        glob = np.abs(f[1:] - f[:-1]).mean(axis=(1, 2))
        a = f[2:] - f[1:-1]; b = f[1:-1] - f[:-2]
        flk = np.minimum(np.abs(a), np.abs(b)) * (np.sign(a) != np.sign(b))
        still = glob[1:] < 2.5
        if still.any():
            heat += (flk[still] > 18).sum(0)
            n_still += int(still.sum())
        per = (flk > 18).mean((1, 2)) * 100
        for i in np.argsort(-(per * still))[:2]:
            worst.append((float(per[i] * still[i]), (s + int(i) + 1)))
        prev2, prev1 = f[-2][None], f[-1][None]
    frac = heat / max(n_still, 1)
    n_blink = int((frac > .05).sum())
    print(f"still frames: {n_still}  pixels blinking >5% of still frames: {n_blink}")
    for v, fr in sorted(worst, reverse=True)[:6]:
        if v > 0:
            print(f"  frame≈{fr} blink%={v:.2f}")
    base = np.frombuffer(raw[(n // 2) * fsz:(n // 2 + 1) * fsz], np.uint8).reshape(H, W)
    rgb = np.stack([base] * 3, -1).astype(np.float32) * .6
    hm = np.clip(frac / .1, 0, 1)
    rgb[..., 0] = np.maximum(rgb[..., 0], hm * 255); rgb[..., 1] *= 1 - hm * .7
    Image.fromarray(rgb.astype(np.uint8)).save(heat_path)
    return n_blink

def freeze_scan(ff, video, thresh=0.15, W=320, H=180):
    """冻结检测（vox motion_check 同算法，阈值按电影级慢运镜标定）。
    原阈值 1.0@160x90 会把缓慢运镜误判为冻结；实测真冻结 diff≈0，慢运镜 diff≥0.3，
    故取 0.15@320x180：只抓真正停住的画面。"""
    raw = subprocess.run([ff, "-v", "error", "-i", video,
                          "-vf", f"fps=10,scale={W}:{H},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    n = len(raw) // (W * H)
    if n < 12:
        return None
    fr = [raw[i * W * H:(i + 1) * W * H] for i in range(n)]
    still, worst, run = [], (0, 0), 0
    for i in range(5, n):
        diff = sum(abs(a - b) for a, b in zip(fr[i][::7], fr[i - 5][::7])) / (len(fr[i]) / 7)
        if diff < thresh and i > 10:
            still.append(i / 10); run += 1
            if run > worst[0]:
                worst = (run, i / 10)
        else:
            run = 0
    if still:
        print(f"MOTION CHECK FAILED: {len(still)} still samples, longest {(worst[0] + 5) / 10:.1f}s ending at {worst[1]:.1f}s.")
        return False
    print("PASS: 无 >0.5s 真正冻结段（阈值 0.15@320x180，容忍电影级慢运镜）")
    return True

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--blink-heat", default=None)
    ap.add_argument("--blink-max", type=int, default=2000)
    ap.add_argument("--no-fail", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(a.video):
        print(f"BLOCKED: 视频不存在 {a.video}"); sys.exit(2)
    ff = ffmpeg()
    fail = False

    print("== 1) 冻结检测（motion_check 算法，阈值标定版）==")
    ok = freeze_scan(ff, a.video)
    if ok is None:
        print("BLOCKED: 冻结检测解码失败")
        fail = True
    elif not ok:
        fail = True

    print("== 2) 闪烁检测（blink_map 算法，流式分块防 OOM）==")
    heat_path = a.blink_heat or os.path.join(os.path.dirname(os.path.abspath(a.video)), "blink-heat.png")
    n_blink = blink_scan(ff, a.video, heat_path)
    if n_blink is None:
        print("BLOCKED: 闪烁检测解码失败")
        fail = True
    elif n_blink > a.blink_max:
        print(f"FAIL: 闪烁像素 {n_blink} > 阈值 {a.blink_max}（热力图 {heat_path}）")
        fail = True
    else:
        print(f"PASS: 闪烁像素 {n_blink} ≤ {a.blink_max}（热力图 {heat_path}）")

    if fail and not a.no_fail:
        sys.exit(1)
    print("G-MOTION:", "FAIL" if fail else "PASS")

if __name__ == "__main__":
    main()