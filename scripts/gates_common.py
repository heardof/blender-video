# -*- coding: utf-8 -*-
"""闸门公用：读真实场景图与规格，统一判定输出。

所有闸门的事实源是 src/scene-graph.json（由 blender -P inspect_scene.py 从真实 .blend 导出），
不是源码字符串。这是与 Three.js 版最大的区别：写了 ≠ 实现了 的问题在这里被物理消除。
"""
import json
import os
import sys


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def work_of(argv):
    args = [a for a in argv[1:] if not a.startswith("-")]
    if not args:
        print("用法: python3 <gate>.py <项目目录>")
        sys.exit(2)
    return os.path.abspath(args[0])


def graph(work):
    return load(os.path.join(work, "src", "scene-graph.json"))


def spec(work, name):
    return load(os.path.join(work, "src", "spec", name + ".json"), {}) or {}


def report(gate, verdict, checks, work=None, na=False):
    out = {"gate": gate, "verdict": "N/A" if na else verdict, "checks": checks}
    if work:
        p = os.path.join(work, "src", "gates")
        os.makedirs(p, exist_ok=True)
        with open(os.path.join(p, gate + ".json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"{gate}: {out['verdict']}")
    for c in checks:
        mark = {"PASS": "ok", "FAIL": "XX", "WARN": "!!", "N/A": "--"}.get(c["verdict"], "?")
        print(f"  [{mark}] {c['item']}: {c.get('detail','')}")
    return out


def chk(item, ok, detail="", warn_only=False):
    return {"item": item, "verdict": ("PASS" if ok else ("WARN" if warn_only else "FAIL")),
            "detail": detail}


def need_graph(work):
    g = graph(work)
    if g is None:
        report("G-GRAPH", "FAIL",
               [chk("scene-graph.json 存在", False,
                    "先跑 blender -b out/scene.blend -P scripts/bpy/inspect_scene.py -- <work>/src/scene-graph.json")],
               work)
        sys.exit(1)
    return g


PLACEHOLDERS = ["等", "其他", "若干", "一些", "若干种", "etc", "TODO", "TBD", "xxx", "待定"]