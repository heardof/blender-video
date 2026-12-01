# -*- coding: utf-8 -*-
"""G-FRAME：构图预检。关键元素像素高度达标 + 无前景遮挡。

阈值（可在 src/spec/frame-targets.json 覆盖）：
  hero   ≥120px    英雄主体必须读得出结构
  person ≥40px     低于 40px 观众就「看不见人」
  water  ≥95px     低于 95px 水面就只是一条带
  blocker 距相机 <12m 且占画面高 >35% 判为遮挡
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, load, report, chk

DEFAULT = {"hero": 0.33, "person": 0.11, "water": 0.26, "blocker_ratio": 0.35}


def _need(targets, key, res_h):
    """比例阈值 → 像素；配置里给 >1 的数则按像素直接用。

    阈值按画面高度的比例给，不写死像素 —— 640x360 与 1920x1080 用同一套判据，
    否则低分辨率项目要么被误杀、要么被人悄悄放宽。
    """
    v = targets.get(key)
    if v is None:
        v = DEFAULT[key]
    return v if v > 1 else round(v * res_h)


def main():
    work = work_of(sys.argv)
    p = load(os.path.join(work, "src", "projection-report.json"))
    if p is None:
        report("G-FRAME", "FAIL",
               [chk("projection-report 存在", False,
                    "先跑 blender -b out/scene.blend -P scripts/bpy/projection_check.py -- <work>")], work)
        return
    targets = load(os.path.join(work, "src", "spec", "frame-targets.json"), {}) or {}
    checks = []
    els = p.get("elements", [])
    res_h = int((p.get("res") or [640, 360])[1])

    persons = [e for e in els if e["id"].startswith(("crowd", "people", "person"))]
    if persons:
        need = _need(targets, "person", res_h)
        worst = min(e["px_height_med"] for e in persons)
        checks.append(chk(f"人物中位像素高 ≥{need}px（{need/res_h:.0%} 画高）",
                          worst >= need, f"最差 {worst}px"))
        vis = sum(e["in_frame"] for e in persons)
        checks.append(chk("有人物入画", vis > 0, f"入画人次 {vis}"))

    waters = [e for e in els if any(k in e["id"].lower() for k in ("water", "river", "sea", "江", "湖"))]
    if waters:
        need = _need(targets, "water", res_h)
        worst = min(e["px_height_max"] for e in waters)
        checks.append(chk(f"水面像素高 ≥{need}px（{need/res_h:.0%} 画高）",
                          worst >= need, f"最差 {worst}px"))

    heroes = [e for e in els if e["id"] in ("tower",) or "tower" in e["id"].lower()]
    if heroes:
        need = _need(targets, "hero", res_h)
        best = max(e["px_height_max"] for e in heroes)
        checks.append(chk(f"英雄主体像素高 ≥{need}px（{need/res_h:.0%} 画高）",
                          best >= need, f"最大 {best}px"))

    bl = p.get("blockers", [])
    checks.append(chk("无前景遮挡物", not bl,
                      "; ".join(f"{b['name']}@f{b['frame']} {b['px_height']}px/{b['depth']}m"
                                for b in bl[:4]) or "画面中心无近距大物体"))

    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-FRAME", verdict, checks, work)


if __name__ == "__main__":
    main()