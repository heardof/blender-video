# -*- coding: utf-8 -*-
"""分块渲染器：断点续渲 + 逐帧计时 + 预算实测。

用法：
  blender -b out/scene.blend -P render_frames.py -- <项目目录> [--start N] [--end N] [--chunk 20] [--skip-existing]

为什么要分块：
  CPU 软渲染一支 300 帧的片子可能跑几小时。一次性 animation=True 中断即全废。
  分块 + 已存在跳过 = 任何时候被打断都能接着渲，且能实时汇报进度与剩余时间。
"""
import os
import sys
import json
import time
import bpy


def argv_after_ddash():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def main():
    args = argv_after_ddash()
    work = os.path.abspath(args[0]) if args else os.getcwd()
    sc = bpy.context.scene

    def opt(name, default):
        return args[args.index(name) + 1] if name in args else default

    start = int(opt("--start", sc.frame_start))
    end = int(opt("--end", sc.frame_end))
    skip = "--skip-existing" in args
    fmt = (sc.render.image_settings.file_format or "PNG").lower()
    ext = {"png": "png", "jpeg": "jpg", "open_exr": "exr", "tiff": "tif"}.get(fmt, "png")

    frames_dir = os.path.join(work, "out", "frames")
    os.makedirs(frames_dir, exist_ok=True)

    # 持久化数据在分块渲染里必须开，否则每帧重建 BVH
    sc.render.use_persistent_data = True

    log_path = os.path.join(work, "out", "render-log.jsonl")
    done, skipped, times = 0, 0, []
    t_all = time.time()
    with open(log_path, "a", encoding="utf-8") as log:
        for f in range(start, end + 1):
            path = os.path.join(frames_dir, f"frame_{f:04d}.{ext}")
            if skip and os.path.exists(path) and os.path.getsize(path) > 1024:
                skipped += 1
                continue
            sc.frame_set(f)
            sc.render.filepath = path
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            dt = time.time() - t0
            times.append(dt)
            done += 1
            avg = sum(times) / len(times)
            remain = (end - f) * avg
            rec = {"frame": f, "seconds": round(dt, 3), "bytes": os.path.getsize(path),
                   "avg_s": round(avg, 3), "eta_min": round(remain / 60, 2)}
            log.write(json.dumps(rec) + "\n"); log.flush()
            print("FRAME_JSON=" + json.dumps(rec), flush=True)

    total = time.time() - t_all
    summary = {"start": start, "end": end, "rendered": done, "skipped": skipped,
               "total_s": round(total, 2),
               "avg_frame_s": round(sum(times) / len(times), 3) if times else 0,
               "max_frame_s": round(max(times), 3) if times else 0,
               "res": [sc.render.resolution_x, sc.render.resolution_y],
               "samples": getattr(sc.cycles, "samples", 0),
               "frames_dir": frames_dir}
    with open(os.path.join(work, "out", "render-summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("RENDER_SUMMARY=" + json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()