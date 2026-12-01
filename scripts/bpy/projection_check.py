# -*- coding: utf-8 -*-
"""投影预检：渲染前算出关键元素在画面里的真实像素尺寸与入画状态。

用法：
  blender -b out/scene.blend -P projection_check.py -- <项目目录> [--frames 0,30,60,89]

这道闸门解决的是 WebGL 时代反复踩的坑：
  「水面只剩一条薄带」「人物变成 6px 的点」「前景一棵树挡掉半个画面」——
  这些都能在渲染前用针孔投影算出来，不该渲完几小时才发现。
"""
import os
import sys
import json
import math
import bpy
from bpy_extras.object_utils import world_to_camera_view


def argv_after_ddash():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def main():
    args = argv_after_ddash()
    work = os.path.abspath(args[0]) if args else os.getcwd()
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        raise SystemExit("场景没有相机")

    if "--frames" in args:
        frames = [int(x) for x in args[args.index("--frames") + 1].split(",")]
    else:
        a, b = sc.frame_start, sc.frame_end
        frames = sorted({a, a + (b - a) // 3, a + 2 * (b - a) // 3, b})

    rx = sc.render.resolution_x * sc.render.resolution_percentage // 100
    ry = sc.render.resolution_y * sc.render.resolution_percentage // 100

    out = {"res": [rx, ry], "lens_mm": cam.data.lens, "sensor_mm": cam.data.sensor_width,
           "frames": frames, "elements": [], "blockers": []}

    # 关注对象：有 element_id 的，或按名字前缀分组的散布
    groups = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.hide_render:
            continue
        eid = ob.get("_element_id")
        if eid:
            groups.setdefault(eid, []).append(ob)
        else:
            pre = ob.name.rsplit("_", 1)[0] if "_" in ob.name else ob.name
            groups.setdefault(pre, []).append(ob)

    for f in frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        for gid, obs in groups.items():
            heights, depths, inframe = [], [], 0
            for ob in obs:
                co = world_to_camera_view(sc, cam, ob.matrix_world.translation)
                if co.z <= 0:
                    continue
                depths.append(co.z)
                visible = 0 <= co.x <= 1 and 0 <= co.y <= 1
                if visible:
                    inframe += 1
                bb = [ob.matrix_world @ __import__("mathutils").Vector(c) for c in ob.bound_box]
                # 屏幕空间跨度：把 8 个角点 + 6 个面中心 + 体中心逐个投影，取纵向极值。
                # 不能只用世界 Z 高度——水面/地面是水平面，Z 高度≈0，
                # 那样算出来永远接近 0px，闸门就抓不到「水面只剩一条带」。
                # 也不能只用 8 个角点——超宽物体（江面 x=±110）的角点横向张角极大，
                # 透视下纵向投影会失真；补上面中心才拿得到真实跨度。
                pts = list(bb)
                for i in range(3):
                    for a in (0.0, 1.0):
                        idx = [k for k in range(8) if ((k >> (2 - i)) & 1) == int(a)]
                        m = [0.0, 0.0, 0.0]
                        for k in idx:
                            for c in range(3):
                                m[c] += bb[k][c] / len(idx)
                        pts.append(__import__("mathutils").Vector(m))
                ys = []
                for p in pts:
                    c2 = world_to_camera_view(sc, cam, p)
                    if c2.z > 0:
                        ys.append(min(max(c2.y, 0.0), 1.0))
                px = (max(ys) - min(ys)) * ry if len(ys) >= 2 else 0.0
                # 只统计真正入画的实例：画面外的人再大也不该算进「观众看得见的人物尺寸」
                if visible:
                    heights.append(px)
            if not heights:
                continue
            out["elements"].append({
                "id": gid, "frame": f, "count": len(obs), "in_frame": inframe,
                "px_height_max": round(max(heights), 2),
                "px_height_med": round(sorted(heights)[len(heights) // 2], 2),
                "px_height_min": round(min(heights), 2),
                "depth_min": round(min(depths), 2),
            })

    # 前景遮挡：画面中心区域里距离相机很近的大物体
    for f in frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        for ob in bpy.data.objects:
            if ob.type != 'MESH' or ob.hide_render:
                continue
            co = world_to_camera_view(sc, cam, ob.matrix_world.translation)
            if co.z <= 0 or co.z > 12:
                continue
            if not (0.15 <= co.x <= 0.85 and 0.15 <= co.y <= 0.85):
                continue
            bb = [ob.matrix_world @ __import__("mathutils").Vector(c) for c in ob.bound_box]
            ys = []
            for p in bb:
                c2 = world_to_camera_view(sc, cam, p)
                if c2.z > 0:
                    ys.append(min(max(c2.y, 0.0), 1.0))
            px = (max(ys) - min(ys)) * ry if len(ys) >= 2 else 0.0
            if px > ry * 0.35:
                out["blockers"].append({"name": ob.name, "frame": f,
                                        "depth": round(co.z, 2), "px_height": round(px, 1)})

    p = os.path.join(work, "src", "projection-report.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2)
    print("PROJECTION_JSON=" + json.dumps({"out": p, "groups": len(groups),
                                          "blockers": len(out["blockers"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()