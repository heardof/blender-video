# -*- coding: utf-8 -*-
"""总检验：每步机器闸门 + 专家到岗核对 + 签字链。

用法：
  python3 scripts/15-chief-inspector.py <项目目录> all
  python3 scripts/15-chief-inspector.py <项目目录> check <step>
  python3 scripts/15-chief-inspector.py <项目目录> sign <step> PASS "备注"
"""
import os
import sys
import json
import hashlib
import subprocess
import datetime

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from gates_common import load

STEP_GATES = {
    3: ["20-scene-audit", "22-lookdev-audit"],
    4: ["12-asset-usage-audit", "19-asset-realism"],
    5: ["11-landing-audit", "20-scene-audit", "22-lookdev-audit", "19-asset-realism",
        "14-clock-audit", "24-projection-audit", "13-audit-truth", "21-transition-audit"],
    7: ["21-transition-audit"],
    8: ["23-render-audit", "18-motion-audit"],
}


def team():
    return load(os.path.join(BASE, "config", "production-team.json"), {}) or {}


def active_of(step):
    return [e["id"] for e in team().get("experts", []) if e.get("active") and step in e.get("step", [])]


def reports_of(work):
    d = os.path.join(work, "src", "team-reports")
    if not os.path.isdir(d):
        return {}
    return {f[:-5]: load(os.path.join(d, f)) for f in os.listdir(d) if f.endswith(".json")}


def run_gate(name, work):
    p = os.path.join(HERE, name + ".py")
    if not os.path.exists(p):
        return {"gate": name, "verdict": "N/A", "checks": []}
    target = work
    if name == "18-motion-audit":
        mp4 = os.path.join(work, "out", "final.mp4")
        if not os.path.exists(mp4):
            return {"gate": "G-MOTION", "verdict": "N/A", "checks": []}
        target = mp4
    r = subprocess.run([sys.executable, p, target], capture_output=True, text=True)
    txt = r.stdout
    verdict = "FAIL"
    for v in ("PASS", "FAIL", "N/A"):
        if f": {v}" in txt:
            verdict = v
            break
    return {"gate": name, "verdict": verdict, "stdout": txt.strip()}


def check(work, step):
    step = int(step)
    ids = active_of(step)
    reps = reports_of(work)
    missing = [i for i in ids if i not in reps]
    gates = [run_gate(g, work) for g in STEP_GATES.get(step, [])]
    fails = [g["gate"] for g in gates if g["verdict"] == "FAIL"]
    ok = not missing and not fails
    print(f"=== 第 {step} 步总检验 ===")
    print(f"到岗专家 {len(ids)-len(missing)}/{len(ids)}" + (f"，缺: {', '.join(missing)}" if missing else "，无一空座"))
    for g in gates:
        print(f"  {g['gate']}: {g['verdict']}")
        if g["verdict"] == "FAIL":
            print("   " + (g.get("stdout", "").replace("\n", "\n   "))[:900])
    print("结论:", "可签字" if ok else "VETO —— 缺报告或闸门 FAIL 不得放行")
    return {"step": step, "experts_total": len(ids), "experts_missing": missing,
            "gates": {g["gate"]: g["verdict"] for g in gates}, "verdict": "PASS" if ok else "VETO"}


def sign(work, step, verdict, note):
    res = check(work, step)
    if verdict == "PASS" and res["verdict"] != "PASS":
        print("\n!! 机器判定 VETO，拒绝签 PASS")
        verdict = "VETO"
    log_path = os.path.join(work, "src", "inspection-log.json")
    log = load(log_path, {"chain": []}) or {"chain": []}
    prev = log["chain"][-1]["sha256"] if log["chain"] else "0" * 64
    rec = {"step": int(step), "verdict": verdict, "note": note,
           "at": datetime.datetime.now().isoformat(timespec="seconds"),
           "experts_missing": res["experts_missing"], "gates": res["gates"], "prev": prev}
    rec["sha256"] = hashlib.sha256((prev + json.dumps(rec, sort_keys=True, ensure_ascii=False))
                                   .encode("utf-8")).hexdigest()
    log["chain"].append(rec)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    json.dump(log, open(log_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n已签字: 第{step}步 {verdict}  sha256={rec['sha256'][:16]}…")
    return rec


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    work = os.path.abspath(a[0])
    cmd = a[1]
    if cmd == "all":
        for s in sorted(STEP_GATES):
            check(work, s)
            print()
    elif cmd == "check":
        check(work, a[2])
    elif cmd == "sign":
        sign(work, a[2], a[3] if len(a) > 3 else "PASS", a[4] if len(a) > 4 else "")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()