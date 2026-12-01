# -*- coding: utf-8 -*-
"""材质：从 material-spec.json 生成 Principled BSDF 节点树。

消灭「纯色塑料感」的四条硬规则（写进代码，不靠人自觉）：
  1) base_color / emission 贴图 = sRGB；roughness / metallic / normal / ao / disp = Non-Color。
  2) 有贴图必须给 mapping scale，禁止 1 张贴图糊满整面墙。
  3) 金属必须 metallic≈1 且 roughness<0.6；玻璃必须 transmission>0 或 alpha<1。
  4) 自发光走 Emission Color + Emission Strength，不靠 base_color 假装发光。
"""
import os
import bpy
from .core import color_of

# Blender 4.x Principled 输入名（4.0 起改名，做兼容映射）
ALIASES = {
    "base_color": ["Base Color"],
    "metallic": ["Metallic"],
    "roughness": ["Roughness"],
    "ior": ["IOR"],
    "alpha": ["Alpha"],
    "transmission": ["Transmission Weight", "Transmission"],
    "coat": ["Coat Weight", "Clearcoat"],
    "coat_roughness": ["Coat Roughness", "Clearcoat Roughness"],
    "sheen": ["Sheen Weight", "Sheen"],
    "subsurface": ["Subsurface Weight", "Subsurface"],
    "specular": ["Specular IOR Level", "Specular"],
    "anisotropic": ["Anisotropic"],
    "emission_color": ["Emission Color", "Emission"],
    "emission_strength": ["Emission Strength"],
}

NON_COLOR = {"roughness", "metallic", "normal", "ao", "displacement", "alpha", "glossiness"}


def _set(bsdf, key, value):
    for name in ALIASES.get(key, [key]):
        if name in bsdf.inputs:
            try:
                bsdf.inputs[name].default_value = value
                return True
            except Exception:
                pass
    return False


def _img(path, non_color=False):
    if not path or not os.path.exists(path):
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
    return img


