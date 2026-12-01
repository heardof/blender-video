# -*- coding: utf-8 -*-
"""完整动画制作团队 · 专家调度器
把 config/production-team.json 里的每位专家变成可直接派发的任务书(brief)，
并跟踪每位专家是否真正交付（src/team-reports/<id>.json）。

用法（在项目目录的 scripts/ 下运行，或加 --dir 指定项目目录）：
  python scripts/16-team-dispatch.py list                 # 全团队一览
  python scripts/16-team-dispatch.py list 美术部           # 按部门筛选
  python scripts/16-team-dispatch.py list step 3           # 按步骤筛选
  python scripts/16-team-dispatch.py step 3                # 输出第3步全部专家的任务书（含并行分组）
  python scripts/16-team-dispatch.py brief story-supervisor# 输出单个专家的完整任务书
  python scripts/16-team-dispatch.py brief td --no-embed   # 不嵌入输入文件内容，只列路径
  python scripts/16-team-dispatch.py prompt art-director   # 只输出填好上下文的系统提示词
  python scripts/16-team-dispatch.py board                 # 团队看板：谁交付了、谁还空着
  python scripts/16-team-dispatch.py verify 5              # 校验第5步专家的产出文件是否存在
  python scripts/16-team-dispatch.py log art-director PASS "风格圣经已交付"
  python scripts/16-team-dispatch.py roster                # 生成 references/TEAM-ROSTER.md（全部提示词的可读版）
选项：
  --dir <项目目录>   不读 theme.json 的 _runtime.workdir，直接指定
  --max-chars N      每个嵌入输入文件的最大字符数（默认 6000）
"""
import os, sys, json, re, datetime, argparse
sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))
TEAM_FILE = os.path.join(BASE, "config", "production-team.json")

