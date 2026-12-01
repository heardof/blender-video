# -*- coding: utf-8 -*-
"""G-CLOCK：确定性与可 seek。

Blender 天然由 frame 驱动，但仍要卡：
  1) 动画必须是关键帧/驱动器，不能靠脚本里的时间函数
  2) Cycles 种子固定，use_animated_seed=False
  3) 相机必须有关键帧（否则「运镜」只是写在文档里）
  4) 源码里不得出现 time.time()/datetime.now()/random 无种子
"""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, need_graph, report, chk

BAD = [r"time\.time\(", r"datetime\.now\(", r"perf_counter\(", r"random\.(random|randint|uniform)\("]


def main():
    work = work_of(sys.argv)
    g = need_graph(work)
    checks = []

    cy = g.get("cycles") or {}
    if g["render"]["engine"] == "CYCLES":
        checks.append(chk("Cycles 动画种子固定", cy.get("animated_seed") is False,
                          f"animated_seed={cy.get('animated_seed')}"))

    cams = [o for o in g["objects"] if o["type"] == "CAMERA"]
    checks.append(chk("存在相机", bool(cams), f"{len(cams)} 台"))
    if cams:
        c = cams[0]
        anim = c.get("anim")
        nkeys = sum(ch["keys"] for ch in (anim or {}).get("channels", []))
        checks.append(chk("相机有关键帧运镜", nkeys >= 2, f"{nkeys} 个关键帧"))
        rng = g["frame_range"]
        if anim and anim.get("channels"):
            last = max(ch["range"][1] for ch in anim["channels"])
            checks.append(chk("运镜覆盖片尾", last >= rng[1] - 2, f"最后关键帧 {last} / 片尾 {rng[1]}"))

    animated = g["totals"]["animated_objects"]
    checks.append(chk("场景有动画对象", animated >= 1, f"{animated} 个"))

    hits = []
    src = os.path.join(work, "src")
    for root, _, files in os.walk(src):
        if "spec" in root:
            continue
        for fn in files:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(root, fn)
            try:
                txt = open(p, encoding="utf-8").read()
            except Exception:
                continue
            for pat in BAD:
                if re.search(pat, txt):
                    hits.append(f"{fn}:{pat}")
    checks.append(chk("源码无实时时钟/无种子随机", not hits, "; ".join(hits[:3]) or "干净"))

    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-CLOCK", verdict, checks, work)


if __name__ == "__main__":
    main()