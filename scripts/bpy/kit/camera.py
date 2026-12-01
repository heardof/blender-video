# -*- coding: utf-8 -*-
"""摄影：真实相机参数（mm 焦距 / 传感器 / f 光圈）+ 关键帧运镜 + 景深。

对应 references/CAMERA-MOTION.md。
禁止只写「镜头推进」四个字：必须给关键帧表与缓动，构建器逐帧烘成可 seek 动画。
"""
import math
import bpy
from .core import bake_eased_keys, set_interpolation, ease
from .world_light import aim_at


def make_camera(spec, frames=300):
    spec = spec or {}
    cd = bpy.data.cameras.new(spec.get("id", "Cam"))
    cd.lens = float(spec.get("lens_mm", 45.0))
    cd.sensor_width = float(spec.get("sensor_mm", 36.0))
    cd.sensor_fit = 'HORIZONTAL'
    cd.clip_start = float((spec.get("clip") or [0.1, 3000])[0])
    cd.clip_end = float((spec.get("clip") or [0.1, 3000])[1])
    cd.shift_x = float(spec.get("shift_x", 0.0))
    cd.shift_y = float(spec.get("shift_y", 0.0))

    dof = spec.get("dof") or {}
    cd.dof.use_dof = bool(dof.get("enabled", False))
    if cd.dof.use_dof:
        cd.dof.aperture_fstop = float(dof.get("fstop", 2.8))
        cd.dof.aperture_blades = int(dof.get("blades", 7))
        cd.dof.focus_distance = float(dof.get("focus_distance", 20.0))

    cam = bpy.data.objects.new(spec.get("id", "Cam"), cd)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    keys = spec.get("keys") or []
    if not keys:
        keys = [{"frame": 0, "loc": [0, -20, 1.78], "look_at": [0, 0, 2], "lens_mm": cd.lens}]
    _apply_keys(cam, keys, frames)

    # 焦点拉动
    fk = dof.get("focus_keys")
    if cd.dof.use_dof and fk:
        ks = [{"frame": k["frame"], "value": float(k["distance"]), "ease": k.get("ease", "linear")}
              for k in fk]
        bake_eased_keys(cd, "dof.focus_distance", ks, samples_per_seg=6)
    return cam


def _apply_keys(cam, keys, frames):
    """把 {frame, loc, look_at, lens_mm, ease, roll_deg} 烘成密集关键帧。

    朝向用 look_at 反解欧拉角再插值，避免四元数翻转导致的甩镜。
    """
    from mathutils import Vector
    cd = cam.data
    loc_keys, lens_keys = [], []
    rot_samples = []
    for k in keys:
        f = float(k["frame"])
        loc = [float(v) for v in (k.get("loc") or [0, -20, 1.78])]
        cam.location = loc
        if k.get("look_at") is not None:
            aim_at(cam, k["look_at"])
        elif k.get("rot") is not None:
            cam.rotation_euler = tuple(math.radians(float(v)) for v in k["rot"])
        rot = list(cam.rotation_euler)
        rot_samples.append({"frame": f, "rot": rot, "ease": k.get("ease", "linear")})
        loc_keys.append({"frame": f, "value": loc, "ease": k.get("ease", "linear")})
        lens_keys.append({"frame": f, "value": float(k.get("lens_mm", cd.lens)),
                          "ease": k.get("ease", "linear")})

    bake_eased_keys(cam, "location", loc_keys, samples_per_seg=10)
    if len(set(round(x["value"], 4) for x in lens_keys)) > 1:
        bake_eased_keys(cd, "lens", lens_keys, samples_per_seg=6)

    # 旋转：逐段按缓动采样，欧拉角取最短路径
    for i in range(len(rot_samples) - 1):
        a, b = rot_samples[i], rot_samples[i + 1]
        f0, f1 = a["frame"], b["frame"]
        n = 10
        for s in range(n + 1):
            if i > 0 and s == 0:
                continue
            u = s / n
            w = ease(b.get("ease", "linear"), u)
            rot = []
            for j in range(3):
                d = b["rot"][j] - a["rot"][j]
                while d > math.pi:
                    d -= 2 * math.pi
                while d < -math.pi:
                    d += 2 * math.pi
                rot.append(a["rot"][j] + d * w)
            cam.rotation_euler = rot
            cam.keyframe_insert("rotation_euler", frame=f0 + (f1 - f0) * u)
    if len(rot_samples) == 1:
        cam.rotation_euler = rot_samples[0]["rot"]
        cam.keyframe_insert("rotation_euler", frame=rot_samples[0]["frame"])
    set_interpolation(cam, "LINEAR")


def fov_from_lens(lens_mm, sensor_mm=36.0):
    """水平视场角（度），供摄影指导与置景核对构图。"""
    return math.degrees(2 * math.atan(sensor_mm / (2 * float(lens_mm))))


def lens_for_fov(fov_deg, sensor_mm=36.0):
    return sensor_mm / (2 * math.tan(math.radians(float(fov_deg)) / 2))


def projected_height_px(obj_height_m, distance_m, lens_mm, res_y, sensor_mm=36.0, sensor_fit='HORIZONTAL', res_x=1280):
    """针孔投影：物体在画面里的像素高度。

    这是 Three.js 时代反复踩坑的地方（水面只剩薄带 / 人变成 6px 的点）。
    现在写进构建器：置景与摄影规格必须先过这道预检，再渲染。
    """
    if distance_m <= 0:
        return 0.0
    if sensor_fit == 'HORIZONTAL':
        sensor_y = sensor_mm * res_y / res_x
    else:
        sensor_y = sensor_mm
    return (obj_height_m * lens_mm / (sensor_y * distance_m)) * res_y