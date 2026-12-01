# -*- coding: utf-8 -*-
"""第5步：画面文字审核清单生成器
从画面源码（scenes.mjs / plan.json）提取所有会显示在画面上的文字，
生成 screen-text.json 给爸爸过目。此时不生成口播、不生成字幕。
"""
import json, os, re
from common import step_banner, workdir

def extract_scene_text(work):
    """从 scenes.mjs 提取代码里直接写的中文字符串（画面文字）"""
    texts = []
    scene_file = os.path.join(work, "src", "scenes.mjs")
    if not os.path.exists(scene_file):
        return texts
    s = open(scene_file, encoding="utf-8").read()
    # 提取字符串字面量中的中文
    for m in re.finditer(r'["\'`]([^"\'`\n]*[\u4e00-\u9fff][^"\'`\n]*)["\'`]', s):
        t = m.group(1).strip()
        if t and len(t) < 80 and t not in texts:
            texts.append(t)
    return texts

def extract_plan_text(work):
    """从 plan.json 提取 display（备用，画面可能显示的文字）"""
    p = os.path.join(work, "src", "plan.json")
    if not os.path.exists(p):
        return []
    plan = json.load(open(p, encoding="utf-8"))
    return [l["display"] for l in plan.get("lines", [])]

def is_data(text):
    """判断是否数据（含数字/百分号/机构名）"""
    return bool(re.search(r'\d|%|亿|万|千|点', text))

def main():
    work = workdir()
    step_banner(5, "画面文字审核 ★",
        "从画面源码提取所有文字，生成审核清单（此时不生成口播和字幕）",
        "看 screen-text.json：哪些数据要改？告诉 AI 你的修改意见",
        "画面上任何文字，尤其数据来源和数值")
    texts = extract_scene_text(work) + extract_plan_text(work)
    # 去重保序
    seen = set()
    texts = [t for t in texts if not (t in seen or seen.add(t))]

    scenes = [{"id": "all", "name": "全部画面文字", "texts": [
        {"text": t, "isData": is_data(t), "source": "", "verified": None,
         "note": "数据请填来源" if is_data(t) else "画面文字", "suggestion": ""}
        for t in texts
    ]}]
    out = {"scenes": scenes, "userReview": {"status": "pending", "changes": []}}
    path = os.path.join(work, "src", "screen-text.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"提取到 {len(texts)} 处画面文字 → {path}\n")
    print("| 场景 | 画面文字 | 是数据？ | 来源 |")
    print("|---|---|---|---|")
    for t in texts[:40]:
        flag = "✅" if is_data(t) else "—"
        print(f"| 全部 | {t[:30]} | {flag} | 待填 |")
    print("\n>>> 爸爸请过目：告诉 AI 哪些数据要改、来源是什么。")
    print(">>> 确认后 AI 才会生成口播和字幕。详见 references/SCREEN-TEXT.md")

if __name__ == "__main__":
    main()
