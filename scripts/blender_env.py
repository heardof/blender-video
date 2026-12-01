# -*- coding: utf-8 -*-
"""Blender 可执行定位与安装（宿主机侧运行，不在 Blender 内）。

查找顺序：
  1) 环境变量 BLENDER_BIN
  2) 项目内 tools/blender/blender
  3) 技能目录 assets/blender/blender
  4) PATH 里的 blender
  5) 常见安装路径

找不到时给出可直接执行的安装命令（清华镜像，实测 5.7 MB/s）。
"""
import os
import glob
import shutil
import subprocess
import sys

VERSION = "4.5.17"
MIRROR = "https://mirrors.tuna.tsinghua.edu.cn/blender/release/Blender4.5/blender-{v}-linux-x64.tar.xz"


def find_blender(extra_roots=None):
    cands = []
    if os.environ.get("BLENDER_BIN"):
        cands.append(os.environ["BLENDER_BIN"])
    for root in (extra_roots or []):
        cands.append(os.path.join(root, "tools", "blender", "blender"))
        cands.append(os.path.join(root, "blender", "blender"))
    here = os.path.dirname(os.path.abspath(__file__))
    skill = os.path.normpath(os.path.join(here, ".."))
    cands.append(os.path.join(skill, "assets", "blender", "blender"))
    w = shutil.which("blender")
    if w:
        cands.append(w)
    cands += ["/usr/local/blender/blender", "/opt/blender/blender",
              os.path.expanduser("~/opt/blender/blender")]
    # 同一台机器上别的项目已经装过 Blender（最常见的情况：main 项目 tools/blender）
    for pat in ("~/Doubao/chats/*/tools/blender/blender",
                "~/*/tools/blender/blender",
                "~/videos/*/tools/blender/blender",
                "/tmp/*/tools/blender/blender"):
        cands += sorted(glob.glob(os.path.expanduser(pat)))[:6]
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def install_hint(target_dir):
    url = MIRROR.format(v=VERSION)
    return (
        f"mkdir -p '{target_dir}' && cd '{target_dir}' && \\\n"
        f"curl -sL -o blender.tar.xz '{url}' && \\\n"
        f"tar xf blender.tar.xz && mv blender-{VERSION}-linux-x64 blender && rm blender.tar.xz && \\\n"
        f"./blender/blender --version"
    )


def run_blender(exe, script, args=None, blend=None, cwd=None, timeout=None, capture=True):
    """blender -b [file.blend] -noaudio --factory-startup -P script -- args"""
    cmd = [exe, "-b"]
    if blend:
        cmd.append(blend)
    cmd += ["-noaudio", "--factory-startup", "-P", script]
    if args:
        cmd += ["--"] + [str(a) for a in args]
    r = subprocess.run(cmd, cwd=cwd, timeout=timeout,
                       capture_output=capture, text=True)
    return r


def pick_line(stdout, prefix):
    for line in (stdout or "").splitlines():
        if line.startswith(prefix):
            return line[len(prefix):]
    return None


if __name__ == "__main__":
    exe = find_blender([os.getcwd()])
    if exe:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True)
        print("BLENDER_BIN=" + exe)
        print(r.stdout.splitlines()[0] if r.stdout else "")
    else:
        print("BLENDER_NOT_FOUND")
        print("安装命令：\n" + install_hint(os.path.join(os.getcwd(), "tools")))
        sys.exit(1)