# -*- coding: utf-8 -*-
"""场景图导出器：把 .blend 的真实状态 dump 成 JSON。

用法：
  blender -b out/scene.blend -P inspect_scene.py -- <输出json> [--frame N]

这是全部机器闸门的**唯一事实源**。
Three.js 时代闸门只能正则解析源码字符串（写了 ≠ 实现了）；
Blender 这里直接问引擎：场景里到底有什么、材质是什么、灯多亮、关键帧在哪。
"""
import os
import sys
import json
import math
import bpy


def argv_after_ddash():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def fcurves_of(action):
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


def anim_of(obj):
    ad = getattr(obj, "animation_data", None)
    if not ad or not ad.action:
        return None
    fcs = fcurves_of(ad.action)
    return {
        "action": ad.action.name,
        "channels": [{"path": f.data_path, "index": f.array_index,
                      "keys": len(f.keyframe_points),
                      "range": [round(f.range()[0], 3), round(f.range()[1], 3)],
                      "interp": sorted({k.interpolation for k in f.keyframe_points})}
                     for f in fcs],
        "drivers": len(getattr(ad, "drivers", [])),
        "nla_tracks": len(getattr(ad, "nla_tracks", [])),
    }


def mat_info(mat):
    if not mat:
        return None
    info = {"name": mat.name, "use_nodes": mat.use_nodes,
            "spec_id": mat.get("_spec_id", ""), "facade_grid": mat.get("_facade_grid", ""),
            "textures": [], "principled": None, "has_emission": False}
    if not mat.use_nodes:
        return info
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            info["textures"].append({"name": n.image.name, "size": list(n.image.size),
                                     "colorspace": n.image.colorspace_settings.name,
                                     "filepath": n.image.filepath})
        if n.type == 'BSDF_PRINCIPLED':
            def gv(*names):
                for nm in names:
                    if nm in n.inputs:
                        v = n.inputs[nm].default_value
                        try:
                            return [round(float(x), 5) for x in v]
                        except TypeError:
                            return round(float(v), 5)
                return None
            info["principled"] = {
                "base_color": gv("Base Color"), "metallic": gv("Metallic"),
                "roughness": gv("Roughness"), "ior": gv("IOR"), "alpha": gv("Alpha"),
                "transmission": gv("Transmission Weight", "Transmission"),
                "coat": gv("Coat Weight", "Clearcoat"),
                "emission_color": gv("Emission Color", "Emission"),
                "emission_strength": gv("Emission Strength"),
                "normal_linked": n.inputs["Normal"].is_linked if "Normal" in n.inputs else False,
                "basecolor_linked": n.inputs["Base Color"].is_linked,
            }
            es = gv("Emission Strength") or 0
            info["has_emission"] = bool(es and es > 0)
    return info


