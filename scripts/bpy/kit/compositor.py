# -*- coding: utf-8 -*-
"""合成：Blender Compositor 节点栈 + 渲染设置。

对应 references/COMPOSITING.md。
栈顺序固定：RenderLayers → Glare(Bloom) → LensDistortion → ColorBalance → Vignette → Grain → Composite

景深与运动模糊由 Cycles 物理产生，不在合成里假装 —— 这是与 Three.js 后处理栈最大的区别。

注意 Blender 4.5 的节点接口：
  · LensDistortion 的输入叫 "Distortion"（不是 Distort），Fit/Jitter 变成输入插槽
  · MixRGB 的两个颜色输入同名 "Image"，必须按索引 1/2 访问
  · ColorBalance 的 Lift/Gamma/Gain 各有两套同名插槽（LGG 与 Offset 模式），按索引取前三套
"""
import bpy
from .core import color_of

ORDER = ["GLARE", "LENS_DISTORTION", "COLOR_BALANCE", "VIGNETTE", "GRAIN"]


def _set_in(node, name, value, index=None):
    """优先按名，失败按索引；再失败尝试同名属性。"""
    try:
        if index is not None:
            node.inputs[index].default_value = value
            return True
        node.inputs[name].default_value = value
        return True
    except Exception:
        pass
    try:
        setattr(node, name.lower(), value)
        return True
    except Exception:
        return False


def _mix(nt, loc, blend='MIX', fac=1.0):
    m = nt.nodes.new("CompositorNodeMixRGB")
    m.location = loc
    m.blend_type = blend
    m.inputs[0].default_value = float(fac)
    return m


def build_compositor(spec):
    spec = spec or {}
    sc = bpy.context.scene
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers"); rl.location = (-800, 0)
    comp = nt.nodes.new("CompositorNodeComposite"); comp.location = (1200, 0)
    vw = None
    if spec.get("viewer", True):
        vw = nt.nodes.new("CompositorNodeViewer"); vw.location = (1200, -260)

    nodes = spec.get("nodes") or []
    nodes = sorted(nodes, key=lambda n: ORDER.index(n.get("type", "").upper())
                   if n.get("type", "").upper() in ORDER else 99)

    last = rl.outputs["Image"]
    x = -520
    for n in nodes:
        t = (n.get("type") or "").upper()
        if t == "GLARE":
            g = nt.nodes.new("CompositorNodeGlare"); g.location = (x, 0)
            try:
                g.glare_type = n.get("mode", "FOG_GLOW")
                g.quality = n.get("quality", "HIGH")
                g.mix = float(n.get("mix", -0.72))
                g.threshold = float(n.get("threshold", 0.85))
                g.size = int(n.get("size", 7))
            except Exception:
                _set_in(g, "Threshold", float(n.get("threshold", 0.85)))
                _set_in(g, "Strength", float(n.get("strength", 0.25)))
                _set_in(g, "Size", int(n.get("size", 7)))
            nt.links.new(last, g.inputs["Image"]); last = g.outputs["Image"]

        elif t == "LENS_DISTORTION":
            d = nt.nodes.new("CompositorNodeLensdist"); d.location = (x, 0)
            _set_in(d, "Distortion", float(n.get("distort", 0.0)))
            _set_in(d, "Dispersion", float(n.get("dispersion", 0.004)))
            nt.links.new(last, d.inputs["Image"]); last = d.outputs["Image"]

        elif t == "COLOR_BALANCE":
            cb = nt.nodes.new("CompositorNodeColorBalance"); cb.location = (x, 0)
            try:
                cb.correction_method = 'LIFT_GAMMA_GAIN'
            except Exception:
                pass
            # LGG 模式下前三套插槽依次是 Lift / Gamma / Gain
            for key, idx in (("lift", 2), ("gamma", 4), ("gain", 6)):
                v = n.get(key)
                if not v:
                    continue
                rgb = color_of(v, (1, 1, 1)) if isinstance(v, str) else tuple(float(a) for a in v[:3])
                try:
                    cb.inputs[idx].default_value = tuple(rgb) + (1.0,)
                except Exception:
                    pass
            nt.links.new(last, cb.inputs["Image"]); last = cb.outputs["Image"]

        elif t == "VIGNETTE":
            em = nt.nodes.new("CompositorNodeEllipseMask"); em.location = (x, -340)
            w = float(n.get("width", 0.86)); h = float(n.get("height", 0.86))
            if not _set_in(em, "width", w):
                _set_in(em, "Size", (w, h))
            _set_in(em, "height", h)
            bl = nt.nodes.new("CompositorNodeBlur"); bl.location = (x + 190, -340)
            soft = int(n.get("softness", 220))
            try:
                bl.size_x = soft; bl.size_y = soft; bl.use_relative = False
            except Exception:
                _set_in(bl, "Size", (soft, soft))
            nt.links.new(em.outputs["Mask"], bl.inputs["Image"])
            mv = _mix(nt, (x + 380, -160), 'MULTIPLY', float(n.get("strength", 0.35)))
            nt.links.new(last, mv.inputs[1])
            nt.links.new(bl.outputs["Image"], mv.inputs[2])
            last = mv.outputs["Image"]
            x += 380

        elif t == "GRAIN":
            tex = nt.nodes.new("CompositorNodeTexture"); tex.location = (x, -340)
            bt = bpy.data.textures.get("grain_tex") or bpy.data.textures.new("grain_tex", 'NOISE')
            tex.texture = bt
            mg = _mix(nt, (x + 200, 0), 'OVERLAY', float(n.get("strength", 0.035)))
            nt.links.new(last, mg.inputs[1])
            nt.links.new(tex.outputs["Value"], mg.inputs[2])
            last = mg.outputs["Image"]
            x += 200
        else:
            continue
        x += 230

    nt.links.new(last, comp.inputs["Image"])
    if vw is not None:
        nt.links.new(last, vw.inputs["Image"])
    sc.render.use_compositing = True
    return nt


