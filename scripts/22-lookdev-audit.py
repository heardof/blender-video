# -*- coding: utf-8 -*-
"""G-LOOKDEV：真实感五件套 + 色彩管理 + 合成栈顺序。

五件套（缺一项画面就是塑料玩具）：
  1) World 有环境（HDRI / 程序天空），金属才有东西可反射
  2) 立面有三层结构（幕墙 cols×rows 或贴图）
  3) 每个体量接地（由 G-SCENE 卡，这里复核英雄主体）
  4) 顶部非平切（冠/设备层/收分）
  5) 真实光照与阴影（Cycles 自带，检查灯数与光比）
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, need_graph, spec, report, chk

ORDER = ["CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeLensdist",
         "CompositorNodeColorBalance", "CompositorNodeMixRGB", "CompositorNodeComposite"]


def main():
    work = work_of(sys.argv)
    g = need_graph(work)
    checks = []

    w = g.get("world") or {}
    has_env = bool(w.get("env_texture")) or bool(w.get("sky"))
    checks.append(chk("World 有环境光照（HDRI/程序天空）", has_env,
                      w.get("hdri") or "flat_color —— 金属会渲成死黑塑料"))
    checks.append(chk("World strength >0", (w.get("strength") or 0) > 0,
                      f"strength={w.get('strength')}"))

    lights = [o for o in g["objects"] if o["type"] == "LIGHT"]
    checks.append(chk("灯光 ≥3（三点光起步）", len(lights) >= 3, f"{len(lights)} 盏"))
    types = {o["light"]["type"] for o in lights}
    checks.append(chk("有面光或日光塑造明暗", bool(types & {"AREA", "SUN"}), ", ".join(sorted(types))))
    energies = sorted((o["light"]["energy"] for o in lights), reverse=True)
    if len(energies) >= 2 and energies[1] > 0:
        ratio = energies[0] / energies[1]
        checks.append(chk("主补光比在 1.5–8 之间", 1.5 <= ratio <= 8.0, f"{ratio:.2f}:1", warn_only=True))

    cm = g.get("color_management", {})
    checks.append(chk("色彩管理非 Standard", cm.get("view_transform") in ("AgX", "Filmic"),
                      cm.get("view_transform", "")))

    cy = g.get("cycles") or {}
    if g["render"]["engine"] == "CYCLES":
        checks.append(chk("开启降噪", bool(cy.get("denoise")), cy.get("denoiser", "")))
        checks.append(chk("动画种子固定", cy.get("animated_seed") is False,
                          f"seed={cy.get('seed')} animated={cy.get('animated_seed')}"))
        checks.append(chk("glossy 弹射 ≥2（反射不假）", cy.get("glossy_bounces", 0) >= 2,
                          str(cy.get("glossy_bounces"))))

    # 立面结构：幕墙网格或贴图
    facades = [m for o in g["objects"] if o["type"] == "MESH"
               for m in (o.get("materials") or []) if m and m.get("facade_grid")]
    tex_mats = [m for o in g["objects"] if o["type"] == "MESH"
                for m in (o.get("materials") or []) if m and m.get("textures")]
    checks.append(chk("立面有可读结构（幕墙网格或贴图）", bool(facades or tex_mats),
                      f"幕墙材质 {len(facades)} 个 / 带贴图材质 {len(tex_mats)} 个"))

    # 贴图色彩空间
    wrong_cs = []
    for o in g["objects"]:
        for m in (o.get("materials") or []):
            if not m:
                continue
            for t in m.get("textures", []):
                nm = (t["name"] or "").lower()
                noncolor = any(k in nm for k in ("rough", "metal", "normal", "_nrm", "ao", "disp"))
                if noncolor and t["colorspace"] == "sRGB":
                    wrong_cs.append(f"{m['name']}/{t['name']}")
                if not noncolor and t["colorspace"] == "Non-Color" and "base" in nm:
                    wrong_cs.append(f"{m['name']}/{t['name']}")
    checks.append(chk("贴图色彩空间正确", not wrong_cs, "; ".join(wrong_cs[:3]) or "无错配"))

    # 合成栈顺序
    nodes = [n["type"] for n in g.get("compositor_nodes", [])]
    if nodes:
        idx = [ORDER.index(t) for t in nodes if t in ORDER]
        checks.append(chk("合成栈顺序正确", idx == sorted(idx), " → ".join(nodes)))
        glare = next((n for n in g["compositor_nodes"] if n["type"] == "CompositorNodeGlare"), None)
        checks.append(chk("有辉光节点", glare is not None, "Glare", warn_only=True))
    else:
        checks.append(chk("启用合成", False, "未启用 Compositor", warn_only=True))

    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-LOOKDEV", verdict, checks, work)


if __name__ == "__main__":
    main()