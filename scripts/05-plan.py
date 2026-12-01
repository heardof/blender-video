# -*- coding: utf-8 -*-
"""第5步配套：ffprobe精确时间轴重建（音画主轴）
唯一真值 = 逐句配音 + 整轨的 ffprobe format.duration
画面时长 = 音轨真实时长，禁止魔法留白；相邻句首尾相接。
"""
import json, os, subprocess, glob
from common import cfg, step_banner, workdir

def find_ffprobe(work):
    return "ffprobe"  # Three.js 版：系统 ffprobe

def probe(path, ffprobe):
    out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(out.stdout.strip())

def main():
    work = workdir()
    step_banner(5, "精确时间轴",
        "用 ffprobe 重测每句真实时长，重建 plan.json（画面时长=音轨）",
        "看自检结果：相邻句无缝、场景边界=语音边界",
        "step7_画面.audioSync")
    ffprobe = find_ffprobe(work)

    vdir = os.path.join(work, "public", "voice")
    lines_file = os.path.join(work, "src", "voice-lines.json")
    if not os.path.exists(lines_file):
        print("需要 src/voice-lines.json")
        return
    src_lines = json.load(open(lines_file, encoding="utf-8"))

    durs = []
    for i in range(len(src_lines)):
        p = os.path.join(vdir, f"line_{i:02d}.mp3")
        durs.append(probe(p, ffprobe) if os.path.exists(p) else 2.0)
    audio = os.path.join(work, "public", "audio", "narration-full.mp3")
    audio_dur = probe(audio, ffprobe) if os.path.exists(audio) else sum(durs)

    cursor = 0.0
    lines = []
    for i, item in enumerate(src_lines):
        start, end = cursor, cursor + durs[i]
        lines.append({
            "index": i, "start": round(start, 4), "end": round(end, 4),
            "duration": round(durs[i], 4),
            "scene": item.get("scene", "main"),
            "display": item.get("display", item["narration"]),
            "voice": f"voice/line_{i:02d}.mp3",
        })
        cursor = end

    scenes = []
    order = []
    for l in lines:
        if l["scene"] not in order:
            order.append(l["scene"])
    for sid in order:
        hits = [l for l in lines if l["scene"] == sid]
        scenes.append({"id": sid, "start": hits[0]["start"], "end": hits[-1]["end"],
                       "duration": round(hits[-1]["end"] - hits[0]["start"], 4),
                       "lineIndices": [h["index"] for h in hits]})

    fps = cfg("step7_画面.audioSync.fps", 30)
    plan = {"fps": fps, "duration": round(audio_dur, 4),
            "width": cfg("step1_主题.width", 1920), "height": cfg("step1_主题.height", 1080),
            "audio": "audio/narration-full.mp3", "lines": lines, "scenes": scenes}
    out = os.path.join(work, "src", "plan.json")
    json.dump(plan, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # 自检
    gaps = sum(1 for i in range(len(lines)-1) if abs(lines[i]["end"] - lines[i+1]["start"]) > 0.001)
    print(f"音轨 {audio_dur:.3f}s / 逐句 {cursor:.3f}s / 差 {abs(audio_dur-cursor):.3f}s")
    print(f"自检：相邻句空档 {gaps}（应为0）")
    print(f"plan.json 已生成：{out}")
    print(">>> 详见 references/ANIMATION.md")

if __name__ == "__main__":
    main()