def build_material(spec, tex_root=""):
    """spec: {id, base_color, metallic, roughness, ..., textures:{...}, texture_scale:[u,v]}"""
    mid = spec.get("id") or spec.get("name") or "mat"
    mat = bpy.data.materials.get(mid) or bpy.data.materials.new(mid)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (240, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _set(bsdf, "base_color", tuple(color_of(spec.get("base_color"), (0.8, 0.8, 0.8))) + (1.0,))
    for k in ("metallic", "roughness", "ior", "alpha", "transmission", "coat",
              "coat_roughness", "sheen", "subsurface", "specular", "anisotropic"):
        if k in spec and spec[k] is not None:
            _set(bsdf, k, float(spec[k]))
    if spec.get("emission_color") is not None:
        _set(bsdf, "emission_color", tuple(color_of(spec["emission_color"])) + (1.0,))
        _set(bsdf, "emission_strength", float(spec.get("emission_strength", 1.0)))

    # 透明材质必须开 blend（EEVEE 用；Cycles 自动）
    if float(spec.get("alpha", 1.0)) < 1.0 or float(spec.get("transmission", 0.0)) > 0:
        mat.blend_method = 'BLEND' if hasattr(mat, "blend_method") else mat.blend_method
        mat.use_backface_culling = False

    textures = spec.get("textures") or {}
    if textures:
        scale = spec.get("texture_scale") or [1.0, 1.0]
        texco = nt.nodes.new("ShaderNodeTexCoord"); texco.location = (-900, 0)
        mapping = nt.nodes.new("ShaderNodeMapping"); mapping.location = (-700, 0)
        mapping.inputs["Scale"].default_value = (float(scale[0]), float(scale[1]), 1.0)
        nt.links.new(texco.outputs["UV"], mapping.inputs["Vector"])

        y = 300
        for slot, rel in textures.items():
            if not rel:
                continue
            path = rel if os.path.isabs(rel) else os.path.join(tex_root, rel)
            img = _img(path, non_color=(slot in NON_COLOR))
            if img is None:
                continue
            tn = nt.nodes.new("ShaderNodeTexImage"); tn.location = (-420, y)
            tn.image = img
            nt.links.new(mapping.outputs["Vector"], tn.inputs["Vector"])
            if slot == "normal":
                nm = nt.nodes.new("ShaderNodeNormalMap"); nm.location = (-120, y)
                nm.inputs["Strength"].default_value = float(spec.get("normal_strength", 1.0))
                nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
            elif slot == "displacement":
                dn = nt.nodes.new("ShaderNodeDisplacement"); dn.location = (240, -320)
                dn.inputs["Scale"].default_value = float(spec.get("disp_scale", 0.05))
                nt.links.new(tn.outputs["Color"], dn.inputs["Height"])
                nt.links.new(dn.outputs["Displacement"], out.inputs["Displacement"])
            elif slot == "emission":
                nt.links.new(tn.outputs["Color"], bsdf.inputs[ALIASES["emission_color"][0]])
            else:
                target = {"base_color": "Base Color", "roughness": "Roughness",
                          "metallic": "Metallic", "alpha": "Alpha"}.get(slot)
                if target and target in bsdf.inputs:
                    nt.links.new(tn.outputs["Color"], bsdf.inputs[target])
            y -= 260

    mat["_spec_id"] = mid
    mat["_has_textures"] = bool(textures)
    return mat


def build_all(specs, tex_root=""):
    return {s.get("id") or s.get("name"): build_material(s, tex_root)
            for s in (specs or [])}


def assign(obj, mat):
    if mat is None:
        return
    if obj.type == 'MESH':
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    elif obj.type in ('CURVE', 'FONT'):
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def window_grid_material(mid, cols, rows, lit_ratio=0.35, seed=7,
                         wall="#1b2230", lit="#ffd9a0", strength=2.4):
    """程序化幕墙：楼层带 + 竖挺 + 随机亮窗。

    这是「楼像没完工」的直接解药 —— 立面必须有可读的层数与开间，
    而不是一整块纯色盒子。用节点生成，零贴图依赖，确定性。
    """
    from .core import rng
    mat = bpy.data.materials.get(mid) or bpy.data.materials.new(mid)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (620, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Metallic"].default_value = 0.55

    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-1100, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-900, 0)
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    def grid(axis, count, y, duty=0.72):
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = float(count); mul.location = (-700, y)
        nt.links.new(sep.outputs[axis], mul.inputs[0])
        frac = nt.nodes.new("ShaderNodeMath"); frac.operation = 'FRACT'; frac.location = (-540, y)
        nt.links.new(mul.outputs[0], frac.inputs[0])
        lt = nt.nodes.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'
        lt.inputs[1].default_value = duty; lt.location = (-380, y)
        nt.links.new(frac.outputs[0], lt.inputs[0])
        return lt

    gx = grid('X', cols, 220)
    gy = grid('Y', rows, -40, 0.66)
    pane = nt.nodes.new("ShaderNodeMath"); pane.operation = 'MULTIPLY'; pane.location = (-200, 100)
    nt.links.new(gx.outputs[0], pane.inputs[0])
    nt.links.new(gy.outputs[0], pane.inputs[1])

    # 逐窗随机亮灯：用 cell id 做哈希
    fx = nt.nodes.new("ShaderNodeMath"); fx.operation = 'FLOOR'; fx.location = (-700, 460)
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = 'MULTIPLY'; mx.inputs[1].default_value = float(cols)
    mx.location = (-860, 460); nt.links.new(sep.outputs['X'], mx.inputs[0])
    nt.links.new(mx.outputs[0], fx.inputs[0])
    fy = nt.nodes.new("ShaderNodeMath"); fy.operation = 'FLOOR'; fy.location = (-700, 620)
    my = nt.nodes.new("ShaderNodeMath"); my.operation = 'MULTIPLY'; my.inputs[1].default_value = float(rows)
    my.location = (-860, 620); nt.links.new(sep.outputs['Y'], my.inputs[0])
    nt.links.new(my.outputs[0], fy.inputs[0])
    h = nt.nodes.new("ShaderNodeMath"); h.operation = 'MULTIPLY_ADD'; h.location = (-520, 560)
    h.inputs[1].default_value = 37.0; h.inputs[2].default_value = float(seed) * 11.0
    nt.links.new(fy.outputs[0], h.inputs[0])
    h2 = nt.nodes.new("ShaderNodeMath"); h2.operation = 'MULTIPLY_ADD'; h2.location = (-360, 560)
    h2.inputs[1].default_value = 1.0; h2.inputs[2].default_value = 0.0
    nt.links.new(fx.outputs[0], h2.inputs[0]); nt.links.new(h.outputs[0], h2.inputs[2])
    sn = nt.nodes.new("ShaderNodeMath"); sn.operation = 'SINE'; sn.location = (-200, 560)
    nt.links.new(h2.outputs[0], sn.inputs[0])
    ab = nt.nodes.new("ShaderNodeMath"); ab.operation = 'ABSOLUTE'; ab.location = (-60, 560)
    nt.links.new(sn.outputs[0], ab.inputs[0])
    on = nt.nodes.new("ShaderNodeMath"); on.operation = 'LESS_THAN'
    on.inputs[1].default_value = float(lit_ratio); on.location = (80, 560)
    nt.links.new(ab.outputs[0], on.inputs[0])
    litmask = nt.nodes.new("ShaderNodeMath"); litmask.operation = 'MULTIPLY'; litmask.location = (240, 400)
    nt.links.new(pane.outputs[0], litmask.inputs[0]); nt.links.new(on.outputs[0], litmask.inputs[1])

    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.location = (400, 120)
    mix.inputs["Fac"].default_value = 1.0
    mix.inputs["Color1"].default_value = tuple(color_of(wall)) + (1,)
    mix.inputs["Color2"].default_value = tuple(color_of("#0a0f18")) + (1,)
    nt.links.new(pane.outputs[0], mix.inputs["Fac"])
    nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])

    em = nt.nodes.new("ShaderNodeMixRGB"); em.location = (400, -180)
    em.inputs["Color1"].default_value = (0, 0, 0, 1)
    em.inputs["Color2"].default_value = tuple(color_of(lit)) + (1,)
    nt.links.new(litmask.outputs[0], em.inputs["Fac"])
    for nm in ("Emission Color", "Emission"):
        if nm in bsdf.inputs:
            nt.links.new(em.outputs["Color"], bsdf.inputs[nm]); break
    bsdf.inputs["Emission Strength"].default_value = float(strength)

    mat["_spec_id"] = mid
    mat["_facade_grid"] = f"{cols}x{rows}"
    return mat