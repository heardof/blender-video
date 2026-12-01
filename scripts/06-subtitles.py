# -*- coding: utf-8 -*-
"""第6步：字幕生成（按字幕专家规范）—— 标点/断行/切条/时间分配/倒挂自检"""
import json, os, re
from common import cfg, step_banner, workdir

def main():
    work = workdir()
    step_banner(6, "字幕",
        "按字幕专家规范生成逐句字幕时间轴（保留标点/断行/0倒挂）",
        "看5条字幕样例，确认断句自然",
        "step6_字幕 全部字段")
    plan = json.load(open(os.path.join(work, "src", "plan.json"), encoding="utf-8"))
    lines_file = os.path.join(work, "src", "voice-lines.json")
    narrs = json.load(open(lines_file, encoding="utf-8"))

    keep = cfg("step6_字幕.punctuation", ["，", "。", "？", "！", "：", "、"])
    remove = cfg("step6_字幕.removePunctuation", ["「", "」", "《", "》", "；", "…", "—"])
    max_line = cfg("step6_字幕.maxCharsPerLine", 22)
    max_seg = cfg("step6_字幕.segmentMaxChars", 16)
    min_seg = cfg("step6_字幕.segmentMinChars", 7)

    def normalize(s):
        for ch in remove:
            s = s.replace(ch, "")
        s = re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[a-zA-Z0-9@])', '', s)
        s = re.sub(r'(?<=[a-zA-Z0-9@])\s+(?=[\u4e00-\u9fff])', '', s)
        s = re.sub(r'\s+', '', s)
        return s

    def split_pause(t):
        parts = re.split(r'([，。？！：、])', t)
        out, cur = [], ""
        for x in parts:
            if x in keep:
                cur += x; out.append(cur); cur = ""
            else:
                cur += x
        if cur:
            out.append(cur)
        return [s for s in out if s]

    def merge(segs):
        out = []
        for s in segs:
            core = re.sub(r'[，。？！：、]', '', s)
            if out and (len(core) < min_seg or len(re.sub(r'[，。？！：、]', '', out[-1])) + len(core) <= max_seg):
                out[-1] += s
            else:
                out.append(s)
        final = []
        for s in out:
            while len(re.sub(r'[，。？！：、]', '', s)) > max_seg:
                core = re.sub(r'[，。？！：、]', '', s)
                final.append(core[:max_seg]); s = core[max_seg:]
            if s:
                final.append(s)
        return final

    def wrap(t):
        core = re.sub(r'[，。？！：、]$', '', t)
        if len(core) <= max_line:
            return [t]
        for m in [i+1 for i, c in enumerate(core) if c in keep]:
            if 6 <= m <= max_line and len(core)-m <= max_line:
                return [core[:m], core[m:]]
        cut = min(max_line, len(core)//2)
        return [core[:cut], core[cut:]]

    out = []
    for line in plan["lines"]:
        i = line["index"]
        raw = narrs[i].get("narration", line["display"])
        segs = merge(split_pause(normalize(raw)))
        weights = [max(1, len(re.sub(r'[，。？！：、]', '', s))) for s in segs]
        tw = sum(weights)
        cursor = line["start"]
        for s, w in zip(segs, weights):
            dur = line["duration"] * w / tw
            out.append({"start": round(cursor, 3), "end": round(cursor + dur, 3),
                        "text": s, "lines": wrap(s), "scene": line["scene"], "lineIndex": i})
            cursor += dur

    # 夹紧：用 lineIndex 精确匹配所属语音句，保证 end>start 且落在区间内
    for seg in out:
        owner = plan["lines"][seg["lineIndex"]]
        seg["start"] = round(max(seg["start"], owner["start"]), 3)
        seg["end"] = round(min(seg["end"], owner["end"]), 3)
        if seg["end"] <= seg["start"]:
            seg["end"] = round(min(seg["start"] + 0.3, owner["end"]), 3)
            if seg["end"] <= seg["start"]:
                seg["start"] = round(max(owner["start"], owner["end"] - 0.3), 3)
                seg["end"] = owner["end"]
        seg.pop("lineIndex", None)

    json.dump(out, open(os.path.join(work, "src", "subtitles.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    bad = sum(1 for s in out if s["end"] <= s["start"])
    print(f"生成 {len(out)} 条字幕，倒挂 {bad}（应为0）")
    for s in out[:5]:
        print(f"  {s['start']:6.2f}-{s['end']:6.2f} | " + " / ".join(s["lines"]))
    print(">>> 详见 references/SUBTITLE.md")

if __name__ == "__main__":
    main()
