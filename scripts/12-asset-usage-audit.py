# -*- coding: utf-8 -*-
"""G-ASSET-USE：素材引用率 100%。public/ 下的模型与贴图必须真的被场景用到。"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gates_common import work_of, need_graph, report, chk

EXT = (".glb", ".gltf", ".fbx", ".obj", ".usd", ".usdc", ".usda", ".stl",
       ".hdr", ".exr", ".png", ".jpg", ".jpeg", ".tif", ".tga")


def main():
    work = work_of(sys.argv)
    g = need_graph(work)
    pub = os.path.join(work, "public")
    files = []
    for root, _, fs in os.walk(pub):
        for f in fs:
            if f.lower().endswith(EXT):
                files.append(os.path.relpath(os.path.join(root, f), pub))
    checks = []
    if not files:
        report("G-ASSET-USE", "PASS", [chk("素材引用率", True, "public/ 无外部素材（全程序化）")], work, na=True)
        return

    used = set()
    for o in g["objects"]:
        for m in (o.get("materials") or []):
            if not m:
                continue
            for t in m.get("textures", []):
                used.add(os.path.basename(t.get("filepath") or t["name"]))
    w = g.get("world") or {}
    if w.get("env_texture"):
        used.add(os.path.basename(w["env_texture"].get("filepath") or w["env_texture"]["name"]))
    # 模型：导入后原名会保留在网格数据名里，用 element 的 asset 字段兜底
    from gates_common import spec
    for e in spec(work, "scene-manifest").get("elements", []):
        if e.get("asset"):
            used.add(os.path.basename(e["asset"]))

    unused = [f for f in files if os.path.basename(f) not in used]
    rate = (len(files) - len(unused)) / len(files)
    checks.append(chk("素材引用率 100%", rate >= 1.0, f"{rate:.0%}，未引用: " + ", ".join(unused[:6])))
    verdict = "PASS" if all(c["verdict"] != "FAIL" for c in checks) else "FAIL"
    report("G-ASSET-USE", verdict, checks, work)


if __name__ == "__main__":
    main()