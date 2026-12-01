# -*- coding: utf-8 -*-
"""建模工具箱：程序化构件 + 基础几何。

对应 references/MODELING.md 的 C1–C8 全类目。
每个构件都必须满足 G-LOOKDEV 五件套：
  环境反射（由 world 提供）/ 立面三层结构 / 体量接地 / 顶部非平切 / 真实阴影（Cycles 自带）
"""
import math
import bpy
from .core import rng, apply_transform, ground_object, bbox_world
from . import materials as M


def _mesh_obj(name, mesh):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _apply_mods(ob):
    """把修改器烘成真实网格，便于面数审计与导出。"""
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=m.name)
        except Exception:
            ob.modifiers.remove(m)


def primitive(kind, name="obj", size=None, loc=None, seg=32):
    kind = (kind or "cube").lower()
    s = size or [1, 1, 1]
    if isinstance(s, (int, float)):
        s = [s, s, s]
    loc = loc or [0, 0, 0]
    if kind in ("cube", "box"):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        ob = bpy.context.object; ob.scale = (s[0], s[1], s[2])
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=s[0] / 2, segments=seg, ring_count=max(8, seg // 2), location=loc)
        ob = bpy.context.object; ob.scale = (1, s[1] / s[0], s[2] / s[0])
    elif kind == "ico":
        bpy.ops.mesh.primitive_ico_sphere_add(radius=s[0] / 2, subdivisions=int(s[0]) if False else 3, location=loc)
        ob = bpy.context.object
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(radius=s[0] / 2, depth=s[2], vertices=seg, location=loc)
        ob = bpy.context.object; ob.scale = (1, s[1] / s[0], 1)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(radius1=s[0] / 2, radius2=float(s[3]) if len(s) > 3 else 0.0,
                                        depth=s[2], vertices=seg, location=loc)
        ob = bpy.context.object
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=s[0] / 2, minor_radius=s[0] / 8,
                                         major_segments=seg, minor_segments=12, location=loc)
        ob = bpy.context.object
    elif kind == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
        ob = bpy.context.object; ob.scale = (s[0], s[1], 1)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        ob = bpy.context.object; ob.scale = (s[0], s[1], s[2])
    ob.name = name
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return ob


def uv_project(ob, mode="SMART"):
    """程序化构件必须有 UV，否则贴图无法落地。"""
    if ob.type != 'MESH':
        return
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    try:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        if mode == "CUBE":
            bpy.ops.uv.cube_project(cube_size=1.0)
        else:
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
        bpy.ops.object.mode_set(mode='OBJECT')
    except Exception:
        try:
            bpy.ops.object.mode_set(mode='OBJECT')
        except Exception:
            pass


def facade_uv(ob):
    """逐面把 UV 归一到 0–1，让幕墙材质的 cols×rows 精确等于「开间×层数」。

    坑：cube_project/smart_project 的 UV 不是每面 0–1。
    直接用会让 fract(u*cols) 在一个立面上重复上万次，走样成一片纯色 ——
    这正是「楼像没完工、看不出层数」的数学根因。
    """
    if ob.type != 'MESH':
        return
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    x0, x1 = min(xs), max(xs); y0, y1 = min(ys), max(ys); z0, z1 = min(zs), max(zs)
    dx = max(1e-6, x1 - x0); dy = max(1e-6, y1 - y0); dz = max(1e-6, z1 - z0)
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:      # 侧墙 ±X：横向走 Y，竖向走 Z
                u, v = (co.y - y0) / dy, (co.z - z0) / dz
            elif ax == 1:    # 侧墙 ±Y：横向走 X，竖向走 Z
                u, v = (co.x - x0) / dx, (co.z - z0) / dz
            else:            # 顶/底：平面铺贴
                u, v = (co.x - x0) / dx, (co.y - y0) / dy
            uv[li].uv = (u, v)


