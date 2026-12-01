# -*- coding: utf-8 -*-
"""第8步：分块渲染 → ffmpeg 成片 → 交付闸门。

用法：
  python3 scripts/07-export.py <项目目录> [--start N] [--end N] [--resume] [--encode-only] [--quality 20]

安全：启动前检查残留渲染进程，避免两个进程同时写同一个 frames 目录互相覆盖。
"""
import os
import sys
import json
import shutil
import subprocess

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from blender_env import find_blender, run_blender, pick_line, install_hint


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except Exception:
        raise SystemExit("找不到 ffmpeg")


def running_renders():
    try:
        out = subprocess.run(["ps", "-eo", "pid,cmd"], capture_output=True, text=True).stdout
        return [l.strip() for l in out.splitlines()
                if "render_frames.py" in l and "grep" not in l]
    except Exception:
        return []


def main():
    args = sys.argv[1:]
    pos = [a for a in args if not a.startswith("--")]
    if not pos:
        raise SystemExit("用法: python3 scripts/07-export.py <项目目录> [--resume] [--encode-only]")
    work = os.path.abspath(pos[0])
    b = json.load(open(os.path.join(work, "src", "spec", "render-budget.json"), encoding="utf-8"))
    blend = os.path.join(work, "out", "scene.blend")
    ffmpeg = find_ffmpeg()
    frames_dir = os.path.join(work, "out", "frames")
    os.makedirs(frames_dir, exist_ok=True)

    if "--encode-only" not in args:
        exe = find_blender([work, os.path.dirname(work), os.getcwd()])
        if not exe:
            raise SystemExit("找不到 Blender。安装命令：\n" + install_hint(os.path.join(work, "tools")))
        busy = running_renders()
        if busy:
            print("!! 已有渲染进程在跑，先停掉再启动，避免互相覆盖帧：")
            for l in busy:
                print("   ", l[:160])
            raise SystemExit(1)
        start = int(args[args.index("--start") + 1]) if "--start" in args else b.get("frame_start", 0)
        end = int(args[args.index("--end") + 1]) if "--end" in args else b.get("frame_end", b["frames"] - 1)
        cmd_args = [work, "--start", start, "--end", end]
        if "--resume" in args:
            cmd_args.append("--skip-existing")
        print(f">>> 分块渲染 {start}–{end}（{end-start+1} 帧，{b['res']}，{b['samples']} 采样）")
        r = run_blender(exe, os.path.join(HERE, "bpy", "render_frames.py"), cmd_args,
                        blend=blend, capture=True)
        summ = pick_line(r.stdout, "RENDER_SUMMARY=")
        if summ:
            print("   ", summ)
        else:
            print(r.stdout[-2500:]); print(r.stderr[-1500:])
            raise SystemExit("渲染失败")

    fps = int(b.get("fps", 30))
    out = os.path.join(work, "out", "final.mp4")
    q = args[args.index("--quality") + 1] if "--quality" in args else "20"
    print(">>> ffmpeg 编码")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps),
           "-i", os.path.join(frames_dir, "frame_%04d.png"),
           "-c:v", "libx264", "-preset", "slow", "-crf", q, "-pix_fmt", "yuv420p"]
    voice = os.path.join(work, "public", "voice", "narration-full.mp3")
    bgm = os.path.join(work, "public", "audio", "bgm.mp3")
    audio = voice if os.path.exists(voice) else (bgm if os.path.exists(bgm) else None)
    if audio:
        cmd += ["-i", audio, "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)

    probe = subprocess.run([ffmpeg, "-i", out], capture_output=True, text=True)
    for line in probe.stderr.splitlines():
        if "Duration" in line or "Stream #" in line:
            print("   ", line.strip())
    print(f">>> 成片：{out}  {os.path.getsize(out)/1024/1024:.2f} MB")

    print("\n>>> 交付闸门")
    for g in ["23-render-audit", "18-motion-audit"]:
        p = os.path.join(HERE, g + ".py")
        if not os.path.exists(p):
            continue
        target = out if g == "18-motion-audit" else work
        rr = subprocess.run([sys.executable, p, target], capture_output=True, text=True)
        print(rr.stdout.strip() or rr.stderr.strip()[:400])
    return 0


if __name__ == "__main__":
    sys.exit(main())