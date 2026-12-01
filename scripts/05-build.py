# -*- coding: utf-8 -*-
"""第5步：从规格生成真实 .blend，导出场景图，跑构图预检与画面闸门。

用法：
  python3 scripts/05-build.py <项目目录> [--frame N] [--no-preview] [--gates]

流程：
  build_scene.py  → out/scene.blend + src/build-report.json
  inspect_scene.py→ src/scene-graph.json（全部闸门的事实源）
  projection_check.py → src/projection-report.json（渲染前算像素尺寸）
  [--frame N] 渲一帧到 out/preview_NNNN.png
  [--gates] 跑 G-ELEM-LAND / G-SCENE / G-LOOKDEV / G-REAL / G-CLOCK / G-ASSET-USE / G-FRAME
"""
import os
import sys
import json
import subprocess

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from blender_env import find_blender, run_blender, pick_line, install_hint

GATES = ["11-landing-audit", "20-scene-audit", "22-lookdev-audit", "19-asset-realism",
         "14-clock-audit", "12-asset-usage-audit", "24-projection-audit"]


def main():
    args = sys.argv[1:]
    pos = [a for a in args if not a.startswith("--")]
    if not pos:
        raise SystemExit("用法: python3 scripts/05-build.py <项目目录> [--frame N] [--gates]")
    work = os.path.abspath(pos[0])
    exe = find_blender([work, os.path.dirname(work), os.getcwd()])
    if not exe:
        raise SystemExit("找不到 Blender。安装命令：\n" + install_hint(os.path.join(work, "tools")))
    bpy_dir = os.path.join(HERE, "bpy")
    blend = os.path.join(work, "out", "scene.blend")

    print(">>> 1/4 构建场景")
    r = run_blender(exe, os.path.join(bpy_dir, "build_scene.py"), [work])
    line = pick_line(r.stdout, "BUILD_JSON=")
    if not line:
        print(r.stdout[-3000:]); print(r.stderr[-2000:])
        raise SystemExit("构建失败")
    info = json.loads(line)
    print("   ", json.dumps(info, ensure_ascii=False))
    if info.get("blocked"):
        print("    !! BLOCKED 元素必须查明原因，见 src/build-report.json")

    print(">>> 2/4 导出真实场景图")
    r = run_blender(exe, os.path.join(bpy_dir, "inspect_scene.py"),
                    [os.path.join(work, "src", "scene-graph.json")], blend=blend)
    print("   ", pick_line(r.stdout, "INSPECT_JSON=") or r.stdout[-500:])

    print(">>> 3/4 构图投影预检")
    r = run_blender(exe, os.path.join(bpy_dir, "projection_check.py"), [work], blend=blend)
    print("   ", pick_line(r.stdout, "PROJECTION_JSON=") or r.stdout[-500:])

    if "--frame" in args:
        f = int(args[args.index("--frame") + 1])
        print(f">>> 4/4 渲染验证帧 {f}")
        outp = os.path.join(work, "out", f"preview_{f:04d}.png")
        r = run_blender(exe, os.path.join(bpy_dir, "render_frames.py"),
                        [work, "--start", f, "--end", f], blend=blend)
        print("   ", pick_line(r.stdout, "FRAME_JSON=") or r.stdout[-500:])
        src = os.path.join(work, "out", "frames", f"frame_{f:04d}.png")
        if os.path.exists(src):
            import shutil
            shutil.copy2(src, outp)
            print("    预览:", outp)
    else:
        print(">>> 4/4 跳过预览渲染（加 --frame N 渲一帧）")

    if "--gates" in args:
        print("\n>>> 机器闸门")
        fails = []
        for g in GATES:
            p = os.path.join(HERE, g + ".py")
            if not os.path.exists(p):
                continue
            rr = subprocess.run([sys.executable, p, work], capture_output=True, text=True)
            print(rr.stdout.strip())
            if ": FAIL" in rr.stdout:
                fails.append(g)
        print("\n闸门汇总:", "全部通过" if not fails else "FAIL → " + ", ".join(fails))
        return 1 if fails else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())