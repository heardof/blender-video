# -*- coding: utf-8 -*-
"""确定性场景构建器：spec JSON → 真实 .blend

用法：
  blender -b --factory-startup -P build_scene.py -- <项目目录> [--save] [--frame N] [--out png]

读取（缺哪份就用默认值，但会记进 build-report.json）：
  src/spec/scene-manifest.json   置景清单（八层 L0–L7，每元素 12 字段）
  src/spec/material-spec.json   材质规格
  src/spec/light-plan.json      灯光与世界环境
  src/spec/camera-plan.json     摄影方案（关键帧 + 景深）
  src/spec/render-budget.json   渲染预算
  src/spec/post-stack.json      合成栈
  src/spec/fx-spec.json         体积雾等

产出：
  out/scene.blend            真实场景（可被 Blender GUI 打开继续手改）
  src/build-report.json      逐元素落地结果 + 未落地原因
  src/scene-graph.json       真实场景图（所有闸门的事实源）

铁律：
  · 本脚本是唯一的场景生成入口。禁止用字符串替换改场景代码。
  · 同一份 spec + 同一 seed → 同一场景。所有随机走 core.rng(seed)。
  · 元素落地失败必须记 BLOCKED 并写明原因，禁止静默跳过。
"""
import os
import sys
import json
import math
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import core, materials as MAT, world_light as WL, camera as CAM, prims, compositor as COMP, assets as AS  # noqa


