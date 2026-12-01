# -*- coding: utf-8 -*-
"""世界环境与灯光：HDRI IBL + 三点光 + 色温 + 色彩管理。

对应 references/LIGHTING-WORLD.md。
「画面贵不贵」在这里决定：没有环境反射的金属就是死黑塑料。
"""
import os
import math
import bpy
from .core import color_of, kelvin_to_rgb


def build_world(spec, asset_root=""):
    """spec: {hdri, strength, color, rotation_deg, blur}"""
    spec = spec or {}
    sc = bpy.context.scene
    w = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); out.location = (400, 0)
    bg = nt.nodes.new("ShaderNodeBackground"); bg.location = (160, 0)
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Strength"].default_value = float(spec.get("strength", 0.6))

    hdri = spec.get("hdri")
    path = None
    if hdri:
        path = hdri if os.path.isabs(hdri) else os.path.join(asset_root, hdri)
    if path and os.path.exists(path):
        env = nt.nodes.new("ShaderNodeTexEnvironment"); env.location = (-200, 0)
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = 'Linear Rec.709' if path.lower().endswith(('.hdr', '.exr')) else 'sRGB'
        env.image = img
        tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-620, 0)
        mp = nt.nodes.new("ShaderNodeMapping"); mp.location = (-420, 0)
        mp.inputs["Rotation"].default_value[2] = math.radians(float(spec.get("rotation_deg", 0.0)))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        w["_hdri"] = os.path.basename(path)
    else:
        # 无 HDRI 时用程序化天空渐变，仍然给金属提供可反射的环境
        sky = nt.nodes.new("ShaderNodeTexSky"); sky.location = (-200, -220)
        try:
            sky.sky_type = 'NISHITA'
            sky.sun_elevation = math.radians(float(spec.get("sun_elevation_deg", 4.0)))
            sky.sun_rotation = math.radians(float(spec.get("sun_rotation_deg", 140.0)))
            sky.sun_intensity = float(spec.get("sun_intensity", 0.35))
            sky.altitude = float(spec.get("altitude_m", 20.0))
            sky.air_density = float(spec.get("air_density", 1.4))
            sky.dust_density = float(spec.get("dust_density", 3.0))
        except Exception:
            pass
        if spec.get("use_sky", True):
            nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
            w["_hdri"] = "procedural_sky"
        else:
            bg.inputs["Color"].default_value = tuple(color_of(spec.get("color", "#0b1220"))) + (1.0,)
            w["_hdri"] = "flat_color"
    return w


def add_light(spec):
    """spec: {id, type, energy, size, color|temperature, loc, rot(deg), target, spot_size, blend}"""
    lid = spec.get("id") or "light"
    ltype = (spec.get("type") or "AREA").upper()
    ld = bpy.data.lights.new(lid, ltype)
    ld.energy = float(spec.get("energy", 500.0))
    if spec.get("temperature"):
        ld.color = kelvin_to_rgb(spec["temperature"])
    else:
        ld.color = color_of(spec.get("color", "#ffffff"), (1, 1, 1))
    if ltype == 'AREA':
        shape = (spec.get("shape") or "RECTANGLE").upper()
        ld.shape = shape
        ld.size = float(spec.get("size", 5.0))
        if shape in ('RECTANGLE', 'ELLIPSE'):
            ld.size_y = float(spec.get("size_y", spec.get("size", 5.0)))
    elif ltype == 'POINT':
        ld.shadow_soft_size = float(spec.get("size", 0.5))
    elif ltype == 'SUN':
        ld.angle = math.radians(float(spec.get("angle_deg", 0.53)))
    elif ltype == 'SPOT':
        ld.spot_size = math.radians(float(spec.get("spot_size_deg", 45.0)))
        ld.spot_blend = float(spec.get("blend", 0.25))
        ld.shadow_soft_size = float(spec.get("size", 0.3))
    ld.use_shadow = bool(spec.get("shadow", True))

    ob = bpy.data.objects.new(lid, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = tuple(float(v) for v in (spec.get("loc") or [4, -4, 6]))
    if spec.get("target") is not None:
        aim_at(ob, spec["target"])
    else:
        ob.rotation_euler = tuple(math.radians(float(v)) for v in (spec.get("rot") or [0, 0, 0]))
    if spec.get("collection"):
        from .core import get_collection, link_to
        link_to(ob, get_collection(spec["collection"]))
    ob["_light_spec"] = lid
    return ob


def aim_at(obj, target):
    """让物体 -Z 轴指向 target（灯与相机通用）。"""
    from mathutils import Vector
    d = Vector(target) - obj.location
    if d.length < 1e-9:
        return
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def build_lights(plan, asset_root=""):
    plan = plan or {}
    w = build_world(plan.get("world"), asset_root)
    objs = [add_light(s) for s in (plan.get("lights") or [])]
    sc = bpy.context.scene
    # 色彩管理：AgX 是 4.x 默认，比 Filmic 高光滚降更干净
    try:
        sc.view_settings.view_transform = plan.get("view_transform", "AgX")
    except Exception:
        sc.view_settings.view_transform = 'Standard'
    look = plan.get("look")
    if look:
        try:
            sc.view_settings.look = look
        except Exception:
            pass
    sc.view_settings.exposure = float(plan.get("exposure", 0.0))
    sc.view_settings.gamma = float(plan.get("gamma", 1.0))
    return {"world": w, "lights": objs}


def setup_atmosphere(spec):
    """体积雾 / 世界体积。spec: {enabled, density, color, anisotropy}"""
    if not spec or not spec.get("enabled"):
        return None
    w = bpy.context.scene.world
    nt = w.node_tree
    vol = nt.nodes.new("ShaderNodeVolumePrincipled"); vol.location = (160, -300)
    vol.inputs["Density"].default_value = float(spec.get("density", 0.008))
    vol.inputs["Color"].default_value = tuple(color_of(spec.get("color", "#8fa8c8"))) + (1.0,)
    if "Anisotropy" in vol.inputs:
        vol.inputs["Anisotropy"].default_value = float(spec.get("anisotropy", 0.3))
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_WORLD'), None)
    if out and "Volume" in out.inputs:
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return vol