def building(name, w=8.0, d=8.0, h=40.0, loc=None, floors=None, bays=None,
             facade_mat=None, shell_mat=None, podium=True, crown=True,
             setback=0.0, lit_ratio=0.35, seed=7):
    """写字楼：裙楼 + 主体（幕墙层数×开间）+ 冠 + 设备层。

    「像没完工」的根因是盒子没有可读结构。这里强制三层立面 + 接地裙楼 + 非平切顶部。
    层数按真实层高 4.0m 推，开间按 3.6m 推 —— 不写死一个假数字。
    """
    loc = loc or [0, 0, 0]
    parts = []
    floors = int(floors or max(3, round(h / 4.0)))
    bays = int(bays or max(2, round(w / 3.6)))

    ph = min(h * 0.18, 5.2) if podium else 0.0
    ch = min(1.9, h * 0.06) if crown else 0.0
    body_h = max(1.0, h - ph - ch)

    if ph > 0:
        p = primitive("cube", name + "_podium", [w * 1.22, d * 1.22, ph],
                      [loc[0], loc[1], loc[2] + ph / 2])
        uv_project(p, "CUBE")
        M.assign(p, shell_mat or facade_mat)
        parts.append(p)

    body = primitive("cube", name + "_body", [w, d, body_h],
                     [loc[0], loc[1], loc[2] + ph + body_h / 2])
    if setback > 0:
        # 上段收分，避免一根直筒到顶
        top = primitive("cube", name + "_setback",
                        [w * (1 - setback), d * (1 - setback), body_h * 0.28],
                        [loc[0], loc[1], loc[2] + ph + body_h * 0.86])
        uv_project(top, "CUBE")
        facade_uv(top)
        M.assign(top, facade_mat)
        parts.append(top)
    uv_project(body, "CUBE")
    facade_uv(body)
    if facade_mat is None:
        facade_mat = M.window_grid_material(name + "_facade", bays, floors,
                                            lit_ratio=lit_ratio, seed=seed)
    M.assign(body, facade_mat)
    parts.append(body)

    if ch > 0:
        c = primitive("cube", name + "_crown", [w * 0.86, d * 0.86, ch],
                      [loc[0], loc[1], loc[2] + ph + body_h + ch / 2])
        uv_project(c, "CUBE")
        M.assign(c, shell_mat or facade_mat)
        parts.append(c)
        # 屋顶设备：真实楼顶不是一刀平切
        eq = primitive("cube", name + "_plant", [w * 0.3, d * 0.3, ch * 0.7],
                       [loc[0] + w * 0.18, loc[1] - d * 0.15, loc[2] + h + ch * 0.35])
        M.assign(eq, shell_mat or facade_mat)
        parts.append(eq)

    # 竖挺：按开间给真实几何凸起，近景才读得出幕墙
    if bays <= 40:
        for i in range(bays + 1):
            x = loc[0] - w / 2 + i * (w / bays)
            m = primitive("cube", f"{name}_mullion_{i}", [0.12, 0.16, body_h],
                          [x, loc[1] - d / 2 - 0.06, loc[2] + ph + body_h / 2])
            M.assign(m, shell_mat or facade_mat)
            parts.append(m)

    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = name
    body["_floors"] = floors
    body["_bays"] = bays
    return body


def lattice_tower(name, height=42.0, r_base=8.6, r_waist=3.95, r_top=6.6,
                  columns=32, twist_deg=135.0, tube_r=0.145, mat=None, loc=None):
    """双向斜柱格构塔（广州塔式）：曲线 + bevel，真实几何而非贴图假装。"""
    loc = loc or [0, 0, 0]
    cu = bpy.data.curves.new(name + "_cu", 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = float(tube_r)
    cu.bevel_resolution = 3
    cu.resolution_u = 6

    def radius_at(u):
        # 底 → 腰 → 顶 的双曲线收腰
        if u < 0.62:
            t = u / 0.62
            return r_base + (r_waist - r_base) * (t ** 0.85)
        t = (u - 0.62) / 0.38
        return r_waist + (r_top - r_waist) * (t ** 1.35)

    steps = 44
    for direction in (1, -1):
        for i in range(columns):
            sp = cu.splines.new('POLY')
            sp.points.add(steps - 1)
            for s in range(steps):
                u = s / (steps - 1)
                a = math.tau * i / columns + direction * math.radians(twist_deg) * u
                r = radius_at(u)
                sp.points[s].co = (math.cos(a) * r, math.sin(a) * r, u * height, 1.0)
    ob = _mesh_obj(name, cu)
    ob.location = loc
    if mat:
        ob.data.materials.append(mat)

    # 环梁：每隔若干高度一道，让格构有横向节奏
    ring_cu = bpy.data.curves.new(name + "_rings", 'CURVE')
    ring_cu.dimensions = '3D'; ring_cu.bevel_depth = tube_r * 0.7; ring_cu.bevel_resolution = 2
    for k in range(1, 12):
        u = k / 12
        r = radius_at(u)
        sp = ring_cu.splines.new('POLY')
        sp.points.add(47)
        for s in range(48):
            a = math.tau * s / 48
            sp.points[s].co = (math.cos(a) * r, math.sin(a) * r, u * height, 1.0)
        sp.use_cyclic_u = True
    rings = _mesh_obj(name + "_rings", ring_cu)
    rings.location = loc
    if mat:
        rings.data.materials.append(mat)

    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); rings.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    ob.name = name
    ob["_lattice_columns"] = columns
    return ob


