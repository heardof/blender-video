# -*- coding: utf-8 -*-
"""P1修复：审核落盘 —— 初始化导演日志/用户决定/成片终检清单，供各专家和用户逐步填写。
用法：
  python scripts/09-review-log.py init    # 初始化三份记录
  python scripts/09-review-log.py check   # 检查终检是否全绿
"""
import json, os, sys
from common import workdir

def main():
    work = workdir()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "init"
    src = os.path.join(work, "src")
    os.makedirs(src, exist_ok=True)

    files = {
        "director-log.json": {
            "_说明": "总导演每一步审核记录（一票否决）",
            "reviews": [
                {"step": i, "verdict": "PENDING", "note": ""}
                for i in [1, 2, 3, 4, 5, 6, 7, 8]
            ]
        },
        "user-decisions.json": {
            "_说明": "用户5个拍板点的决定",
            "decisions": [
                {"point": "主题", "status": "PENDING", "decision": ""},
                {"point": "内容大纲", "status": "PENDING", "decision": ""},
                {"point": "画面关键帧", "status": "PENDING", "decision": ""},
                {"point": "画面文字与数据", "status": "PENDING", "decision": ""},
                {"point": "成片", "status": "PENDING", "decision": ""}
            ]
        },
        "final-checklist.json": {
            "_说明": "成片前终检清单 —— 全部PASS才可导出",
            "checks": {
                "数据都有官方原文出处": "PENDING",
                "审美专家团APPROVED": "PENDING",
                "5类画面专家团APPROVED": "PENDING",
                "总导演APPROVED": "PENDING",
                "字幕0倒挂0越界": "PENDING",
                "音画时长一致": "PENDING",
                "画面每场景≥3类元素": "PENDING"
            }
        }
    }

    if cmd == "init":
        for name, content in files.items():
            p = os.path.join(src, name)
            if not os.path.exists(p):
                json.dump(content, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                print(f"  初始化 {name}")
            else:
                print(f"  已存在 {name}，跳过")
    elif cmd == "check":
        p = os.path.join(src, "final-checklist.json")
        if not os.path.exists(p):
            print("终检清单不存在，先运行 init")
            return
        data = json.load(open(p, encoding="utf-8"))
        checks = data["checks"]
        pending = [k for k, v in checks.items() if v != "PASS"]
        for k, v in checks.items():
            print(f"  {v:8s} {k}")
        if pending:
            print(f"\n⚠ {len(pending)} 项未PASS，不可导出")
        else:
            print("\n✅ 终检全绿，可以导出")
    else:
        print("用法: 09-review-log.py [init|check]")

if __name__ == "__main__":
    main()
