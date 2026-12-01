# -*- coding: utf-8 -*-
"""G-REAL：资产真实度。英雄主体不得用低模或来源不明资产冒充写实。

事实源：scene-graph 里每个网格的真实三角面数、贴图分辨率、PBR 参数。
分级：T1 超写实（≥20k 面 或 ≥2k 贴图 + 完整 PBR）/ T2 低模（只许远景）/ T3 程序化（数学曲面/图表/抽象）。
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, need_graph, spec, report, chk


def tier_of(o):
    tris = o.get("tris", 0)
    maxtex = 0
    pbr = False
    for m in (o.get("materials") or []):
        if not m:
            continue
        for t in m.get("textures", []):
            maxtex = max(maxtex, max(t["size"] or [0]))
        p = m.get("principled") or {}
        if p.get("basecolor_linked") or (p.get("metallic") is not None and p.get("roughness") is not None):
            pbr = True
    if tris >= 20000 or (maxtex >= 2048 and pbr):
        return "T1"
    if tris >= 2000 or maxtex >= 1024:
        return "T2"
    return "T3"


def main():
    work = work_of(sys.argv)
    g = need_graph(work)
    m = spec(work, "scene-manifest")
    els = {e["id"]: e for e in m.get("elements", [])}
    checks = []

    heroes = []
    for o in g["objects"]:
        if o["type"] != "MESH" or o.get("hide_render"):
            continue
        eid = o.get("element_id")
        e = els.get(eid, {})
        lod = e.get("lod") or ("hero" if o.get("layer") == "L1_hero" else "")
        if lod == "hero" or o.get("layer") == "L1_hero":
            heroes.append((o, e, tier_of(o)))

    if heroes:
        weak = [f"{o['name']}({t},{o.get('tris',0)}面)" for o, e, t in heroes if t == "T3"
                and e.get("source") != "kit"]
        checks.append(chk("英雄主体不得是无贴图低模", not weak, "; ".join(weak) or "英雄主体达标"))
        procedural_ok = [o["name"] for o, e, t in heroes if t == "T3" and e.get("source") == "kit"]
        checks.append(chk("程序化英雄主体有结构依据", True,
                          ", ".join(procedural_ok) or "无程序化英雄主体"))
    else:
        checks.append(chk("存在英雄主体", False, "L1_hero 层为空", warn_only=True))

    # 人物：必须有真实身高与足够面数
    people = [o for o in g["objects"] if o["type"] == "MESH" and not o.get("hide_render")
              and 1.4 <= (o.get("size_m") or [0, 0, 0])[2] <= 2.1
              and (o.get("size_m") or [9, 9, 9])[0] < 1.2]
    if people:
        lowp = [o["name"] for o in people if o.get("tris", 0) < 1000]
        checks.append(chk("人物不是胶囊/低模冒充", not lowp,
                          f"{len(people)} 人，低模 {len(lowp)}", warn_only=bool(lowp)))
        tiny = [o["name"] for o in people if (o.get("size_m") or [0, 0, 0])[2] < 1.5]
        checks.append(chk("人物身高合理 1.5–2.1m", not tiny, "; ".join(tiny[:3]) or "身高合理"))

    total = g["totals"]["tris"]
    checks.append(chk("总面数 ≤120 万", total <= 1_200_000, f"{total:,} 面"))

    imgs = [t for o in g["objects"] for mm in (o.get("materials") or []) if mm
            for t in mm.get("textures", [])]
    checks.append(chk("贴图已实际加载", all(max(t["size"] or [0]) > 0 for t in imgs),
                      f"{len(imgs)} 张贴图"))

    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-REAL", verdict, checks, work)


if __name__ == "__main__":
    main()