# ---------- 基础读取 ----------
def load_json(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default

def load_team():
    d = load_json(TEAM_FILE)
    if not d:
        raise SystemExit(f"找不到团队登记表: {TEAM_FILE}")
    return d

def resolve_workdir(arg_dir=None):
    if arg_dir:
        return os.path.abspath(arg_dir)
    conf = load_json(os.path.join(BASE, "config", "theme.json"), {}) or {}
    w = conf.get("_runtime", {}).get("workdir", "")
    if not w:
        raise SystemExit("未设置工作目录：请先运行 00-init.py，或用 --dir 指定项目目录")
    return w

def find_expert(team, key):
    key = key.lower()
    for e in team["experts"]:
        if e["id"].lower() == key or e["name"] == key or e.get("title", "").lower() == key:
            return e
    # 模糊匹配前缀/别名
    cands = [e for e in team["experts"] if e["id"].startswith(key) or key in e["id"]]
    if len(cands) == 1:
        return cands[0]
    raise SystemExit(f"找不到专家 '{key}'，用 list 查看全部 id")

# ---------- 项目上下文 ----------
def build_context(w):
    theme = load_json(os.path.join(w, "config", "theme.json"), {}) or {}
    s1 = theme.get("step1_主题", {}) or {}
    brief = load_json(os.path.join(w, "config", "production-brief.json"))
    style = load_json(os.path.join(w, "src", "style-bible.json"))
    ctx = {
        "TOPIC": s1.get("topic", "") or (brief or {}).get("topic", ""),
        "TITLE": s1.get("videoTitle", "") or (brief or {}).get("title", ""),
        "AUDIENCE": s1.get("targetAudience", "") or ((brief or {}).get("audience", {}) or {}).get("who", ""),
        "DURATION": str(s1.get("totalDurationTarget", "") or (brief or {}).get("duration_sec", "")),
        "LANGUAGE": s1.get("language", "") or (brief or {}).get("language", "zh-CN"),
        "BRIEF": json.dumps(brief, ensure_ascii=False, indent=1) if brief else "（尚未生成 production-brief.json，请以用户原话与 theme.json 为准）",
        "STYLE": (f"{style.get('style_name','')} —— {style.get('one_liner','')}" if style else "（style-bible 尚未生成）"),
    }
    ctx["_theme"] = theme
    return ctx

def fill(text, ctx):
    def rep(m):
        k = m.group(1)
        v = ctx.get(k, "")
        return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return re.sub(r"\{\{\s*([A-Z_]+)\s*\}\}", rep, text or "")

def fmt_steps(steps):
    return "、".join(f"第{s}步" for s in steps)

# ---------- 输入嵌入 ----------
def describe_input(w, rel, max_chars, embed=True):
    p = os.path.join(w, rel)
    if not os.path.exists(p):
        return f"### `{rel}`  ⚠ 尚未生成 —— 若该项为可选请跳过；若为必需，请在报告中标注 BLOCKED 并停止，不要伪造\n"
    if os.path.isdir(p):
        files = []
        for root, _, fs in os.walk(p):
            for f in fs:
                files.append(os.path.relpath(os.path.join(root, f), w))
            if len(files) > 60:
                break
        return f"### `{rel}` （目录，{len(files)} 个文件）\n" + "\n".join(f"- {f}" for f in files[:60]) + "\n"
    if not embed:
        return f"### `{rel}` ✅ 存在（{os.path.getsize(p)} 字节）—— 请用读取工具自行查看\n"
    ext = os.path.splitext(p)[1].lower()
    try:
        if ext == ".json":
            d = load_json(p)
            body = json.dumps(d, ensure_ascii=False, indent=1) if d is not None else open(p, encoding="utf-8").read()
        elif ext in (".ts", ".tsx", ".js", ".mjs", ".html"):
            src = open(p, encoding="utf-8", errors="ignore").read()
            exports = [ln.strip() for ln in src.splitlines() if re.match(r"\s*export\s", ln)]
            body = f"（代码文件 {len(src.splitlines())} 行，导出如下；细节请用读取工具查看）\n" + "\n".join(exports[:80])
        else:
            body = open(p, encoding="utf-8", errors="ignore").read()
    except Exception as e:
        body = f"（读取失败: {e}）"
    if len(body) > max_chars:
        body = body[:max_chars] + f"\n…（已截断，完整文件 {len(body)} 字符，请用读取工具查看 {rel}）"
    return f"### `{rel}` ✅\n```text\n{body}\n```\n"

# ---------- 任务书 ----------
def build_brief(team, e, w, ctx, embed=True, max_chars=6000):
    steps = fmt_steps(e["step"])
    deps = team.get("steps", {})
    step_names = "；".join(f"第{s}步 {deps.get(str(s), '')}" for s in e["step"])
    lines = []
    lines.append(f"# 【专家任务书】{e['name']} · {e.get('title','')}")
    lines.append(f"部门：{e['department']} ｜ 参与步骤：{steps}（{step_names}） ｜ 汇报给：{e.get('reports_to','')}")
    lines.append(f"工作目录（所有路径相对此目录）：`{w}`")
    lines.append("")
    lines.append("## 一、你的身份与工作准则（必须全程遵守）")
    lines.append(fill(e["system_prompt"], ctx))
    lines.append("")
    lines.append("## 二、项目上下文")
    lines.append(f"- 主题：{ctx['TOPIC'] or '（待定）'}")
    lines.append(f"- 片名：{ctx['TITLE'] or '（待定）'}")
    lines.append(f"- 受众：{ctx['AUDIENCE'] or '（待定）'}")
    lines.append(f"- 目标时长：{ctx['DURATION'] or '（待定）'} 秒  ｜ 语言：{ctx['LANGUAGE']}")
    lines.append(f"- 视觉风格：{ctx['STYLE']}")
    lines.append("- 制作需求单：")
    lines.append("```json" if not ctx["BRIEF"].startswith("（") else "```text")
    lines.append(ctx["BRIEF"])
    lines.append("```")
    lines.append("")
    lines.append("## 三、你的任务（逐项完成）")
    for i, t in enumerate(e["tasks"], 1):
        lines.append(f"{i}. {fill(t, ctx)}")
    lines.append(f"使命：{fill(e['mission'], ctx)}")
    lines.append("")
    lines.append("## 四、输入材料")
    for rel in e["inputs"]:
        lines.append(describe_input(w, rel, max_chars, embed))
    lines.append("## 五、产出要求（必须写入以下文件，路径相对工作目录）")
    for o in e["outputs"]:
        lines.append(f"- `{o}`")
    lines.append("")
    lines.append("产出格式（严格遵守字段名，可按需增加字段）：")
    lines.append("```text")
    lines.append(fill(e["output_format"], ctx))
    lines.append("```")
    lines.append("")
    lines.append("## 六、提交前自检（全部满足才算完成）")
    for a in e["acceptance"]:
        lines.append(f"- [ ] {a}")
    lines.append("")
    lines.append("## 七、工作纪律")
    lines.append("- 只写「五、产出要求」列出的文件；不得修改其他专家的产出（发现问题写进 issues，交制片人/总导演处理）。")
    lines.append("- 实事求是：输入缺失、无法联网核实、素材找不到，都要如实写明，禁止编造数据或伪造产出。")
    lines.append(f"- 完成后必须写工作报告 `src/team-reports/{e['id']}.json`：")
    lines.append("```json")
    lines.append(json.dumps({
        "id": e["id"], "name": e["name"], "step": e["step"],
        "verdict": "PASS | REWORK | BLOCKED",
        "summary": "≤200字：做了什么、关键结论",
        "evidence": ["产出文件路径 / 关键数值 / 来源URL"],
        "issues": [{"where": "场景/镜头/句子", "what": "问题", "owner": "责任专家id"}],
        "signed_at": "ISO8601 时间"
    }, ensure_ascii=False, indent=2))
    lines.append("```")
    lines.append("- 最后向制片人返回 ≤200 字摘要：产出路径、关键结论、未解决问题。不要把整个文件内容贴回来。")
    return "\n".join(lines)

# ---------- 并行分组（按同步骤内「尚未生成」的输入依赖做拓扑分层） ----------
REVIEWERS = {"director", "chief-inspector"}  # 评审方固定在最后一组

def parallel_groups(team, step, w=None):
    exps = [e for e in team["experts"] if step in e["step"] and e.get("active", True)
            and e["id"] not in REVIEWERS]
    reviewers = [e["id"] for e in team["experts"] if step in e["step"] and e.get("active", True)
                 and e["id"] in REVIEWERS]
    def needed(rel):
        """该输入是否需要本步骤「尚未排期」的专家产出（已存在的文件不算依赖）"""
        if w and os.path.exists(os.path.join(w, rel)):
            return False
        return True

    groups, remaining, guard = [], list(exps), 0
    while remaining and guard < 10:
        guard += 1
        # 只看尚未排期的专家：上一组已排期的产出视为「将已满足」
        outputs_of = {e["id"]: set(e["outputs"]) for e in remaining}
        remaining_ids = {e["id"] for e in remaining}
        def after_ok(e):
            """显式排序约束：after 可为列表（全步骤生效）或 {step: [ids]}（按步骤生效）"""
            aft = e.get("after", [])
            if isinstance(aft, dict):
                aft = aft.get(str(step), [])
            return not any(a in remaining_ids and a != e["id"] for a in aft)
        ready = [e for e in remaining
                 if after_ok(e) and not any(needed(inp) and any(inp in outputs_of[o] for o in outputs_of if o != e["id"])
                            for inp in e["inputs"])]
        if not ready:
            ready = list(remaining)
        groups.append([e["id"] for e in ready])
        for e in ready:
            remaining.remove(e)
    if reviewers:
        groups.append(reviewers)
    return groups

# ---------- 命令 ----------
def cmd_list(team, args, w=None):
    flt = args[0] if args else None
    print(f"团队：{team['meta']['name']} v{team['meta']['version']}  共 {len(team['experts'])} 位专家")
    print(f"调度协议：{team['meta']['dispatch_protocol']['expert_invocation']}\n")
    hdr = f"{'id':22s} {'专家':10s} {'部门':6s} {'步骤':10s} {'汇报给':18s} 使命"
    print(hdr); print("-" * len(hdr) * 2)
    for dept in team["meta"]["departments"]:
        rows = [e for e in team["experts"] if e["department"] == dept]
        if not rows:
            continue
        if flt and flt not in ("step",) and flt != dept:
            continue
        for e in rows:
            if flt == "step":
                continue
            steps = ",".join(str(s) for s in e["step"])
            print(f"{e['id']:22s} {e['name']:10s} {dept:6s} {steps:10s} {e.get('reports_to',''):18s} {e['mission'][:40]}")
    if flt == "step" and len(args) > 1:
        s = int(args[1])
        print(f"\n第 {s} 步：{team['steps'].get(str(s), '')}")
        print("并行分组（同组可同时派发）：")
        for i, g in enumerate(parallel_groups(team, s, w), 1):
            print(f"  组{i}: {', '.join(g)}")

def cmd_step(team, step, w, embed, max_chars):
    ctx = build_context(w)
    exps = [e for e in team["experts"] if step in e["step"] and e.get("active", True)]
    print(f"========== 第 {step} 步：{team['steps'].get(str(step), '')} ==========")
    print(f"参与专家（{len(exps)}）：{', '.join(e['id'] for e in exps)}")
    print("并行分组（同组可同时派发，组间有依赖需顺序执行）：")
    for i, g in enumerate(parallel_groups(team, step, w), 1):
        print(f"  组{i}: {', '.join(g)}")
    print("派发方式：每位专家用独立子代理(Agent)，把下方其任务书全文作为 prompt；主线程只扮演制片人。\n")
    for e in exps:
        print(build_brief(team, e, w, ctx, embed, max_chars))
        print("\n" + "#" * 80 + "\n")

def cmd_brief(team, key, w, embed, max_chars):
    e = find_expert(team, key)
    print(build_brief(team, e, w, build_context(w), embed, max_chars))

def cmd_prompt(team, key, w):
    e = find_expert(team, key)
    ctx = build_context(w)
    print(f"# {e['name']} · {e.get('title','')}（系统提示词）")
    print(fill(e["system_prompt"], ctx))

def report_path(w, eid):
    return os.path.join(w, "src", "team-reports", f"{eid}.json")

def cmd_board(team, w):
    rp = os.path.join(w, "src", "team-reports")
    reports = {}
    if os.path.isdir(rp):
        for f in os.listdir(rp):
            if f.endswith(".json"):
                d = load_json(os.path.join(rp, f))
                if d:
                    reports[d.get("id", f[:-5])] = d
    print(f"团队看板  工作目录: {w}\n")
    hdr = f"{'步骤':6s} {'id':22s} {'专家':10s} {'状态':9s} 摘要"
    print(hdr); print("-" * 100)
    total_done = 0
    for s in range(9):
        exps = [e for e in team["experts"] if s in e["step"] and e.get("active", True)]
        for e in exps:
            r = reports.get(e["id"])
            if r:
                status = r.get("verdict", "?")
                total_done += 1
                summ = (r.get("summary", "") or "")[:60]
            else:
                status = "—"
                summ = ""
            print(f"{s:<6d} {e['id']:22s} {e['name']:10s} {status:9s} {summ}")
    print("-" * 100)
    print(f"已交付报告：{len(reports)} 份  ｜  专家总数：{len(team['experts'])}")
    missing = [e["id"] for e in team["experts"] if e.get("active", True) and e["id"] not in reports]
    if missing:
        print(f"尚无报告（空座位，CI 不得为相关步骤签字）：{', '.join(missing)}")

def cmd_verify(team, step, w):
    exps = [e for e in team["experts"] if step in e["step"] and e.get("active", True)]
    ok_all = True
    for e in exps:
        missing = []
        for o in e["outputs"]:
            p = os.path.join(w, o)
            if o.endswith("/"):
                if not (os.path.isdir(p) and any(fs for _, _, fs in os.walk(p))):
                    missing.append(o)
            elif not os.path.exists(p):
                missing.append(o)
        r = load_json(report_path(w, e["id"]))
        has_report = r is not None
        status = "OK" if (not missing and has_report) else "缺"
        ok_all &= (status == "OK")
        print(f"[{status}] {e['id']:22s} 报告:{'有' if has_report else '无'}  产出缺失:{missing if missing else '无'}")
    print(f"\n第 {step} 步产出校验：{'全部就绪' if ok_all else '未就绪'}")
    return ok_all

def cmd_log(team, key, verdict, note, w):
    e = find_expert(team, key)
    os.makedirs(os.path.dirname(report_path(w, e["id"])), exist_ok=True)
    existing = load_json(report_path(w, e["id"]), {}) or {}
    d = {
        "id": e["id"], "name": e["name"], "step": e["step"], "verdict": verdict,
        "summary": note,
        "evidence": existing.get("evidence", [o for o in e["outputs"] if os.path.exists(os.path.join(w, o))]),
        "issues": existing.get("issues", []),
        "signed_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    json.dump(d, open(report_path(w, e["id"]), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"已记录 {e['name']} → {verdict}: {report_path(w, e['id'])}")

def cmd_roster(team):
    ctx = {"TOPIC": "{{TOPIC}}", "TITLE": "{{TITLE}}", "AUDIENCE": "{{AUDIENCE}}", "DURATION": "{{DURATION}}",
           "LANGUAGE": "{{LANGUAGE}}", "BRIEF": "…", "STYLE": "…"}
    L = [f"# {team['meta']['name']} · 团队名册与提示词（v{team['meta']['version']}）", "",
         f"> 模型：{team['meta']['model']}  ", f"> 调度：`python scripts/16-team-dispatch.py brief <id>` 生成任务书，用独立子代理派发。", "",
         "## 调度协议", ""]
    for k, v in team["meta"]["dispatch_protocol"].items():
        L.append(f"- **{k}**：{v}")
    L.append("\n## 步骤定义\n")
    for k, v in team["steps"].items():
        L.append(f"- 第{k}步：{v}")
    L.append("\n## 团队总览\n")
    L.append("| id | 专家 | 部门 | 步骤 | 汇报给 | 使命 |")
    L.append("|---|---|---|---|---|---|")
    for e in team["experts"]:
        L.append(f"| `{e['id']}` | {e['name']} | {e['department']} | {','.join(map(str, e['step']))} | {e.get('reports_to','')} | {e['mission']} |")
    L.append("\n---\n\n# 各专家完整提示词与任务\n")
    for dept in team["meta"]["departments"]:
        rows = [e for e in team["experts"] if e["department"] == dept]
        if not rows:
            continue
        L.append(f"\n## {dept}\n")
        for e in rows:
            L.append(f"### {e['name']}（`{e['id']}`）· {e.get('title','')}")
            L.append(f"**使命**：{e['mission']}\n")
            L.append("**系统提示词**：\n")
            L.append("> " + fill(e["system_prompt"], ctx).replace("\n", "\n> ") + "\n")
            L.append("**任务**：")
            for t in e["tasks"]:
                L.append(f"- {t}")
            L.append(f"\n**输入**：{', '.join('`'+i+'`' for i in e['inputs'])}  ")
            L.append(f"**产出**：{', '.join('`'+o+'`' for o in e['outputs'])}\n")
            L.append("<details><summary>产出格式</summary>\n\n```text\n" + e["output_format"] + "\n```\n</details>\n")
            L.append("**验收标准**：")
            for a in e["acceptance"]:
                L.append(f"- [ ] {a}")
            L.append("")
    out = os.path.join(BASE, "references", "TEAM-ROSTER.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8").write("\n".join(L))
    print(f"团队名册已生成：{out}")

def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("cmd", choices=["list", "step", "brief", "prompt", "board", "verify", "log", "roster"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--dir")
    ap.add_argument("--no-embed", action="store_true")
    ap.add_argument("--max-chars", type=int, default=6000)
    a = ap.parse_args()
    team = load_team()
    if a.cmd == "roster":
        cmd_roster(team); return
    try:
        w = resolve_workdir(a.dir)
    except SystemExit:
        w = None  # list 不依赖工作目录
    if a.cmd == "list":
        cmd_list(team, a.args, w); return
    if not w:
        raise SystemExit("未设置工作目录：请先运行 00-init.py，或用 --dir 指定项目目录")
    if a.cmd == "step":
        cmd_step(team, int(a.args[0]), w, not a.no_embed, a.max_chars)
    elif a.cmd == "brief":
        if not a.args:
            raise SystemExit("用法: brief <专家id>")
        cmd_brief(team, a.args[0], w, not a.no_embed, a.max_chars)
    elif a.cmd == "prompt":
        cmd_prompt(team, a.args[0], w)
    elif a.cmd == "board":
        cmd_board(team, w)
    elif a.cmd == "verify":
        sys.exit(0 if cmd_verify(team, int(a.args[0]), w) else 1)
    elif a.cmd == "log":
        verdict = a.args[1].upper() if len(a.args) > 1 else "PASS"
        note = a.args[2] if len(a.args) > 2 else ""
        cmd_log(team, a.args[0], verdict, note, w)

if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        # 输出被 head/less 等截断时静默退出
        import signal
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
        sys.exit(0)
