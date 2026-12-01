# -*- coding: utf-8 -*-
"""G-RENDER：帧完整性与画面有效性。缺帧、黑帧、零字节、分辨率不符一律判死。"""
import os
import sys
import json
import struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, load, report, chk


def png_size(path):
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", head[16:24])
            return w, h
    except Exception:
        pass
    return None


def main():
    work = work_of(sys.argv)
    b = load(os.path.join(work, "src", "spec", "render-budget.json"), {}) or {}
    frames_dir = os.path.join(work, "out", "frames")
    checks = []
    if not os.path.isdir(frames_dir):
        report("G-RENDER", "FAIL", [chk("帧目录存在", False)], work)
        return
    files = sorted(f for f in os.listdir(frames_dir) if f.startswith("frame_"))
    start = int(b.get("frame_start", 0))
    end = int(b.get("frame_end", int(b.get("frames", 300)) - 1))
    expect = end - start + 1
    checks.append(chk("帧数完整", len(files) >= expect, f"{len(files)}/{expect}"))

    idx = set()
    for f in files:
        try:
            idx.add(int(f.split("_")[1].split(".")[0]))
        except Exception:
            pass
    missing = [i for i in range(start, end + 1) if i not in idx]
    checks.append(chk("无缺帧", not missing, f"缺 {len(missing)} 帧: {missing[:8]}"))

    small = [f for f in files if os.path.getsize(os.path.join(frames_dir, f)) < 4096]
    checks.append(chk("无零字节/异常小帧", not small, ", ".join(small[:5]) or "全部正常"))

    res = b.get("res") or [1280, 720]
    pct = int(b.get("resolution_percentage", 100))
    want = (res[0] * pct // 100, res[1] * pct // 100)
    bad_res = []
    for f in files[::max(1, len(files) // 12)]:
        s = png_size(os.path.join(frames_dir, f))
        if s and s != want:
            bad_res.append(f"{f}={s}")
    checks.append(chk("分辨率一致", not bad_res, "; ".join(bad_res[:3]) or f"抽样均为 {want}"))

    summ = load(os.path.join(work, "out", "render-summary.json"), {}) or {}
    if summ:
        checks.append(chk("有实测渲染耗时", summ.get("avg_frame_s", 0) > 0,
                          f"平均 {summ.get('avg_frame_s')}s/帧，最长 {summ.get('max_frame_s')}s"))

    mp4 = os.path.join(work, "out", "final.mp4")
    checks.append(chk("成片存在", os.path.exists(mp4),
                      f"{os.path.getsize(mp4)/1024/1024:.1f} MB" if os.path.exists(mp4) else "未编码"))

    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-RENDER", verdict, checks, work)


if __name__ == "__main__":
    main()