def argv_after_ddash():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def build(work):
    spec_dir = os.path.join(work, "src", "spec")
    pub = os.path.join(work, "public")
    manifest = load(os.path.join(spec_dir, "scene-manifest.json"), {}) or {}
    matspec = load(os.path.join(spec_dir, "material-spec.json"), {}) or {}
    lightplan = load(os.path.join(spec_dir, "light-plan.json"), {}) or {}
    camplan = load(os.path.join(spec_dir, "camera-plan.json"), {}) or {}
    budget = load(os.path.join(spec_dir, "render-budget.json"), {}) or {}
    post = load(os.path.join(spec_dir, "post-stack.json"), {}) or {}
    fx = load(os.path.join(spec_dir, "fx-spec.json"), {}) or {}

    seed = int(manifest.get("seed", budget.get("seed", 7)))
    sc = core.reset_scene(float(manifest.get("unit_scale", 1.0)))
    layers = core.ensure_layers()

    frames = int(budget.get("frames", 300))
    budget.setdefault("frame_start", 0)
    budget.setdefault("frame_end", frames - 1)
    COMP.setup_render(budget)

    # 1) 材质
    matlib = MAT.build_all(matspec.get("materials"), tex_root=pub)
    for fm in (matspec.get("facades") or []):
        matlib[fm["id"]] = MAT.window_grid_material(
            fm["id"], int(fm.get("cols", 12)), int(fm.get("rows", 40)),
            lit_ratio=float(fm.get("lit_ratio", 0.35)), seed=seed,
            wall=fm.get("wall", "#1b2230"), lit=fm.get("lit", "#ffd9a0"),
            strength=float(fm.get("emission_strength", 2.4)))

    # 2) 世界与灯光
    WL.build_lights(lightplan, asset_root=pub)
    WL.setup_atmosphere(fx.get("atmosphere"))

    # 3) 逐元素置景
    report = {"workdir": work, "seed": seed, "elements": [], "missing_specs": []}
    for name, obj in (("scene-manifest", manifest), ("material-spec", matspec),
                      ("light-plan", lightplan), ("camera-plan", camplan),
                      ("render-budget", budget), ("post-stack", post)):
        if not obj:
            report["missing_specs"].append(name)

    protos = {}
    for el in (manifest.get("elements") or []):
        eid = el.get("id") or el.get("name") or "elem"
        rec = {"id": eid, "layer": core.layer_of(el.get("layer")),
               "source": el.get("source", "kit"), "status": "OK", "reason": ""}
        try:
            ob = _make_element(el, matlib, pub, seed, layers, protos)
            if ob is None:
                rec["status"] = "BLOCKED"; rec["reason"] = "构建器返回 None"
            else:
                col = layers[rec["layer"]]
                core.link_to(ob, col)
                gmode = el.get("ground", "sit")
                if el.get("source") != "scatter":
                    core.ground_object(ob, gmode, float(el.get("ground_z", 0.0)))
                bpy.context.view_layer.update()
                mn, mx = core.bbox_world(ob)
                rec["bbox"] = [round(v, 4) for v in mn + mx]
                rec["size_m"] = [round(mx[i] - mn[i], 4) for i in range(3)]
                rec["tris"] = AS.mesh_stats(ob)["tris"]
                rec["object"] = ob.name
                ob["_element_id"] = eid
                ob["_layer"] = rec["layer"]
        except Exception as e:
            rec["status"] = "BLOCKED"
            rec["reason"] = f"{type(e).__name__}: {e}"
            rec["trace"] = traceback.format_exc()[-600:]
        report["elements"].append(rec)

    # 4) 散布（群像 / 植被 / 道具）
    for sc_spec in (manifest.get("scatters") or []):
        rec = {"id": sc_spec.get("id", "scatter"), "layer": core.layer_of(sc_spec.get("layer")),
               "source": "scatter", "status": "OK", "reason": ""}
        try:
            proto = protos.get(sc_spec.get("proto"))
            if proto is None:
                proto = bpy.data.objects.get(sc_spec.get("proto", ""))
            if proto is None:
                raise ValueError(f"找不到散布原型 {sc_spec.get('proto')}")
            col = layers[rec["layer"]]
            obs = prims.scatter(sc_spec.get("id", "scatter"), proto,
                                int(sc_spec.get("count", 20)),
                                sc_spec.get("area", [[-20, 20], [-20, 0]]),
                                seed=int(sc_spec.get("seed", seed)),
                                z=float(sc_spec.get("z", 0.0)),
                                scale_jitter=float(sc_spec.get("scale_jitter", 0.1)),
                                min_dist=float(sc_spec.get("min_dist", 0.0)),
                                avoid=sc_spec.get("avoid") or manifest.get("camera_corridor"),
                                collection=col)
            rec["count"] = len(obs)
            rec["requested"] = int(sc_spec.get("count", 20))
            rec["tris"] = sum(AS.mesh_stats(o)["tris"] for o in obs)
            if len(obs) < int(sc_spec.get("count", 20)):
                rec["status"] = "PARTIAL"
                rec["reason"] = "min_dist 约束下摆不下全部数量"
        except Exception as e:
            rec["status"] = "BLOCKED"; rec["reason"] = f"{type(e).__name__}: {e}"
        report["elements"].append(rec)

    # 5) 摄影
    prims.hide_protos(protos)
    cam = CAM.make_camera(camplan.get("camera") or camplan, frames=frames)
    report["camera"] = {"lens_mm": cam.data.lens, "keys": len(camplan.get("camera", {}).get("keys", [])),
                        "dof": cam.data.dof.use_dof}

    # 6) 合成
    COMP.build_compositor(post)

    # 7) 落盘
    out_dir = os.path.join(work, "out")
    os.makedirs(out_dir, exist_ok=True)
    blend = os.path.join(out_dir, "scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    report["blend"] = blend
    ok = sum(1 for e in report["elements"] if e["status"] == "OK")
    report["landing_rate"] = round(ok / max(1, len(report["elements"])), 4)
    with open(os.path.join(work, "src", "build-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("BUILD_JSON=" + json.dumps({
        "blend": blend, "elements": len(report["elements"]), "ok": ok,
        "landing_rate": report["landing_rate"],
        "blocked": [e["id"] for e in report["elements"] if e["status"] == "BLOCKED"]},
        ensure_ascii=False))
    return report


