# -*- coding: utf-8 -*-
"""第5步：配音生成器 —— edge-tts逐句配音+拼接单一音轨（通用版）
读取工作目录的 src/data.ts（口播稿），生成 public/voice/ + narration-full.mp3
"""
import asyncio, json, os, re, subprocess, tempfile, sys
from common import cfg, step_banner, workdir

VOICE_DIR_SUFFIX = "voice"
FFMPEG_NAME = "ffmpeg.exe"

def find_ffmpeg(work):
    # 从工作目录 node_modules 找 Remotion 自带 ffmpeg
    import glob
    hits = []  # Three.js 版：直接用系统 ffmpeg（或 imageio-ffmpeg 兜底）
    if hits:
        return hits[0]
    from imageio_ffmpeg import get_ffmpeg_exe
    return get_ffmpeg_exe()

def clean_for_tts(s):
    reps = {
        "@": "艾特", "exe": "E X E", "js": "J S", "api": "A P I",
        "URL": "U R L", "HTTP": "H T T P", "AI": "A I",
    }
    for k, v in reps.items():
        s = s.replace(k, v)
    return s

async def main_async():
    import edge_tts
    work = workdir()
    voice = cfg("step5_配音.voice", "zh-CN-YunxiNeural")
    rate = cfg("step5_配音.rate", "+8%")
    step_banner(5, "配音",
        f"用 {voice} 生成逐句配音并拼成单一音轨",
        "打开 narration-full.mp3 试听，确认音色和语速",
        "step5_配音.voice / rate")

    lines_file = os.path.join(work, "src", "voice-lines.json")
    if not os.path.exists(lines_file):
        print(f"需要口播稿：{lines_file}")
        print('格式：[{"narration":"第一句",...}, ...]')
        return
    lines = json.load(open(lines_file, encoding="utf-8"))
    vdir = os.path.join(work, "public", VOICE_DIR_SUFFIX)
    os.makedirs(vdir, exist_ok=True)

    for i, item in enumerate(lines):
        text = clean_for_tts(item["narration"])
        path = os.path.join(vdir, f"line_{i:02d}.mp3")
        for attempt in range(4):
            try:
                c = edge_tts.Communicate(text, voice, rate=rate)
                await c.save(path)
                if os.path.getsize(path) > 1000:
                    break
            except Exception:
                await asyncio.sleep(1 + attempt)
        if (i+1) % 5 == 0:
            print(f"  已生成 {i+1}/{len(lines)}")

    # 拼接单音轨
    ffmpeg = find_ffmpeg(work)
    lst = os.path.join(tempfile.gettempdir(), "general_video_concat.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for i in range(len(lines)):
            f.write(f"file '{os.path.join(vdir, f'line_{i:02d}.mp3').replace(chr(92), '/')}'\n")
    out = os.path.join(work, "public", "audio", "narration-full.mp3")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-acodec", "copy", out], check=True, capture_output=True)
    print(f"\n单一音轨：{out}")
    print(">>> 试听后输入 '继续' 进入字幕步骤")

if __name__ == "__main__":
    asyncio.run(main_async())
