# -*- coding: utf-8 -*-
"""资产导入与归一：glb/gltf/fbx/obj/usd/blend → 统一单位、朝向、接地。

对应 references/ASSET-SOURCES.md。
Three.js 时代的「人物五项数值修正」在这里由代码统一执行，不靠人记。
"""
import os
import math
import bpy
import mathutils
from .core import bbox_world, ground_object


def import_asset(path):
    """按扩展名导入，返回新增物体列表。"""
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        try:
            bpy.ops.wm.obj_import(filepath=path)
        except Exception:
            bpy.ops.import_scene.obj(filepath=path)
    elif ext in (".usd", ".usda", ".usdc", ".usdz"):
        bpy.ops.wm.usd_import(filepath=path)
    elif ext == ".stl":
        try:
            bpy.ops.wm.stl_import(filepath=path)
        except Exception:
            bpy.ops.import_mesh.stl(filepath=path)
    elif ext == ".blend":
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = src.objects
        for ob in dst.objects:
            if ob:
                bpy.context.scene.collection.objects.link(ob)
    else:
        raise ValueError(f"不支持的格式: {ext}")
    new = [o for o in bpy.data.objects if o not in before]
    fix_up_axis(new)
    return new


def fix_up_axis(objs, ratio=1.6):
    """把「Y-up 未转换」的资产立起来。

    有些 glTF（如 three.js 的 Soldier.glb）导进 Blender 后人是躺着的：
    身高落在 Y 轴上（Y≈1.73、Z≈0.85）。不修的话归一化会按躺着的长度缩放，
    人变成贴着地面的扁片，画面上就是一团分不清的色块 —— 这正是「人物看不见」的成因之一。

    判据：纵深 Y 明显大于高度 Z，且不比横向 X 窄。命中就把根对象绕 X 转 +90°。
    """
    roots = [o for o in objs if o.parent is None]
    if not roots:
        return
    # ★ 判据只看主体网格的局部尺寸。
    #   不能拿全场景 bbox 判断 —— 辅助 Icosphere（半径 1m）会把 X/Z 撑到 2m，
    #   让「躺着」的人看起来像正方体，判据就失效了。
    meshes = [o for o in objs if o.type == 'MESH' and o.data and len(o.data.vertices) > 0]
    if not meshes:
        return
    body = max(meshes, key=lambda o: len(o.data.vertices))
    # 用顶点局部坐标算尺寸：导入刚返回时 object.dimensions 可能还没求值（读到 0）
    vs = body.data.vertices
    lo = [min(v.co[i] for v in vs) for i in range(3)]
    hi = [max(v.co[i] for v in vs) for i in range(3)]
    lx, ly, lz = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]
    if lz <= 1e-6 or not (ly > lz * ratio and lx < ly):
        return
    for o in roots:
        o.rotation_euler[0] += math.radians(90.0)
    bpy.context.view_layer.update()


def join_meshes(objs, name):
    """把导入的多个网格合并成一个主体。

    坑：不少 GLB 自带辅助网格（Soldier.glb 里就有一个 42 面的 Icosphere）。
    若按导入顺序取 meshes[0]，会把真人合并进那个辅助球，主体变成一颗球。
    必须按顶点数选最大的网格当主体，并校验合并后面数没有变少。
    """
    meshes = [o for o in objs if o.type == 'MESH' and o.data and len(o.data.vertices) > 0]
    if not meshes:
        return objs[0] if objs else None
    # 只合并真正蒙皮到骨架的部件。Soldier.glb / Xbot.glb 都自带一个半径 1m 的
    # 辅助 Icosphere（无骨骼、无顶点组），一旦并进主体，归一化后画面里就只剩一颗球。
    skinned = [o for o in meshes if any(m.type == 'ARMATURE' for m in o.modifiers)]
    if skinned:
        helpers = [o for o in meshes if o not in skinned]
        for o in helpers:
            o.hide_render = True
            o.hide_viewport = True
        meshes = skinned
    meshes.sort(key=lambda o: len(o.data.vertices), reverse=True)
    primary = meshes[0]
    expect = sum(len(o.data.vertices) for o in meshes)
    # join 之后被合并对象的 RNA 引用会失效，名字必须提前取出来
    other_names = [o.name for o in meshes[1:]]
    if len(meshes) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for o in meshes:
            o.hide_set(False)
            o.select_set(True)
        bpy.context.view_layer.objects.active = primary
        try:
            with bpy.context.temp_override(active_object=primary,
                                           selected_objects=meshes,
                                           selected_editable_objects=meshes):
                bpy.ops.object.join()
        except Exception:
            try:
                bpy.ops.object.join()
            except Exception:
                pass
    primary.name = name
    primary["_join_expected_verts"] = expect
    primary["_join_actual_verts"] = len(primary.data.vertices)
    # 没被合并进去的残留网格（辅助球/碰撞体）必须隐藏，否则会在原点渲出一个球
    for nm in other_names:
        o = bpy.data.objects.get(nm)
        if o is not None:
            o.hide_render = True
            o.hide_viewport = True
    return primary


