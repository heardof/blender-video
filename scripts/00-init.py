# -*- coding: utf-8 -*-
"""第0步：Blender 视频项目隔离器。

用法：
  python3 scripts/00-init.py <主题名> [--dir 路径] [--duration 秒] [--title 片名]
                            [--profile draft|preview|final] [--res 1280x720] [--fps 30]

产出目录：
  <项目>/
    ├── config/            本视频专属配置（含专家团登记表副本）
    ├── src/spec/          六份数值规格（专家产出，构建器输入）
    ├── src/team-briefs/   专家任务书
    ├── src/team-reports/  专家交付报告
    ├── public/            素材（models/textures/hdri/voice/audio）
    ├── scripts/           工具脚本副本（含 bpy/）
    ├── out/               scene.blend / frames / final.mp4
    └── ISOLATION.md
"""
import os
import json
import shutil
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.normpath(os.path.join(HERE, ".."))

PROFILES = {
    "draft":   {"res": [640, 360],  "samples": 16, "adaptive_threshold": 0.12, "motion_blur": False},
    "preview": {"res": [960, 540],  "samples": 24, "adaptive_threshold": 0.08, "motion_blur": True},
    "final":   {"res": [1280, 720], "samples": 48, "adaptive_threshold": 0.05, "motion_blur": True},
}


def make_project(topic, target=None, duration=10, title=None, profile="preview",
                 res=None, fps=30, audience=None):
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in topic).strip("-")[:40] or "video"
    if not target:
        workspace = os.environ.get("DSH_WORKSPACE") or os.getcwd()
        target = os.path.join(workspace, "videos", f"{time.strftime('%Y%m%d-%H%M%S')}-{safe}")
    target = os.path.abspath(target)

    for d in ["config", "src/spec", "src/team-briefs", "src/team-reports", "src/gates",
              "public/models", "public/textures", "public/hdri", "public/voice", "public/audio",
              "scripts", "out/frames", "research"]:
        os.makedirs(os.path.join(target, d), exist_ok=True)

    for name in ["config", "scripts", "templates", "references"]:
        src = os.path.join(BASE, name)
        if os.path.isdir(src):
            dst = os.path.join(target, name)
            if os.path.exists(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))

    p = PROFILES.get(profile, PROFILES["preview"])
    if res:
        w, h = res.lower().split("x")
        p = dict(p, res=[int(w), int(h)])
    frames = int(round(duration * fps))

    conf_path = os.path.join(target, "config", "theme.json")
    conf = json.load(open(conf_path, encoding="utf-8")) if os.path.exists(conf_path) else {}
    conf["_runtime"] = {"workdir": target, "topic": topic, "engine": "blender",
                        "createdAt": time.strftime("%Y-%m-%d %H:%M:%S"), "isolated": True}
    s1 = conf.setdefault("step1_主题", {})
    s1.update({"topic": topic, "videoTitle": title or topic, "totalDurationTarget": duration})
    if audience:
        s1["targetAudience"] = audience
    conf.setdefault("step2_内容", {})
    json.dump(conf, open(conf_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    budget = {
        "engine": "CYCLES", "device": "CPU", "profile": profile,
        "res": p["res"], "fps": fps, "frames": frames,
        "frame_start": 0, "frame_end": frames - 1,
        "samples": p["samples"], "adaptive": True,
        "adaptive_threshold": p["adaptive_threshold"], "adaptive_min_samples": 6,
        "denoise": True, "denoiser": "OPENIMAGEDENOISE",
        "max_bounces": 6, "diffuse_bounces": 3, "glossy_bounces": 4, "transmission_bounces": 6,
        "caustics_reflective": False, "caustics_refractive": False,
        "seed": 7, "clamp_indirect": 8.0, "filter_glossy": 0.6,
        "persistent_data": True,
        "motion_blur": {"enabled": p["motion_blur"], "shutter": 0.45},
        "format": "PNG",
    }
    json.dump(budget, open(os.path.join(target, "src", "spec", "render-budget.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=2)

    # 规格骨架：专家往里填数值，构建器只认这些文件
    skeletons = {
        "scene-manifest": {"seed": 7, "unit_scale": 1.0, "camera_corridor": [], "elements": [], "scatters": []},
        "material-spec": {"materials": [], "facades": []},
        "light-plan": {"world": {"hdri": None, "use_sky": True, "strength": 0.4},
                       "view_transform": "AgX", "exposure": 0.0, "lights": []},
        "camera-plan": {"camera": {"lens_mm": 35, "sensor_mm": 36,
                                   "dof": {"enabled": False}, "keys": []}},
        "post-stack": {"nodes": [{"type": "GLARE", "mode": "FOG_GLOW", "threshold": 0.9,
                                  "size": 7, "mix": -0.78}]},
        "fx-spec": {"atmosphere": {"enabled": False}, "sims": []},
    }
    for name, body in skeletons.items():
        fp = os.path.join(target, "src", "spec", name + ".json")
        if not os.path.exists(fp):
            json.dump(body, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    with open(os.path.join(target, "ISOLATION.md"), "w", encoding="utf-8") as f:
        f.write(f"# 视频项目隔离声明\n\n主题：{topic}\n引擎：Blender 4.5 LTS / Cycles\n"
                f"创建：{conf['_runtime']['createdAt']}\n档位：{profile} {p['res']} {frames}帧\n\n"
                f"本目录完全独立：src/spec 数值规格 / public 素材 / out 产物，不与其他视频共享。\n"
                f"场景由 scripts/bpy/build_scene.py 从规格确定性生成，禁止手改场景代码。\n")

    report = {"workdir": target, "topic": topic, "engine": "blender", "profile": profile,
              "res": p["res"], "fps": fps, "frames": frames, "duration_s": duration,
              "specs": sorted(os.listdir(os.path.join(target, "src", "spec")))}
    json.dump(report, open(os.path.join(target, "src", "isolation-report.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\n>>> 独立 Blender 视频项目已建：{target}")
    return target


def main():
    a = sys.argv[1:]
    topic, target, title, audience, res = "新视频", None, None, None, None
    duration, fps, profile = 10, 30, "preview"
    i = 0
    while i < len(a):
        k = a[i]
        if k == "--dir":
            target = a[i + 1]; i += 2
        elif k == "--duration":
            duration = float(a[i + 1]); i += 2
        elif k == "--title":
            title = a[i + 1]; i += 2
        elif k == "--audience":
            audience = a[i + 1]; i += 2
        elif k == "--profile":
            profile = a[i + 1]; i += 2
        elif k == "--res":
            res = a[i + 1]; i += 2
        elif k == "--fps":
            fps = int(a[i + 1]); i += 2
        else:
            topic = k; i += 1
    make_project(topic, target, duration, title, profile, res, fps, audience)


if __name__ == "__main__":
    main()