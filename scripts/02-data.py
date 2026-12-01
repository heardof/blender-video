# -*- coding: utf-8 -*-
"""F3修复：数据核实助手 —— 下载官方PDF，PyMuPDF提取，产出 research-data.json
不再空跑：每个配置里的数据源都会生成待核实条目，核实后填入数值。
"""
import json, os, subprocess
from common import cfg, step_banner, workdir

def main():
    work = workdir()
    sources = cfg("step2_内容.dataSources", [])
    step_banner(2, "数据核实（F3修复）",
        "为每个数据源生成核实清单（官方原文出处/口径/数值待填）",
        "确认每个数字都有官方原文出处",
        "step2_内容.dataSources")
    if not sources:
        print("配置里没有数据源，跳过。")
        return

    research_dir = os.path.join(work, "research")
    os.makedirs(research_dir, exist_ok=True)
    entries = []
    for s in sources:
        name = s.get("name", "未命名")
        url = s.get("url", "")
        metric = s.get("metric", "")
        print(f"\n--- {name} ---")
        print(f"  报告页: {url}")
        print(f"  核实指标: {metric}")
        entries.append({
            "name": name, "url": url, "metric": metric,
            "value": "", "report": "", "year": "", "published": "",
            "context": "", "caveat": "", "verified": False
        })
    out = os.path.join(work, "src", "research-data.json")
    if os.path.exists(out):
        print(f"\n已存在 {out}，保留现有核实结果。")
    else:
        json.dump(entries, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"\n核实清单已生成：{out}")
    print("\n>>> 详见 references/DATA-RULE.md：下载PDF→PyMuPDF提取→核实数字→填回")
    print(">>> 未核实(value为空/verified=false)的数字必须在画面上留'数据待填入'占位")

if __name__ == "__main__":
    main()
