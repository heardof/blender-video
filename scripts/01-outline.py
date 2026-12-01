# -*- coding: utf-8 -*-
"""第0/2步：专家任务书生成器 —— 从 config/production-team.json（完整制作团队登记表）读取专家提示词，
填充项目上下文后，为「制片人 / 故事总监 / 领域专家 / 受众与学习顾问 / 编剧 / 素材总监」生成提示词。

产出：
  - config/expert-prompts.json   （兼容旧链路：按专家 id 索引的已填充提示词）
  - 每位专家的完整任务书（含输入嵌入/验收自检）请用：python scripts/16-team-dispatch.py step 2
"""
import os, sys, json, re
sys.stdout.reconfigure(encoding="utf-8")
from common import BASE, cfg, step_banner, ask_continue

TEAM_FILE = os.path.join(BASE, "config", "production-team.json")

def load_team():
    return json.load(open(TEAM_FILE, encoding="utf-8"))

def build_context():
    brief = {}
    wd = cfg("_runtime.workdir", "")
    bp = os.path.join(wd, "config", "production-brief.json") if wd else ""
    if bp and os.path.exists(bp):
        brief = json.load(open(bp, encoding="utf-8"))
    aud = (brief.get("audience") or {}).get("who") if brief else None
    return {
        "TOPIC": cfg("step1_主题.topic") or brief.get("topic", ""),
        "TITLE": cfg("step1_主题.videoTitle") or brief.get("title", ""),
        "AUDIENCE": cfg("step1_主题.targetAudience") or aud or "",
        "DURATION": str(cfg("step1_主题.totalDurationTarget") or brief.get("duration_sec", "")),
        "LANGUAGE": cfg("step1_主题.language") or brief.get("language", "zh-CN"),
        "BRIEF": json.dumps(brief, ensure_ascii=False) if brief else "（production-brief.json 尚未生成，请先派发 producer）",
        "STYLE": "（style-bible 尚未生成）",
    }

def fill(text, ctx):
    return re.sub(r"\{\{\s*([A-Z_]+)\s*\}\}", lambda m: str(ctx.get(m.group(1), "")), text or "")

def main():
    team = load_team()
    ctx = build_context()
    experts = {e["id"]: e for e in team["experts"]}
    step_banner(2, "内容专家团（完整制作团队版）",
        "从团队登记表生成 制片人/故事总监/领域专家/受众顾问 的提示词，领域专家联网核实数据",
        "看故事骨架 story-spine.json、大纲 outline.json、证据台账 evidence-ledger.json、学习设计 learning-design.json",
        "config/production-team.json 中各专家的 system_prompt / tasks / acceptance")

    want = ["producer", "story-supervisor", "domain-expert", "story-supervisor", "screenwriter", "asset-supervisor"]
    out = {}
    for eid in want:
        e = experts.get(eid)
        if not e:
            continue
        out[eid] = fill(e["system_prompt"], ctx) + "\n\n【项目上下文】" + json.dumps(
            {k: v for k, v in ctx.items() if k not in ("BRIEF", "STYLE")}, ensure_ascii=False) + \
            "\n【任务】" + "；".join(fill(t, ctx) for t in e["tasks"]) + \
            "\n【产出格式】" + fill(e["output_format"], ctx)
    # 旧链路别名兼容
    out["security"] = out.get("domain-expert", "")
    out["writer"] = out.get("screenwriter", "")
    out["asset"] = out.get("asset-supervisor", "")
    data_sources = cfg("step2_内容.dataSources", [])
    if data_sources:
        out["security"] += "\n【数据来源（须核对官方原文）】" + json.dumps(data_sources, ensure_ascii=False)

    path = os.path.join(BASE, "config", "expert-prompts.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"专家提示词已生成（来源：production-team.json）：{path}")
    print(f"包含：{', '.join(out.keys())}")
    print("\n【领域专家 prompt 预览】\n" + out["security"][:500] + "...")
    print("\n>>> 完整任务书（含输入嵌入/验收自检）请运行：python scripts/16-team-dispatch.py step 2")
    ask_continue(2)

if __name__ == "__main__":
    main()
