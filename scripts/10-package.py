# -*- coding: utf-8 -*-
"""第8步收尾：把项目打包成可复现的 zip。

用法：
  python3 scripts/10-package.py <项目目录> [--out 输出zip] [--with-frames] [--no-blend]

默认收录：七份规格 / scene.blend / 成片 / 全部报告与闸门记录 / 素材 / 脚本副本。
默认不收帧序列（体积大且可由 .blend + 规格复现）；--with-frames 才收。
"""
import os
import sys
import json
import zipfile
import time

sys.stdout.reconfigure(encoding="utf-8")


def human(n):
    for u in ["B", "KB", "MB", "GB"]:
        if n < 1024 or u == "GB":
            return f"{n:.1f}{u}"
        n /= 1024.0


def collect(work, with_frames, with_blend):
    keep_files, keep_dirs = [], []
    for rel in ["ISOLATION.md", "README.md"]:
        p = os.path.join(work, rel)
        if os.path.isfile(p):
            keep_files.append(rel)
    for d in ["src/spec", "src/gates", "src/team-briefs", "src/team-reports",
              "config", "public", "scripts", "references", "templates"]:
        if os.path.isdir(os.path.join(work, d)):
            keep_dirs.append(d)
    for rel in ["src/build-report.json", "src/scene-graph.json", "src/projection-report.json",
                "src/isolation-report.json", "src/plan.json", "src/subtitles.json",
                "src/screen-text.json", "src/inspection-log.json",
                "out/render-summary.json", "out/render-log.jsonl", "out/render-report.json",
                "out/final.mp4", "out/cover.jpg"]:
        if os.path.isfile(os.path.join(work, rel)):
            keep_files.append(rel)
    if with_blend and os.path.isfile(os.path.join(work, "out", "scene.blend")):
        keep_files.append("out/scene.blend")
    if with_frames and os.path.isdir(os.path.join(work, "out", "frames")):
        keep_dirs.append("out/frames")
    if os.path.isdir(os.path.join(work, "out", "cache")):
        keep_dirs.append("out/cache")
    return keep_files, keep_dirs


def main():
    a = sys.argv[1:]
    pos = [x for x in a if not x.startswith("--")]
    if not pos:
        raise SystemExit(__doc__)
    work = os.path.abspath(pos[0])
    if not os.path.isdir(work):
        raise SystemExit(f"项目目录不存在: {work}")
    with_frames = "--with-frames" in a
    with_blend = "--no-blend" not in a
    out = None
    if "--out" in a:
        out = a[a.index("--out") + 1]
    if not out:
        out = os.path.join(os.path.dirname(work),
                           os.path.basename(work) + "-package.zip")

    keep_files, keep_dirs = collect(work, with_frames, with_blend)
    n, total = 0, 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for rel in keep_files:
            p = os.path.join(work, rel)
            z.write(p, rel)
            n += 1
            total += os.path.getsize(p)
        for d in keep_dirs:
            root = os.path.join(work, d)
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [x for x in dirnames if x != "__pycache__"]
                for fn in filenames:
                    if fn.endswith((".pyc", ".blend1")):
                        continue
                    p = os.path.join(dirpath, fn)
                    rel = os.path.relpath(p, work)
                    z.write(p, rel)
                    n += 1
                    total += os.path.getsize(p)
        manifest = {
            "project": os.path.basename(work),
            "engine": "blender-4.5-lts / cycles",
            "packed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "files": n, "raw_bytes": total,
            "with_frames": with_frames, "with_blend": with_blend,
            "reproduce": "解压后：python3 scripts/05-build.py . --frame 45 --gates",
        }
        z.writestr("PACKAGE-MANIFEST.json",
                   json.dumps(manifest, ensure_ascii=False, indent=2))

    size = os.path.getsize(out)
    report = dict(manifest, zip=out, zip_bytes=size, zip_human=human(size))
    rp = os.path.join(work, "out", "package-report.json")
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    json.dump(report, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\n>>> 已打包：{out}（{human(size)}，{n} 个文件）")
    if not with_blend:
        print(">>> 注意：未收录 scene.blend，需重跑构建器复现场景。")


if __name__ == "__main__":
    main()