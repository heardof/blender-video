# -*- coding: utf-8 -*-
"""G-HANDOFF / G-ALIGN：设计↔实现差异台账必须无未仲裁偏差。"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, load, report, chk


def main():
    work = work_of(sys.argv)
    hs = load(os.path.join(work, "src", "handoff-spec.json"))
    diff = load(os.path.join(work, "src", "design-code-diff.json"))
    checks = []
    if hs is None and diff is None:
        report("G-HANDOFF", "PASS",
               [chk("单专家直出模式", True, "无交接单/差异台账，降级 N/A")], work, na=True)
        return
    checks.append(chk("交接单存在", hs is not None, "src/handoff-spec.json"))
    checks.append(chk("差异台账存在", diff is not None, "src/design-code-diff.json"))
    if diff:
        els = diff.get("elements", [])
        open_ = [e.get("id") for e in els
                 if e.get("verdict") in ("偏差", "缺失") and not e.get("arbitration")]
        checks.append(chk("无未仲裁偏差", not open_, ", ".join(str(x) for x in open_) or "全部已仲裁"))
        missing = [e.get("id") for e in els if e.get("verdict") == "缺失"]
        checks.append(chk("无缺失元素", not missing, ", ".join(str(x) for x in missing) or "无缺失"))
    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-HANDOFF", verdict, checks, work)


if __name__ == "__main__":
    main()