def setup_render(budget):
    """渲染预算 → Cycles 设置。对应 references/CYCLES-RENDER.md。"""
    b = budget or {}
    sc = bpy.context.scene
    engine = (b.get("engine") or "CYCLES").upper()
    if engine == "CYCLES":
        sc.render.engine = 'CYCLES'
    else:
        for e in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
            try:
                sc.render.engine = e; break
            except Exception:
                continue

    res = b.get("res") or [1280, 720]
    sc.render.resolution_x = int(res[0])
    sc.render.resolution_y = int(res[1])
    sc.render.resolution_percentage = int(b.get("resolution_percentage", 100))
    sc.render.fps = int(b.get("fps", 30))
    sc.frame_start = int(b.get("frame_start", 0))
    sc.frame_end = int(b.get("frame_end", 299))

    if sc.render.engine == 'CYCLES':
        cy = sc.cycles
        cy.device = b.get("device", "CPU")
        cy.samples = int(b.get("samples", 48))
        cy.use_adaptive_sampling = bool(b.get("adaptive", True))
        cy.adaptive_threshold = float(b.get("adaptive_threshold", 0.05))
        cy.adaptive_min_samples = int(b.get("adaptive_min_samples", 8))
        cy.use_denoising = bool(b.get("denoise", True))
        try:
            cy.denoiser = b.get("denoiser", "OPENIMAGEDENOISE")
            cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        except Exception:
            pass
        cy.max_bounces = int(b.get("max_bounces", 6))
        cy.diffuse_bounces = int(b.get("diffuse_bounces", 3))
        cy.glossy_bounces = int(b.get("glossy_bounces", 4))
        cy.transmission_bounces = int(b.get("transmission_bounces", 6))
        cy.transparent_max_bounces = int(b.get("transparent_bounces", 8))
        cy.caustics_reflective = bool(b.get("caustics_reflective", False))
        cy.caustics_refractive = bool(b.get("caustics_refractive", False))
        cy.seed = int(b.get("seed", 7))
        cy.use_animated_seed = False        # 动画种子必须固定，否则逐帧噪点跳变
        cy.sample_clamp_indirect = float(b.get("clamp_indirect", 8.0))
        cy.blur_glossy = float(b.get("filter_glossy", 0.6))

    # 持久化数据：动画渲染时不重复同步场景，CPU 渲染最大的一笔提速
    sc.render.use_persistent_data = bool(b.get("persistent_data", True))

    mb = b.get("motion_blur") or {}
    sc.render.use_motion_blur = bool(mb.get("enabled", False))
    if sc.render.use_motion_blur:
        for attr in ("motion_blur_shutter",):
            try:
                setattr(sc.render, attr, float(mb.get("shutter", 0.5)))
            except Exception:
                pass
        try:
            sc.cycles.motion_blur_position = mb.get("position", "CENTER")
        except Exception:
            pass

    sc.render.film_transparent = bool(b.get("film_transparent", False))
    sc.render.image_settings.file_format = b.get("format", "PNG")
    sc.render.image_settings.color_mode = 'RGBA' if b.get("alpha") else 'RGB'
    sc.render.image_settings.color_depth = '16' if b.get("format") == "OPEN_EXR" else '8'
    sc.render.use_file_extension = True
    sc.render.threads_mode = 'AUTO'
    return sc