def _make_element(el, matlib, pub, seed, layers, protos):
    src = (el.get("source") or "kit").lower()
    name = el.get("id") or el.get("name") or "obj"
    loc = el.get("loc") or [0, 0, 0]
    mat = matlib.get(el.get("material"))
    size = el.get("size") or [1, 1, 1]

    if src == "asset":
        path = el.get("asset") or ""
        path = path if os.path.isabs(path) else os.path.join(pub, path)
        objs = AS.import_asset(path)
        ob = AS.join_meshes(objs, name)
        if ob is None:
            raise ValueError("导入后没有网格")
        # 作为散布原型或明确要求静态时，先烘姿态，避免副本共用骨架塌回原点
        if el.get("proto") or el.get("bake_pose"):
            AS.bake_static(ob, objs, action=el.get("action"),
                           frame=int(el.get("pose_frame", 0)))
        if el.get("decimate"):
            AS.decimate(ob, el.get("decimate"))
        AS.normalize(ob, target_height=float(el.get("target_height", 1.74)),
                     face=el.get("face", "keep"), ground="float")
        core.apply_transform(ob, loc=loc, rot_deg=el.get("rot"), scale=el.get("scale"))
        if el.get("material"):
            MAT.assign(ob, mat)
        if el.get("proto"):
            protos[el["proto"]] = ob
        return ob

    if src == "primitive":
        ob = prims.primitive(el.get("kind", "cube"), name, size, loc,
                             seg=int(el.get("segments", 32)))
        prims.uv_project(ob, el.get("uv", "SMART"))
        core.apply_transform(ob, rot_deg=el.get("rot"), scale=el.get("scale"))
        MAT.assign(ob, mat)
        if el.get("proto"):
            protos[el["proto"]] = ob
        return ob

    if src == "proto":
        # 只建原型不摆位，交给 scatters 使用
        ob = prims.primitive(el.get("kind", "cube"), name, size, loc)
        prims.uv_project(ob)
        MAT.assign(ob, mat)
        protos[el.get("proto") or name] = ob
        return ob

    # kit 构件
    kind = el.get("kind") or "building"
    fn = prims.KIT.get(kind)
    if fn is None:
        raise ValueError(f"未知构件 kind={kind}，可用: {list(prims.KIT)}")
    kw = dict(el.get("params") or {})
    kw.setdefault("name", name)
    kw.setdefault("loc", loc)
    if kind == "building":
        kw.setdefault("w", size[0]); kw.setdefault("d", size[1]); kw.setdefault("h", size[2])
        kw["facade_mat"] = mat or matlib.get(el.get("facade_material"))
        kw["shell_mat"] = matlib.get(el.get("shell_material"))
        kw.setdefault("seed", seed)
    elif kind == "lattice_tower":
        kw.setdefault("height", size[2])
        kw["mat"] = mat
    elif kind in ("water", "terrain"):
        kw.setdefault("size", (size[0], size[1]))
        kw["loc"] = tuple(loc)
        kw["mat"] = mat
        if kind == "terrain":
            kw.setdefault("seed", seed)
    elif kind == "road":
        kw.setdefault("length", size[1]); kw.setdefault("width", size[0])
        kw["mat"] = mat
    elif kind == "railing":
        kw.setdefault("length", size[0]); kw["mat"] = mat
    elif kind == "street_lamp":
        kw.setdefault("height", size[2])
        kw["mat"] = mat
        kw["emit_mat"] = matlib.get(el.get("emit_material"))
    elif kind == "tree":
        kw.setdefault("height", size[2])
        kw.setdefault("seed", seed)
        kw["trunk_mat"] = matlib.get(el.get("trunk_material"))
        kw["leaf_mat"] = mat or matlib.get(el.get("leaf_material"))
    ob = fn(**kw)
    core.apply_transform(ob, rot_deg=el.get("rot"), scale=el.get("scale"))
    if el.get("proto"):
        protos[el["proto"]] = ob
    return ob


if __name__ == "__main__":
    args = argv_after_ddash()
    if not args:
        raise SystemExit("用法: blender -b -P build_scene.py -- <项目目录> [--frame N --out png]")
    work = os.path.abspath(args[0])
    rep = build(work)
    if "--frame" in args:
        i = args.index("--frame")
        f = int(args[i + 1])
        outp = args[args.index("--out") + 1] if "--out" in args else os.path.join(work, "out", f"preview_{f:04d}.png")
        bpy.context.scene.frame_set(f)
        bpy.context.scene.render.filepath = outp
        bpy.ops.render.render(write_still=True)
        print("PREVIEW=" + outp)