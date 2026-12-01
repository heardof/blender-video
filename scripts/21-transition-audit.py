# -*- coding: utf-8 -*-
"""G-TRANSITION：转场覆盖率、动机、类型多样性、闪白上限。

单场景片（只有一个镜头）自动降级 N/A —— 没有边界就没有转场，不追溯判死。
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, load, report, chk


def main():
    work = work_of(sys.argv)
    sb = load(os.path.join(work, "src", "storyboard.json"), {}) or {}
    tp = load(os.path.join(work, "src", "transition-plan.json"), {}) or {}
    shots = sb.get("shots", [])
    bounds = tp.get("boundaries", [])
    if len(shots) <= 1:
        report("G-TRANSITION", "PASS",
               [chk("单镜头片无需转场", True, f"{len(shots)} 个镜头")], work, na=True)
        return
    checks = []
    need = len(shots) - 1
    checks.append(chk("场景边界覆盖率 100%", len(bounds) >= need, f"{len(bounds)}/{need}"))
    nomotive = [b.get("from", "?") for b in bounds if not b.get("motivation")]
    checks.append(chk("每个转场有动机", not nomotive, ", ".join(nomotive) or "全部有动机"))
    types = {b.get("type") for b in bounds}
    checks.append(chk("转场类型 ≥3 种", len(types) >= 3, f"{len(types)} 种: {', '.join(sorted(t for t in types if t))}"))
    noDur = [b.get("from", "?") for b in bounds if not b.get("duration_f")]
    checks.append(chk("时长与缓动写死", not noDur, ", ".join(noDur) or "齐全"))
    flash = [b for b in bounds if float(b.get("flash_peak", 1.0)) > 1.6]
    checks.append(chk("闪白峰值 ≤1.6", not flash, f"{len(flash)} 处超标"))
    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-TRANSITION", verdict, checks, work)


if __name__ == "__main__":
    main()