def dump(frame=None):
    sc = bpy.context.scene
    if frame is not None:
        sc.frame_set(int(frame))
    bpy.context.view_layer.update()
    from mathutils import Vector

    objs = []
    for ob in bpy.data.objects:
        rec = {"name": ob.name, "type": ob.type,
               "collections": [c.name for c in ob.users_collection],
               "element_id": ob.get("_element_id", ""), "layer": ob.get("_layer", ""),
               "loc": [round(v, 5) for v in ob.location],
               "rot_deg": [round(math.degrees(v), 4) for v in ob.rotation_euler],
               "scale": [round(v, 5) for v in ob.scale],
               "hide_render": ob.hide_render,
               "anim": anim_of(ob)}
        if ob.type == 'MESH':
            me = ob.data
            rec["tris"] = sum(len(p.vertices) - 2 for p in me.polygons)
            rec["verts"] = len(me.vertices)
            rec["materials"] = [mat_info(m) for m in me.materials]
            rec["uv_layers"] = [u.name for u in me.uv_layers]
            rec["modifiers"] = [m.type for m in ob.modifiers]
            pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
            rec["bbox_world"] = [round(min(p[i] for p in pts), 5) for i in range(3)] + \
                                [round(max(p[i] for p in pts), 5) for i in range(3)]
            rec["size_m"] = [round(rec["bbox_world"][i + 3] - rec["bbox_world"][i], 5) for i in range(3)]
        elif ob.type == 'LIGHT':
            ld = ob.data
            rec["light"] = {"type": ld.type, "energy": round(ld.energy, 4),
                            "color": [round(v, 5) for v in ld.color],
                            "size": round(getattr(ld, "size", 0.0), 4),
                            "shadow": ld.use_shadow}
        elif ob.type == 'CAMERA':
            cd = ob.data
            rec["camera"] = {"lens_mm": round(cd.lens, 4), "sensor_mm": round(cd.sensor_width, 4),
                             "clip": [cd.clip_start, cd.clip_end],
                             "dof": cd.dof.use_dof, "fstop": round(cd.dof.aperture_fstop, 4),
                             "focus_distance": round(cd.dof.focus_distance, 4),
                             "anim": anim_of(ob), "data_anim": anim_of(cd)}
        objs.append(rec)

    world = None
    if sc.world:
        w = sc.world
        world = {"name": w.name, "use_nodes": w.use_nodes, "hdri": w.get("_hdri", ""),
                 "strength": None, "env_texture": None, "has_volume": False}
        if w.use_nodes:
            for n in w.node_tree.nodes:
                if n.type == 'BACKGROUND':
                    world["strength"] = round(float(n.inputs["Strength"].default_value), 5)
                if n.type == 'TEX_ENVIRONMENT' and n.image:
                    world["env_texture"] = {"name": n.image.name, "size": list(n.image.size),
                                            "filepath": n.image.filepath}
                if n.type == 'TEX_SKY':
                    world["sky"] = getattr(n, "sky_type", "")
                if n.type in ('VOLUME_PRINCIPLED', 'VOLUME_SCATTER'):
                    world["has_volume"] = True

    cy = getattr(sc, "cycles", None)
    comp_nodes = []
    if sc.use_nodes and sc.node_tree:
        comp_nodes = [{"type": n.type, "name": n.name} for n in sc.node_tree.nodes]

    data = {
        "blender": bpy.app.version_string,
        "frame_current": sc.frame_current,
        "frame_range": [sc.frame_start, sc.frame_end],
        "fps": sc.render.fps,
        "unit": {"system": sc.unit_settings.system, "scale": sc.unit_settings.scale_length},
        "render": {
            "engine": sc.render.engine,
            "res": [sc.render.resolution_x, sc.render.resolution_y],
            "percentage": sc.render.resolution_percentage,
            "persistent_data": sc.render.use_persistent_data,
            "motion_blur": sc.render.use_motion_blur,
            "compositing": sc.render.use_compositing,
            "film_transparent": sc.render.film_transparent,
            "format": sc.render.image_settings.file_format,
        },
        "cycles": None if cy is None else {
            "device": cy.device, "samples": cy.samples,
            "adaptive": cy.use_adaptive_sampling,
            "adaptive_threshold": round(cy.adaptive_threshold, 5),
            "denoise": cy.use_denoising, "denoiser": getattr(cy, "denoiser", ""),
            "max_bounces": cy.max_bounces, "glossy_bounces": cy.glossy_bounces,
            "transmission_bounces": cy.transmission_bounces,
            "seed": cy.seed, "animated_seed": cy.use_animated_seed,
            "clamp_indirect": round(cy.sample_clamp_indirect, 4),
        },
        "color_management": {
            "view_transform": sc.view_settings.view_transform,
            "look": sc.view_settings.look,
            "exposure": round(sc.view_settings.exposure, 4),
            "gamma": round(sc.view_settings.gamma, 4),
        },
        "collections": [{"name": c.name, "objects": len(c.objects),
                         "children": [ch.name for ch in c.children]}
                        for c in bpy.data.collections],
        "world": world,
        "compositor_nodes": comp_nodes,
        "objects": objs,
        "totals": {
            "objects": len(objs),
            "meshes": sum(1 for o in objs if o["type"] == 'MESH'),
            "lights": sum(1 for o in objs if o["type"] == 'LIGHT'),
            "tris": sum(o.get("tris", 0) for o in objs),
            "materials": len(bpy.data.materials),
            "images": len(bpy.data.images),
            "animated_objects": sum(1 for o in objs if o.get("anim")),
        },
    }
    return data


if __name__ == "__main__":
    args = argv_after_ddash()
    outp = args[0] if args else "scene-graph.json"
    fr = None
    if "--frame" in args:
        fr = int(args[args.index("--frame") + 1])
    d = dump(fr)
    os.makedirs(os.path.dirname(os.path.abspath(outp)), exist_ok=True)
    with open(outp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print("INSPECT_JSON=" + json.dumps({"out": outp, **d["totals"]}, ensure_ascii=False))