def water(name, size=(200, 120), loc=(0, 0, 0), mat=None, waves=True, scale=6.0):
    """江面：Cycles 里反射是物理真实的，不需要几何镜像倒影那套 hack。

    细分 + 噪波位移给微起伏，反射自然被扰动成真实水波。
    """
    ob = primitive("plane", name, [size[0], size[1], 1], list(loc))
    if waves:
        # 细分级别按「目标格子边长」推导，不写死。
        # 写死 levels=5 时，一块 220×340 的江面会被切成 100 万面 —— 单是水面就吃掉
        # 整个面数预算，渲染慢一倍还看不出差别。按 4m 格算，同样的江面只要 4 千面。
        cell = float(waves) if isinstance(waves, float) else 4.0
        span = max(size[0], size[1])
        levels = max(2, min(9, int(round(math.log2(max(1.0, span / cell))))))
        sub = ob.modifiers.new("sub", 'SUBSURF')
        sub.subdivision_type = 'SIMPLE'
        sub.levels = levels; sub.render_levels = levels
        tex = bpy.data.textures.new(name + "_wave", 'CLOUDS')
        tex.noise_scale = float(scale) * 0.1
        tex.noise_depth = 2
        dis = ob.modifiers.new("disp", 'DISPLACE')
        dis.texture = tex
        dis.strength = 0.055
        dis.mid_level = 0.5
        _apply_mods(ob)
        for p in ob.data.polygons:
            p.use_smooth = True
    if mat is None:
        mat = bpy.data.materials.get("water_auto") or bpy.data.materials.new("water_auto")
        mat.use_nodes = True
        b = mat.node_tree.nodes.get("Principled BSDF")
        if b:
            b.inputs["Base Color"].default_value = (0.012, 0.03, 0.055, 1)
            b.inputs["Roughness"].default_value = 0.06
            b.inputs["Metallic"].default_value = 0.0
            b.inputs["IOR"].default_value = 1.333
            for nm in ("Transmission Weight", "Transmission"):
                if nm in b.inputs:
                    b.inputs[nm].default_value = 0.35; break
    M.assign(ob, mat)
    return ob


def terrain(name, size=(300, 300), loc=(0, 0, 0), relief=2.0, seed=3, mat=None):
    ob = primitive("plane", name, [size[0], size[1], 1], list(loc))
    sub = ob.modifiers.new("sub", 'SUBSURF'); sub.subdivision_type = 'SIMPLE'
    sub.levels = 6; sub.render_levels = 6
    tex = bpy.data.textures.new(name + "_relief", 'CLOUDS')
    tex.noise_scale = 28.0; tex.noise_depth = 4
    tex.noise_basis = 'BLENDER_ORIGINAL'
    dis = ob.modifiers.new("disp", 'DISPLACE')
    dis.texture = tex; dis.strength = float(relief); dis.mid_level = 0.5
    _apply_mods(ob)
    for p in ob.data.polygons:
        p.use_smooth = True
    if mat:
        M.assign(ob, mat)
    return ob


def road(name, length=120, width=9, loc=(0, 0, 0), rot_deg=(0, 0, 0), mat=None, stripes=True):
    ob = primitive("cube", name, [width, length, 0.12], list(loc))
    apply_transform(ob, rot_deg=rot_deg)
    uv_project(ob, "CUBE")
    if mat:
        M.assign(ob, mat)
    return ob


def railing(name, length=100, height=1.1, loc=(0, 0, 0), posts=40, mat=None):
    parts = []
    top = primitive("cube", name + "_top", [length, 0.16, 0.12],
                    [loc[0], loc[1], loc[2] + height])
    parts.append(top)
    for i in range(int(posts)):
        x = loc[0] - length / 2 + (i + 0.5) * length / posts
        p = primitive("cube", f"{name}_post{i}", [0.09, 0.09, height],
                      [x, loc[1], loc[2] + height / 2])
        parts.append(p)
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = top
    bpy.ops.object.join()
    top.name = name
    if mat:
        M.assign(top, mat)
    return top


