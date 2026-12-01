# my-blender-video

**Blender 4.5 LTS + Cycles 真实路径追踪**的视觉动画生成器。
把任意主题变成一支真实渲染 + 专业声音 + 音画严格同步的动画。

- 版本：1.0.0
- 团队：34 位 Blender 原生专家 / 12 部门
- 许可：MIT

## 它和 Three.js 版的区别

不是换皮，是换掉四个结构性缺陷：

| 老问题 | Blender 侧的根本解法 |
|---|---|
| 建筑像没完工、人物看不见 | Cycles 真实 GI + World 环境 + Principled BSDF；幕墙按真实层高与开间生成 |
| 倒影画不出、水面只剩一条带 | 反射是物理真实的，水面给 IOR 1.333 + 低粗糙度即可，不需要镜像几何 hack |
| 闸门只能正则解析源码，「写了 ≠ 实现了」 | 从真实 `.blend` 导出场景图，**闸门问引擎本人** |
| 渲完几小时才发现构图废了 | 渲染前针孔投影预检，算出人物/水面/主体的像素高度 |

## 管线

```
专家写 src/spec/*.json（七份数值规格）
        ↓
scripts/bpy/build_scene.py  →  out/scene.blend（确定性生成）
        ↓
scripts/bpy/inspect_scene.py →  src/scene-graph.json（闸门唯一事实源）
scripts/bpy/projection_check.py → 渲染前构图预检
        ↓
scripts/bpy/render_frames.py →  分块渲染 + 断点续渲
        ↓
ffmpeg h264 + aac  →  out/final.mp4
```

**要改画面就改规格数值再重跑构建器。禁止字符串替换改场景。**

## 安装

克隆到技能目录即可被识别，不需要构建步骤：

```bash
git clone https://github.com/heardof/blender-video.git \
  ~/.doubao/agent_mode/workspace/.user_skills/my-blender-video
```

只有两个前置条件：

1. **Python 3.10+**（脚本全用标准库，无第三方依赖）
2. **Blender 4.5 LTS**（无头 Cycles 即可，不需要显卡）。没装的话跑 `scripts/blender_env.py`，
   它会按可用镜像源下载并解压到项目内 `tools/blender`，不污染系统路径。

Blender 体积 378 MB，不进仓库；`assets/` 也不放模型与贴图，素材按
`references/ASSET-SOURCES.md` 现场下载。

## 快速上手

```bash
python3 scripts/blender_env.py                      # 检查/安装 Blender
python3 scripts/00-init.py 主题 --duration 10 --profile preview
python3 scripts/16-team-dispatch.py step 3 --dir <项目>
python3 scripts/05-build.py <项目> --frame 45 --gates   # 构建+预检+单帧+闸门
python3 scripts/07-export.py <项目> --resume            # 全片渲染+编码
python3 scripts/15-chief-inspector.py <项目> sign 8 PASS "实测达标"
python3 scripts/10-package.py <项目>                    # 打包
```

一键入口：`python3 scripts/run.py {init|build|gates|export|team|inspect|package} ...`

## 渲染预算（本机实测，2 核 / 3GB / 纯 CPU）

| 档位 | 分辨率 | 采样 | 单帧 | 300 帧 |
|---|---|---|---|---|
| draft | 640×360 | 16–20 | 6–9 s | 30–45 min |
| preview | 960×540 | 24 | 20–43 s | 1.7–3.6 h |
| final | 1280×720 | 48 | 67 s | 5.6 h |

运动模糊约翻倍。**超 2 小时必须先确认档位。**

## 机器闸门（11 道）

G-ELEM-LAND 落地率 / G-ASSET-USE 引用率 / G-HANDOFF 差异台账 / G-CLOCK 时钟确定性 /
G-REAL 资产真实度 / G-SCENE 置景八层 / G-TRANSITION 转场 / G-LOOKDEV 灯光材质 /
G-RENDER 帧完整性 / **G-FRAME 渲染前构图预检** / G-MOTION 冻结与闪烁。

事实源全部是真实场景图与真实渲染产物，不是源码字符串。

## 目录

```
SKILL.md                 技能主文档
config/                  专家团登记表（由 make_team.py 生成）
scripts/                 编排脚本 + 闸门 + bpy/ 构建器
references/              20 份施工规范
templates/               规格模板
```

## 依赖

Blender 4.5 LTS（便携版即可，纯 CPU 可跑）/ Python 3.9+ / ffmpeg /
edge-tts、imageio-ffmpeg、pillow（口播与字幕用）。无需 API key。

## 相关文档

- `references/GUIDE.md` — 完整引导
- `references/MIGRATION-FROM-THREE.md` — 迁移对照与已踩过的 7 类真实 bug
- `references/TEAM-ROSTER.md` — 34 人完整提示词
- `references/CYCLES-RENDER.md` — 实测帧耗时与提速优先级