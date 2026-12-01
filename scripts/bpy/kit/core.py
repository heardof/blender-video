# -*- coding: utf-8 -*-
"""确定性基础设施：单位、集合分层、变换、随机、关键帧插值。

铁律：
  1) 禁止 time.time()/datetime/random 无种子 —— 一切随机走 rng(seed)。
  2) 一切动画走 keyframe_insert(frame=...)，由 Blender 的 frame 驱动，天然可 seek。
  3) 场景单位固定 metric / 1.0，Blender 的 1 unit = 1 米，不做双尺度。
"""
import math
import random
import bpy

LAYERS = ["L0_terrain", "L1_hero", "L2_mid", "L3_far", "L4_props",
          "L5_life", "L6_atmos", "L7_scale_ref"]


def reset_scene(unit_scale=1.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = unit_scale
    sc.unit_settings.length_unit = 'METERS'
    return sc


def rng(seed=0):
    """确定性随机源。同一 seed 永远同一序列。"""
    return random.Random(int(seed))


def get_collection(name, parent=None):
    """取或建集合（置景八层 L0–L7 的物理载体）。"""
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def ensure_layers():
    root = bpy.context.scene.collection
    out = {}
    for name in LAYERS:
        out[name] = get_collection(name, root)
    return out


def layer_of(tag):
    """'L1' / 'L1_hero' / 'hero' → 规范集合名。"""
    if not tag:
        return "L4_props"
    t = str(tag).strip()
    for name in LAYERS:
        if t == name or t == name.split("_")[0] or t.lower() == name.split("_", 1)[1]:
            return name
    return "L4_props"


def link_to(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def apply_transform(obj, loc=None, rot_deg=None, scale=None):
    if loc is not None:
        obj.location = tuple(float(v) for v in loc)
    if rot_deg is not None:
        obj.rotation_euler = tuple(math.radians(float(v)) for v in rot_deg)
    if scale is not None:
        s = scale
        if isinstance(s, (int, float)):
            s = [s, s, s]
        obj.scale = tuple(float(v) for v in s)
    return obj


def bbox_world(obj):
    """世界坐标包围盒 (min, max)，用于接地与尺寸校验。"""
    from mathutils import Vector
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = [min(p[i] for p in pts) for i in range(3)]
    mx = [max(p[i] for p in pts) for i in range(3)]
    return mn, mx


def ground_object(obj, mode="sit", z=0.0):
    """接地：sit=底面贴 z；embed=下沉 5%；float=不动。

    Three.js 时代靠人肉算 bbox.min.y，这里由构建器统一执行，漏不掉。
    """
    bpy.context.view_layer.update()
    if mode == "float":
        return obj
    mn, mx = bbox_world(obj)
    h = mx[2] - mn[2]
    target = z - (0.05 * h if mode == "embed" else 0.0)
    obj.location.z += (target - mn[2])
    bpy.context.view_layer.update()
    return obj


def iter_fcurves(action):
    """兼容 Blender 4.4+ 分层 Action 与旧版 Action。"""
    if action is None:
        return []
    try:
        fc = list(action.fcurves)
        if fc:
            return fc
    except Exception:
        pass
    out = []
    for layer in getattr(action, "layers", []):
        for strip in getattr(layer, "strips", []):
            for bag in getattr(strip, "channelbags", []):
                out.extend(list(bag.fcurves))
    return out


def set_interpolation(obj, mode="LINEAR", data_paths=None):
    """统一设置该物体所有关键帧插值。匀速推进必须 LINEAR。"""
    ad = getattr(obj, "animation_data", None)
    if not ad or not ad.action:
        return
    for fc in iter_fcurves(ad.action):
        if data_paths and fc.data_path not in data_paths:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = mode


def smoothstep(x):
    x = max(0.0, min(1.0, float(x)))
    return x * x * (3 - 2 * x)


def ease(name, u):
    """缓动库（与 references/CAMERA-MOTION.md 一一对应）。"""
    u = max(0.0, min(1.0, float(u)))
    n = (name or "linear").lower()
    if n == "linear":
        return u
    if n in ("ease_in", "easein", "quad_in"):
        return u * u
    if n in ("ease_out", "easeout", "quad_out"):
        return 1 - (1 - u) ** 2
    if n in ("ease_in_out", "smooth", "smoothstep"):
        return smoothstep(u)
    if n in ("cubic_in_out",):
        return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
    if n in ("expo_out",):
        return 1.0 if u >= 1 else 1 - 2 ** (-10 * u)
    return u


def bake_eased_keys(obj, data_path, keys, samples_per_seg=8, index=None):
    """把 {frame,value,ease} 稀疏关键帧烘成密集关键帧，实现任意缓动。

    Blender 原生插值只有 BEZIER/LINEAR/CONSTANT 等，
    要做 expo/自定义缓动必须采样烘焙 —— 烘完仍是纯关键帧，可 seek。
    """
    if len(keys) < 2:
        return
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        f0, f1 = float(a["frame"]), float(b["frame"])
        e = b.get("ease", "linear")
        n = max(1, int(samples_per_seg))
        for s in range(n + 1):
            if i > 0 and s == 0:
                continue
            u = s / n
            w = ease(e, u)
            f = f0 + (f1 - f0) * u
            va, vb = a["value"], b["value"]
            if isinstance(va, (list, tuple)):
                val = [va[k] + (vb[k] - va[k]) * w for k in range(len(va))]
            else:
                val = va + (vb - va) * w
            _assign(obj, data_path, val, index)
            obj.keyframe_insert(data_path=data_path, frame=f,
                                **({"index": index} if index is not None else {}))
    set_interpolation(obj, "LINEAR", [data_path])


def _assign(obj, data_path, val, index):
    """支持点路径（如 dof.focus_distance / cycles.samples）。"""
    parts = data_path.split(".")
    owner = obj
    for p in parts[:-1]:
        owner = getattr(owner, p)
    leaf = parts[-1]
    if index is not None:
        getattr(owner, leaf)[index] = val
    elif isinstance(val, (list, tuple)):
        setattr(owner, leaf, tuple(val))
    else:
        setattr(owner, leaf, val)


def kelvin_to_rgb(k):
    """色温 K → 线性 RGB（Tanner Helland 近似），让 light-plan 能直接写 5000K。"""
    k = max(1000.0, min(40000.0, float(k))) / 100.0
    if k <= 66:
        r = 255.0
        g = 99.4708025861 * math.log(k) - 161.1195681661
        b = 0.0 if k <= 19 else 138.5177312231 * math.log(k - 10) - 305.0447927307
    else:
        r = 329.698727446 * ((k - 60) ** -0.1332047592)
        g = 288.1221695283 * ((k - 60) ** -0.0755148492)
        b = 255.0
    def n(x):
        return max(0.0, min(1.0, x / 255.0))
    # 近似 sRGB → 线性
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(n(r)), lin(n(g)), lin(n(b)))


def hex_to_linear(h):
    """'#RRGGBB' → 线性 RGB（材质 base_color 走 sRGB 输入，必须转换）。"""
    h = str(h).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    v = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v)


def color_of(spec, default=(0.8, 0.8, 0.8)):
    """接受 '#hex' / [r,g,b]（0–1，按 sRGB 解释）/ None。"""
    if spec is None:
        return default
    if isinstance(spec, str):
        return hex_to_linear(spec)
    v = [float(x) for x in spec][:3]
    while len(v) < 3:
        v.append(v[-1] if v else 0.8)
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v)