def bake_static(obj, objs=None, action=None, frame=0):
    """把带骨骼的模型烘成当前姿态的静态网格。

    坑：直接 copy() 一个带 Armature 修改器的网格，所有副本仍指向同一副骨架，
    渲染时会全部塌回骨架原点 —— 画面里只剩一个人。
    群像散布必须先烘姿态；要真正走路动画则应改用集合实例 + 逐副本骨架。
    """
    objs = objs or []
    arm = next((o for o in objs if o.type == 'ARMATURE'), None)
    if arm is None:
        arm = next((m.object for m in obj.modifiers if m.type == 'ARMATURE' and m.object), None)
    if arm is not None and arm.animation_data:
        acts = [a for a in bpy.data.actions]
        pick = None
        if action:
            pick = next((a for a in acts if action.lower() in a.name.lower()), None)
        if pick is None:
            for want in ("walk", "idle", "run"):
                pick = next((a for a in acts if want in a.name.lower()), None)
                if pick:
                    break
        if pick:
            arm.animation_data.action = pick
    bpy.context.scene.frame_set(int(frame))
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action='DESELECT')
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    try:
        with bpy.context.temp_override(active_object=obj, selected_objects=[obj],
                                       selected_editable_objects=[obj]):
            bpy.ops.object.convert(target='MESH')
    except Exception:
        for m in list(obj.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=m.name)
            except Exception:
                obj.modifiers.remove(m)
    obj.parent = None
    obj["_baked_pose_frame"] = int(frame)
    # 骨架与辅助 empty 不再需要，隐藏以免出现在画面里
    for o in objs:
        try:
            if o is not obj and o.type in ('ARMATURE', 'EMPTY'):
                o.hide_render = True
                o.hide_viewport = True
        except ReferenceError:
            pass
    return obj


def normalize(obj, target_height=1.74, face='+Y', ground="sit", z=0.0):
    """单位归一 + 朝向 + 接地。

    target_height：真实世界高度（米）。人 1.74，车 1.5，树 6。
    face：模型原始正面朝向，Blender 相机默认看 -Y，人物一般要面向相机。
    """
    bpy.context.view_layer.update()
    mn, mx = bbox_world(obj)
    dx, dy, dz = mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]
    # ★ Y-up 未转换的 glTF：人躺着（纵深 Y 明显大于高度 Z）。先绕 X 转 90° 立起来，
    #   否则归一化会按「躺着的长度」缩，人变成贴地的扁片 —— 画面上就是一片看不清的色块。
    if dz > 1e-6 and dy > dz * 1.6 and dx < dy:
        obj.rotation_euler[0] += math.radians(90.0)
        bpy.context.view_layer.update()
        mn, mx = bbox_world(obj)
    h = max(1e-6, mx[2] - mn[2])
    k = float(target_height) / h
    obj.scale = tuple(v * k for v in obj.scale)
    bpy.context.view_layer.update()
    if face and face != 'keep':
        rot = {'+Y': 0.0, '-Y': 180.0, '+X': -90.0, '-X': 90.0}.get(face)
        if rot is not None:
            obj.rotation_euler[2] += math.radians(rot)
    bpy.context.view_layer.update()
    ground_object(obj, ground, z)
    return obj


def mesh_stats(obj):
    """真实面数与贴图分辨率 —— G-REAL 的事实源。"""
    if obj is None or obj.type != 'MESH':
        return {"tris": 0, "verts": 0, "textures": []}
    me = obj.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    texs = []
    for mat in me.materials:
        if not mat or not mat.use_nodes:
            continue
        for n in mat.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                texs.append({"name": n.image.name,
                             "size": list(n.image.size),
                             "colorspace": n.image.colorspace_settings.name})
    return {"tris": tris, "verts": len(me.vertices), "textures": texs}


def find_animation(objs, want=("walk", "idle", "run")):
    """列出可用动作，供绑定专家选段。"""
    acts = [{"name": a.name, "frames": list(a.frame_range)} for a in bpy.data.actions]
    pick = None
    for w in want:
        for a in acts:
            if w.lower() in a["name"].lower():
                pick = a["name"]; break
        if pick:
            break
    return {"actions": acts, "picked": pick}

def decimate(obj, ratio):
    """减面。群像必须减面：Xbot 一个就 4.9 万三角，38 人 = 186 万面，
    单靠人群就吃掉整个面数预算，而远处的人根本分辨不出高模与低模的差别。

    ratio 0.18 ≈ 保留 18% 的面，1.7m 高的人在这个密度下轮廓与姿态仍然成立。
    """
    if obj is None or obj.type != 'MESH':
        return obj
    ratio = float(ratio)
    if ratio <= 0 or ratio >= 1.0:
        return obj
    dec = obj.modifiers.new("dec", 'DECIMATE')
    dec.decimate_type = 'COLLAPSE'
    dec.ratio = ratio
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    try:
        with bpy.context.temp_override(active_object=obj, selected_objects=[obj],
                                       selected_editable_objects=[obj]):
            bpy.ops.object.modifier_apply(modifier=dec.name)
    except Exception:
        obj.modifiers.remove(dec)
    obj["_decimated"] = ratio
    return obj