def street_lamp(name, height=8.0, loc=(0, 0, 0), mat=None, emit_mat=None, energy=180.0):
    pole = primitive("cylinder", name + "_pole", [0.22, 0.22, height],
                     [loc[0], loc[1], loc[2] + height / 2], seg=12)
    arm = primitive("cube", name + "_arm", [1.6, 0.14, 0.14],
                    [loc[0] + 0.8, loc[1], loc[2] + height])
    head = primitive("cube", name + "_head", [0.9, 0.36, 0.18],
                     [loc[0] + 1.5, loc[1], loc[2] + height - 0.12])
    if emit_mat is None:
        emit_mat = bpy.data.materials.get("lamp_emit") or bpy.data.materials.new("lamp_emit")
        emit_mat.use_nodes = True
        b = emit_mat.node_tree.nodes.get("Principled BSDF")
        if b:
            for nm in ("Emission Color", "Emission"):
                if nm in b.inputs:
                    b.inputs[nm].default_value = (1.0, 0.72, 0.38, 1); break
            b.inputs["Emission Strength"].default_value = 8.0
    M.assign(head, emit_mat)
    if mat:
        M.assign(pole, mat); M.assign(arm, mat)
    # 实用光源：既发光也照明（不是只贴一个亮块）
    ld = bpy.data.lights.new(name + "_L", 'POINT')
    ld.energy = float(energy); ld.color = (1.0, 0.72, 0.42); ld.shadow_soft_size = 0.4
    lo = bpy.data.objects.new(name + "_L", ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = (loc[0] + 1.5, loc[1], loc[2] + height - 0.25)
    bpy.ops.object.select_all(action='DESELECT')
    for p in (pole, arm, head):
        p.select_set(True)
    bpy.context.view_layer.objects.active = pole
    bpy.ops.object.join()
    pole.name = name
    pole["_practical_light"] = lo.name
    return pole


def tree(name, height=6.0, loc=(0, 0, 0), seed=1, trunk_mat=None, leaf_mat=None):
    r = rng(seed)
    trunk = primitive("cylinder", name + "_trunk", [0.34, 0.34, height * 0.45],
                      [loc[0], loc[1], loc[2] + height * 0.225], seg=10)
    if trunk_mat:
        M.assign(trunk, trunk_mat)
    parts = [trunk]
    for i in range(4):
        rad = height * (0.34 - i * 0.055) * (0.85 + r.random() * 0.3)
        c = primitive("ico", f"{name}_crown{i}", [rad * 2, rad * 2, rad * 1.6],
                      [loc[0] + (r.random() - 0.5) * height * 0.2,
                       loc[1] + (r.random() - 0.5) * height * 0.2,
                       loc[2] + height * (0.5 + i * 0.13)])
        if leaf_mat:
            M.assign(c, leaf_mat)
        parts.append(c)
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = trunk
    bpy.ops.object.join()
    trunk.name = name
    return trunk


def scatter(name, proto, count, area, seed=5, z=0.0, scale_jitter=0.12,
            rot_jitter=360.0, collection=None, min_dist=0.0, avoid=None):
    """确定性散布（群像/道具/植被）。

    用真实副本而非粒子系统：粒子在 seek 时可能不确定，副本永远确定。
    avoid: [[x0,x1,y0,y1], ...] 禁放区。**镜头走廊必须列进来**，
           否则一棵树/一个人会贴到镜头前把画面挡掉三分之一。
    """
    r = rng(seed)
    out = []
    placed = []
    avoid = avoid or []
    x0, x1 = area[0]; y0, y1 = area[1]
    tries = 0
    while len(out) < int(count) and tries < int(count) * 60:
        tries += 1
        x = x0 + r.random() * (x1 - x0)
        y = y0 + r.random() * (y1 - y0)
        if any(a[0] <= x <= a[1] and a[2] <= y <= a[3] for a in avoid):
            continue
        if min_dist > 0 and any((x - px) ** 2 + (y - py) ** 2 < min_dist ** 2 for px, py in placed):
            continue
        placed.append((x, y))
        ob = proto.copy()
        ob.data = proto.data          # 共享网格 = 实例化，面数不翻倍
        ob.name = f"{name}_{len(out):03d}"
        # 副本必须显式可见：proto 若已被隐藏，copy() 会连隐藏标志一起继承，
        # 而 hide_viewport 的物体不参与 depsgraph 求值，bbox 会拿到陈旧值 → 接地失败。
        ob.hide_render = False
        ob.hide_viewport = False
        (collection or bpy.context.scene.collection).objects.link(ob)
        s = 1.0 + (r.random() - 0.5) * 2 * scale_jitter
        ob.location = (x, y, z)
        ob.scale = tuple(v * s for v in proto.scale)
        # ★ 只叠加绕 Z 的朝向角，必须保留原型的 X/Y 旋转。
        #   直接写 (0,0,yaw) 会把原型的「立起来」修正（Y-up 资产绕 X 转 90°）抹掉，
        #   于是所有副本又躺回地面 —— 画面上就是一片看不清的横条色块。
        ob.rotation_euler = (proto.rotation_euler[0], proto.rotation_euler[1],
                             math.radians(r.random() * rot_jitter))
        ground_object(ob, "sit", z)
        out.append(ob)
    return out


def hide_protos(protos):
    """全部散布完成后再统一隐藏原型。提前隐藏会污染后续副本。"""
    for ob in protos.values():
        if ob is not None:
            ob.hide_render = True
            ob.hide_viewport = True


KIT = {
    "building": building,
    "lattice_tower": lattice_tower,
    "water": water,
    "terrain": terrain,
    "road": road,
    "railing": railing,
    "street_lamp": street_lamp,
    "tree": tree,
}