# -*- coding: utf-8 -*-
"""一键编排：init / build / gates / export / team / inspect。

  python3 scripts/run.py init <主题> [--duration 10] [--profile preview]
  python3 scripts/run.py build <项目目录> [--frame 45] [--gates]
  python3 scripts/run.py gates <项目目录>
  python3 scripts/run.py export <项目目录> [--resume]
  python3 scripts/run.py team <项目目录> step 3
  python3 scripts/run.py inspect <项目目录> all
"""
import os
import sys
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))

MAP = {
    "init": "00-init.py",
    "build": "05-build.py",
    "export": "07-export.py",
    "team": "16-team-dispatch.py",
    "inspect": "15-chief-inspector.py",
    "package": "10-package.py",
}
GATES = ["11-landing-audit", "20-scene-audit", "22-lookdev-audit", "19-asset-realism",
         "14-clock-audit", "12-asset-usage-audit", "24-projection-audit",
         "21-transition-audit", "13-audit-truth", "23-render-audit"]


def run(script, args):
    return subprocess.call([sys.executable, os.path.join(HERE, script)] + args)


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    cmd, rest = a[0], a[1:]
    if cmd == "gates":
        fails = []
        for g in GATES:
            p = os.path.join(HERE, g + ".py")
            if not os.path.exists(p):
                continue
            r = subprocess.run([sys.executable, p] + rest, capture_output=True, text=True)
            print(r.stdout.strip())
            if ": FAIL" in r.stdout:
                fails.append(g)
        print("\n汇总:", "全部通过" if not fails else "FAIL → " + ", ".join(fails))
        return 1 if fails else 0
    if cmd in MAP:
        return run(MAP[cmd], rest)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())