# -*- coding: utf-8 -*-
"""F1修复：生成 voice-lines.json（04配音/05时间轴/06字幕的唯一输入源）

输入：src/outline.json（内容专家团大纲+编剧口播）或 src/research-data.ts
输出：src/voice-lines.json = [{narration, scene, display}, ...]
"""
import json, os, re
from common import workdir, cfg, step_banner

def clean_display(s):
    """字幕显示文本：去标点（规范见 SUBTITLE.md），但口播保留"""
    t = re.sub(r'[「」""（）()《》；;…—\-]', '', s)
    t = re.sub(r'\s+', '', t)
    return t

def main():
    work = workdir()
    step_banner(2, "口播行生成（F1修复）",
        "从内容大纲生成 voice-lines.json，供配音/时间轴/字幕使用",
        "看行数与总字数是否符合时长",
        "口播文本、scene 分类")
    out = os.path.join(work, "src", "voice-lines.json")
    if os.path.exists(out):
        print(f"已存在 {out}（{len(json.load(open(out,encoding='utf-8')))} 行），跳过。")
        print("要重建请先删除该文件。")
        return

    src = os.path.join(work, "src", "outline.json")
    if not os.path.exists(src):
        # 尝试从 config 的 expert-prompts 或用户手工口播文件
        alt = os.path.join(work, "src", "narration.txt")
        if os.path.exists(alt):
            lines = [x.strip() for x in open(alt, encoding="utf-8") if x.strip()]
            result = [{"narration": l, "scene": "main", "display": clean_display(l)} for l in lines]
        else:
            print(f"需要口播源文件：{src}（或 src/narration.txt，每行一句）")
            print("outline.json 格式：[{scene:'场景id', narration:'口播句'}, ...]")
            return
    else:
        data = json.load(open(src, encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("lines", data.get("scenes", []))
        result = []
        for item in data:
            if isinstance(item, str):
                result.append({"narration": item, "scene": "main", "display": clean_display(item)})
            elif isinstance(item, dict) and "narration" in item:
                result.append({"narration": item["narration"],
                               "scene": item.get("scene", "main"),
                               "display": clean_display(item["narration"])})

    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(result, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    total = sum(len(x["narration"]) for x in result)
    target = cfg("step1_主题.totalDurationTarget", 120)
    print(f"生成 {len(result)} 行 → {out}")
    print(f"总字数 {total}，按4字/秒约 {total/4:.0f} 秒（目标 {target} 秒）")
    print(">>> 04-voice.py / 05-plan.py / 06-subtitles.py 现在可以跑了")

if __name__ == "__main__":
    main()
