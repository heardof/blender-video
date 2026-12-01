# -*- coding: utf-8 -*-
"""G-ELEM-LAND：置景元素落地率。

事实源：src/build-report.json（构建器逐元素结果）+ src/scene-graph.json（真实场景）。
判据：落地率 ≥90%，无 BLOCKED，且每个落地元素在真实场景里能找到对应对象。
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, load, need_graph, report, chk


def main():
    work = work_of(sys.argv)
    g = need_graph(work)
    rep = load(os.path.join(work, "src", "build-report.json"), {}) or {}
    els = rep.get("elements", [])
    checks = []
    if not els:
        report("G-ELEM-LAND", "FAIL", [chk("build-report 有元素记录", False, "构建器没跑或没有元素")], work)
        return
    ok = [e for e in els if e.get("status") == "OK"]
    blocked = [e for e in els if e.get("status") == "BLOCKED"]
    rate = len(ok) / max(1, len(els))
    checks.append(chk("落地率 ≥90%", rate >= 0.90, f"{len(ok)}/{len(els)} = {rate:.1%}"))
    checks.append(chk("无 BLOCKED 元素", not blocked,
                      ", ".join(f"{e['id']}({e.get('reason','')[:40]})" for e in blocked) or "无"))

    names = {o["name"] for o in g["objects"]}
    ids = {o.get("element_id") for o in g["objects"] if o.get("element_id")}
    missing = [e["id"] for e in ok if e.get("object") and e["object"] not in names
               and e["id"] not in ids]
    checks.append(chk("落地元素在真实场景中存在", not missing, ", ".join(missing) or "全部命中"))

    zero = [e["id"] for e in ok if e.get("tris", 0) == 0 and e.get("source") != "scatter"]
    checks.append(chk("落地元素面数 >0", not zero, ", ".join(zero) or "全部有几何", warn_only=True))

    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-ELEM-LAND", verdict, checks, work)


if __name__ == "__main__":
    main()