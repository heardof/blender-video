# -*- coding: utf-8 -*-
"""G-SCENE：八层置景完整性 + 12 字段 + 零占位词 + 镜头走廊 + 留白。

事实源：src/spec/scene-manifest.json（设计）+ src/scene-graph.json（真实集合与对象）。
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, need_graph, spec, report, chk, PLACEHOLDERS

LAYERS = ["L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7"]
FIELDS = ["id", "name", "layer", "source", "loc", "size", "material", "ground"]


def main():
    work = work_of(sys.argv)
    g = need_graph(work)
    m = spec(work, "scene-manifest")
    els = m.get("elements", [])
    scs = m.get("scatters", [])
    checks = []
    if not els:
        report("G-SCENE", "FAIL", [chk("有置景元素", False)], work)
        return

    have = {str(e.get("layer", ""))[:2] for e in els} | {str(s.get("layer", ""))[:2] for s in scs}
    # L6 大气可由 fx-spec 的 atmosphere 承担
    fx = spec(work, "fx-spec")
    if (fx.get("atmosphere") or {}).get("enabled"):
        have.add("L6")
    missing = [l for l in LAYERS if l not in have]
    checks.append(chk("八层 L0–L7 齐全", not missing, "缺: " + ", ".join(missing) if missing else "八层齐全"))

    bad = []
    for e in els:
        miss = [f for f in FIELDS if f not in e]
        # 材质可由 facade_material / shell_material / leaf_material 等专用槽承担
        if "material" in miss and any(k in e for k in
                                     ("facade_material", "shell_material", "leaf_material", "emit_material")):
            miss.remove("material")
        # 资产类元素的尺寸由 target_height 决定，不写 size
        if "size" in miss and e.get("source") == "asset" and "target_height" in e:
            miss.remove("size")
        if miss:
            bad.append(f"{e.get('id','?')}缺{','.join(miss)}")
    checks.append(chk("每元素核心字段齐全", not bad, "; ".join(bad[:4]) or "字段齐全"))

    ph = []
    blob = str(m)
    for w in PLACEHOLDERS:
        if w in blob:
            ph.append(w)
    checks.append(chk("零占位词", not ph, "命中: " + ", ".join(ph) if ph else "无占位词"))

    corridor = m.get("camera_corridor")
    checks.append(chk("有镜头走廊禁放区", bool(corridor),
                      str(corridor) if corridor else "未定义 camera_corridor，前景可能被挡"))

    # 真实集合落地
    cols = {c["name"]: c["objects"] for c in g["collections"]}
    empty = [l for l in ["L0_terrain", "L1_hero", "L2_mid", "L3_far", "L4_props", "L5_life", "L7_scale_ref"]
             if cols.get(l, 0) == 0]
    checks.append(chk("真实集合非空", not empty, "空集合: " + ", ".join(empty) if empty else "均有对象"))

    # 接地：sit 元素底面必须贴近 ground_z。散布原型被隐藏且不参与求值，跳过。
    protos = {e.get("proto") for e in els if e.get("proto")}
    bad_ground = []
    byid = {o.get("element_id"): o for o in g["objects"] if o.get("element_id")}
    for e in els:
        if e.get("ground", "sit") != "sit" or e.get("id") in protos:
            continue
        o = byid.get(e.get("id"))
        if not o or "bbox_world" not in o or o.get("hide_render"):
            continue
        z0 = float(e.get("ground_z", 0.0))
        if abs(o["bbox_world"][2] - z0) > 0.35:
            bad_ground.append(f"{e['id']}(底面{o['bbox_world'][2]:.2f} 期望{z0})")
    checks.append(chk("sit 元素真实接地", not bad_ground, "; ".join(bad_ground[:4]) or "全部贴地"))

    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-SCENE", verdict, checks, work)


if __name__ == "__main__":
    main()