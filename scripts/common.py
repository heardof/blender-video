# -*- coding: utf-8 -*-
"""通用工具：读配置、路径、LLM 调用桩、打印引导"""
import json, os, sys

BASE = os.path.join(os.path.dirname(__file__), "..")
CONFIG = os.path.join(BASE, "config", "theme.json")

def load_config():
    return json.load(open(CONFIG, encoding="utf-8"))

def cfg(path, default=None):
    """点路径取值：cfg('step1_主题.topic')"""
    c = load_config()
    for part in path.split("."):
        c = c.get(part, {}) if isinstance(c, dict) else {}
    return c if c != {} else default

def save_config(c):
    json.dump(c, open(CONFIG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def workdir():
    d = cfg("_runtime.workdir")
    if not d:
        raise SystemExit("请先运行 00-init.py 设置工作目录")
    return d

def step_banner(n, title, you_do, you_check, you_can_change):
    print("=" * 60)
    print(f"第 {n} 步：{title}")
    print("=" * 60)
    print(f"【AI 会做】{you_do}")
    print(f"【你验收】{you_check}")
    print(f"【你能改】{you_can_change}")
    print("-" * 60)

def ask_continue(step):
    print(f"\n>>> 验收完这一步，输入 '继续' 进入第 {step+1} 步；")
    print(">>> 或直接告诉我修改意见（我会写回 config/theme.json 并重跑本步）。")

if __name__ == "__main__":
    c = load_config()
    print("主题:", cfg("step1_主题.topic"))
    print("片名:", cfg("step1_主题.videoTitle"))
    print("目标时长:", cfg("step1_主题.totalDurationTarget"), "秒")
