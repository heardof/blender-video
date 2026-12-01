---
name: my-blender-video
description: 通用「视觉动画」生成器（Blender 4.5 LTS + Cycles 真实路径追踪）。覆盖科普/教学动画、数据可视化动画、品牌 MG 动效宣传片、仿真/流程演示、城市与建筑推镜；支持口播、无口播（音乐节拍驱动）、无缝循环三种模式。渲染管线：专家写数值规格 JSON → bpy 确定性构建器生成真实 .blend → Blender 无头 Cycles 分块渲染（断点续渲）→ ffmpeg h264+aac。内置 12 部门 34 位 Blender 原生专家（制片人/总导演/视效项目经理/故事总监/领域专家/编剧/艺术总监/角色场景设计/分镜/素材总监/3D资产搜寻/贴图HDRI搜寻/Blender建模总专家/资产管线/置景总监/灯光指导/材质着色/特效仿真/动画总监/信息设计/摄影指导/转场设计/绑定动画/Blender技术动画TD/Blender管线专家/几何节点专家/模拟缓存专家/渲染预算专家/渲染交付工程师/合成调色/音频总监/剪辑/字幕/总检验）。与 Three.js 版的根本区别：闸门读真实场景图而非源码字符串，反射/景深/运动模糊/GI 由 Cycles 物理产生，构图在渲染前用针孔投影预检。触发：喊「my-blender-video」或说「用 Blender 做个视觉动画/3D动画/科普动画/建筑推镜/产品动画」。
version: 1.0.0
license: MIT
---

# my-blender-video · Blender 视觉动画制作团队

把任意主题变成一支**真实路径追踪 + 专业声音 + 音画严格同步**的视觉动画。

**渲染管线：专家写数值规格 → `bpy` 确定性构建器生成 `.blend` → Blender 无头 Cycles 分块渲染 → ffmpeg。**

**34 人专业团队 / 12 部门**，全部是 Blender 原生岗位。

## 〇、为什么换掉 Three.js（根本解法，不是换皮）

上一代 WebGL 管线有四个结构性缺陷，换 Blender 是为了从物理上消除它们：

| 老问题 | 根因 | Blender 侧的根本解法 |
|---|---|---|
| 建筑「像没完工」、人物「看不见」 | 没有环境反射、立面没有结构、光比失控 | Cycles 真实 GI + World HDRI/程序天空 + Principled BSDF；幕墙按真实层高与开间生成 |
| 倒影画不出、水面只剩一条带 | 几何镜像 hack 要翻转绕序、被地面挡住 | **Cycles 的反射是物理真实的**，水面给 IOR 1.333 + 低粗糙度即可，不需要任何镜像几何 |
| 闸门只能正则解析源码，「写了 ≠ 实现了」 | 引擎状态拿不到 | `inspect_scene.py` 从真实 `.blend` 导出 `scene-graph.json`，**闸门问引擎本人** |
| 渲完几小时才发现构图废了 | 没有渲染前预检 | `projection_check.py` 针孔投影，**渲染前**算出人物/水面/主体的像素高度与前景遮挡 |

另外两条工程纪律写进了代码，不靠人自觉：

- **禁止字符串替换改场景**。要改画面就改 `src/spec/*.json` 的数值，重跑构建器。
- **一轮只改一类参数**，改完先渲一帧对比，禁止一次改十个变量再猜哪个起作用。

## 一、三种工作模式

| 模式 | 时间轴驱动 | 适用 |
|---|---|---|
| **口播模式**（默认） | edge-tts 逐句配音 → ffprobe 实测 → plan.json | 科普/教学/讲解片 |
| **无口播模式** | 音频总监出 beat-map.json → plan.json（lines 为节拍行） | MG 动效/品牌片/数据动画/建筑推镜 |
| **循环模式** | 首尾帧状态一致 + 周期运动整数圈 | 生成艺术/无缝循环背景 |

## 二、团队（单一事实源 `config/production-team.json`，34 人 / 12 部门）

由 `scripts/make_team.py` 生成，改内容改生成器再重跑，不要手改 JSON。

| 部门 | 专家（id） | 核心职责 |
|---|---|---|
| **制片部** | `producer` 制片人 | 需求单 + 统筹；**第0步就要确认渲染档位**，不许开工后发现渲不完 |
| | `director` 总导演 | 创意一票否决；否决必须指名责任专家与可执行方向 |
| | `visual-pm` 视效项目经理 | 设计↔工程唯一翻译通道：交接单 / 差异台账 / 仲裁 |
| **创意部** | `story-supervisor` 故事总监 | 三幕骨架、情感曲线、受众与学习设计 |
| | `domain-expert` 领域专家 | 事实与数字有出处；**场景 1 unit = 1 米，数字要能对上** |
| | `screenwriter` 编剧 | 画面定稿后写口播，逐句对齐焦点 |
| **美术部** | `art-director` 艺术总监 | 风格圣经；把「高级」量化成 AgX/色温/光比/暗部下限 |
| | `character-designer` 角色场景设计 | 角色规格与每场四层元素 |
| | `storyboard-artist` 分镜师 | 逐格镜头，禁止「城市夜景」四个字 |
| | `asset-supervisor` 素材总监 | 来源与版权，引用率 100% |
| **资产部** | `asset-scout` 3D资产搜寻 | .blend/.glb/.fbx/.obj/.usd 实测下载；**标注 GLB 自带的辅助网格** |
| | `texture-hdri-scout` 贴图HDRI搜寻 | PBR 三件套 + HDRI，逐张标色彩空间 |
| | `modeler` Blender建模总专家 | C1–C8 全类目；先找现成再自建，自建按真实结构 |
| | `asset-pipeline` 资产管线 | 单位朝向归一、剔除辅助网格、**散布原型烘姿态** |
| **场景部** | `set-dresser` 置景总监 | 八层 L0–L7、每元素 12 字段、**镜头走廊禁放区** |
| | `lighting-artist` 灯光指导 | World 环境 + 三点光 + 色温 K + 光比 + 实用光源 |
| | `shader-artist` 材质着色 | Principled 节点、色彩空间、**幕墙 UV 逐面归一** |
| | `sim-artist` 特效仿真 | 体积/流体/布料，**先烘缓存再渲染** |
| **动画部** | `animation-director` 动画总监 | 步骤表、缓动函数名、焦点映射 |
| | `info-designer` 信息设计 | 图表类型匹配数据关系，数值有出处 |
| | `cinematographer` 摄影指导 | mm 焦距 + 关键帧表 + DOF + **针孔投影预检** |
| | `transition-designer` 转场设计 | 类型/动机/时长/handles，闪白 ≤1.6× |
| | `rig-animator` 绑定动画 | Action 实测选段、接地、**群像不能用共用骨架的副本** |
| **工程部** | `blender-td` 技术动画TD | **只用构建器生成场景**，落地率 ≥90% 才准渲染 |
| | `pipeline-engineer` Blender管线专家 | 引擎选型、确定性策略、评审真实场景图 |
| | `gn-artist` 几何节点专家 🆕 | 程序化建模与散布，参数暴露 + 固定种子 |
| | `sim-cache` 模拟缓存专家 🆕 | 缓存帧范围含 handles，随项目交付 |
| **渲染部** | `render-budget` 渲染预算专家 | 采样/弹射/降噪/分辨率预算，**实测回填不许估算冒充** |
| | `render-engineer` 渲染交付工程师 | 分块渲染 + 断点续渲 + 帧完整性校验 |
| **合成部** | `compositor` 合成调色 | Compositor 栈顺序、辉光阈值、AgX、确定性颗粒 |
| **音频部** | `voice-director` 音频总监 | 配音/节拍表、Cue 表、-14 LUFS |
| **后期部** | `editor` 剪辑师 | 实测时间轴、审片与责任归属 |
| | `subtitle-specialist` 字幕师 | ≤22 字/行、0 倒挂、字幕带清洁 |
| **质检部** | `chief-inspector` 总检验 | 机器闸门 + 语义抽查，签字链 SHA256，一票否决 |

完整提示词见 `references/TEAM-ROSTER.md`。

**施工规范索引**：

| 文档 | 归属 | 内容 |
|---|---|---|
| `references/BLENDER-PIPELINE.md` | pipeline-engineer / blender-td | bpy 管线总纲、规格契约、确定性 |
| `references/MIGRATION-FROM-THREE.md` | 全员 | Three.js → Blender 逐条对照与已踩过的坑 |
| `references/MODELING.md` | modeler | C1–C8 建模矩阵、构件库 kind/params |
| `references/SHADING-MATERIALS.md` | shader-artist | Principled 通道、色彩空间、幕墙 UV |
| `references/LIGHTING-WORLD.md` | lighting-artist | World/HDRI/三点光/色温/光比 |
| `references/CYCLES-RENDER.md` | render-budget | **实测帧耗时表**、提速优先级、档位 |
| `references/CAMERA-MOTION.md` | cinematographer | 关键帧表、缓动库、DOF、投影预检 |
| `references/SCENE-CONSTRUCTION.md` | set-dresser | 八层置景、12 字段、镜头走廊 |
| `references/COMPOSITING.md` | compositor | 节点栈顺序、4.5 接口坑、色彩管理 |
| `references/GEOMETRY-NODES.md` | gn-artist | 节点组契约、实例化、固定种子 |
| `references/SIMULATION-FX.md` | sim-artist / sim-cache | Mantaflow/布料/缓存确定性 |
| `references/ASSET-SOURCES.md` | asset-scout | 已实测资产源与直链模式、GLB 陷阱 |
| `references/ANIMATION.md` | animation-director / rig-animator | 步骤表、缓动、选段、群像姿态坑 |
| `references/GUIDE.md` | 全员 | 从装 Blender 到成片的完整引导 |

## 三、★ 规格驱动协议（本技能的核心）

**专家只写数值，构建器负责实现。** 六份规格是专家与引擎之间的唯一契约：

```
src/spec/scene-manifest.json   置景清单（elements + scatters + camera_corridor）
src/spec/material-spec.json   材质（materials + facades）
src/spec/light-plan.json      灯光与世界（world + lights + view_transform）
src/spec/camera-plan.json     摄影（camera.keys + dof）
src/spec/render-budget.json   渲染预算（res/samples/bounces/motion_blur）
src/spec/post-stack.json      合成栈（nodes）
src/spec/fx-spec.json         大气与仿真
```

构建器 `scripts/bpy/build_scene.py` 读这七份文件，生成 `out/scene.blend`，
并写 `src/build-report.json`（逐元素 OK/BLOCKED + 真实 bbox + 面数）。

**要改画面，改规格数值再重跑构建器。禁止直接改场景代码，禁止字符串替换。**

## 四、机器闸门（事实源是真实场景图，不是源码）

先导出场景图，再跑闸门：

```bash
blender -b out/scene.blend -P scripts/bpy/inspect_scene.py -- <项目>/src/scene-graph.json
blender -b out/scene.blend -P scripts/bpy/projection_check.py -- <项目>
```

| 闸门 | 脚本 | 卡什么 |
|---|---|---|
| **G-ELEM-LAND** | `11-landing-audit.py` | 落地率 ≥90%、无 BLOCKED、元素在真实场景中存在 |
| **G-ASSET-USE** | `12-asset-usage-audit.py` | public/ 素材引用率 100% |
| **G-HANDOFF** | `13-audit-truth.py` | 差异台账无未仲裁偏差 |
| **G-CLOCK** | `14-clock-audit.py` | 相机有关键帧、动画种子固定、源码无实时时钟 |
| **G-REAL** | `19-asset-realism.py` | 真实面数/贴图分辨率/PBR，英雄主体不得低模冒充；**总面数 ≤120 万**（群像按入画像素高决定减面比例，别让 38 个高模人吃掉全部预算） |
| **G-SCENE** | `20-scene-audit.py` | 八层齐全、12 字段、零占位词、镜头走廊、**真实接地** |
| **G-TRANSITION** | `21-transition-audit.py` | 边界覆盖、动机、类型 ≥3、闪白 ≤1.6（单镜头 N/A） |
| **G-LOOKDEV** | `22-lookdev-audit.py` | World 环境、三点光、AgX、降噪、幕墙结构、贴图色彩空间、栈顺序 |
| **G-RENDER** | `23-render-audit.py` | 帧数完整、无缺帧黑帧、分辨率一致、实测耗时 |
| **G-FRAME** 🆕 | `24-projection-audit.py` | **渲染前**：人物 ≥11% 画高、水面 ≥26%、主体 ≥33%、无前景遮挡（比例判据，不写死像素） |
| **G-MOTION** | `18-motion-audit.py` | 成片 >0.5s 冻结判死 + 闪烁热力图 |

## 五、渲染预算（实测，不是估算）

本机基线：Ubuntu 22.04 / 2 核 / 3 GB / 纯 CPU 软渲染，Blender 4.5.17 LTS。

| 档位 | 分辨率 | 采样 | 实测单帧 | 300 帧预计 |
|---|---|---|---|---|
| `draft` | 640×360 | 16–20 | 6–9 s | 30–45 min |
| `preview` | 960×540 | 24 | 20–43 s | 1.7–3.6 h |
| `final` | 1280×720 | 48 | **67 s** | **5.6 h** |

**开运动模糊约翻倍。** 超 2 小时必须回制片人确认档位，不许先开工再发现渲不完。

提速优先级（从上往下，先动上面的）：
`persistent_data` → 自适应采样 + OIDN 降噪 → 降弹射 → 降分辨率 → 减远景 LOD → 最后才降采样。

详见 `references/CYCLES-RENDER.md`。

## 六、0–8 步工作流

| 步骤 | 到岗专家 | 产出 | 用户拍板 |
|---|---|---|---|
| **0 需求** | producer → director → CI | production-brief / pipeline-plan（**含渲染档位**） | — |
| **1 定主题** | producer → director → CI | 需求单定稿（模式选择） | **① 主题** |
| **2 内容** | story-supervisor → domain-expert → director → CI | story-spine / outline / evidence-ledger | **② 大纲** |
| **3 分镜与视觉** | art-director → character-designer → storyboard-artist → set-dresser → (lighting ∥ shader ∥ cinematographer ∥ transition ∥ sim ∥ gn ∥ render-budget ∥ modeler ∥ animation ∥ info ∥ pipeline) → visual-pm → director → CI | style-bible / storyboard / **七份 spec** / handoff-spec | — |
| **4 素材** | (asset-scout ∥ texture-hdri-scout) → asset-pipeline ∥ rig-animator ∥ sim-cache → asset-supervisor → CI | asset-manifest / pipeline-report / rig-audit / cache-report | — |
| **5 画面与文字** | blender-td 构建 → 场景图导出 → 投影预检 → 各专家核对 → visual-pm 仲裁 → director → CI | **out/scene.blend** / scene-graph / projection-report / design-code-diff / screen-text | **③ 关键帧 ④ 画面文字** |
| **6 声音** | screenwriter → voice-director → director → CI | voice-lines / narration-full.mp3 或 beat-map | — |
| **7 剪辑字幕** | (editor ∥ subtitle ∥ voice 混音 ∥ compositor 调色) → visual-pm → director → CI | plan / subtitles / grade-spec / finish-report | — |
| **8 导出交付** | render-budget → render-engineer → compositor → director 试片 → producer → CI | out/final.mp4 / render-report / inspection-log | **⑤ 成片** |

返工：单步 ≤3 轮、全局 ≤9 轮，超限升级用户。

## 七、画面优先规则（顺序不可颠倒）

1. 先出静态帧（`05-build.py <项目> --frame 45`）
2. **先过 G-FRAME 投影预检**，人物/水面/主体像素高度达标再往下走
3. 提取画面文字 → `screen-text.json`
4. **停下给用户过目**
5. 按意见改规格数值 → 重跑构建器
6. 然后才写口播/节拍表、配音、字幕
7. 绑定时间轴 → 全片渲染

## 八、快速上手

```bash
# 0. 装 Blender（清华镜像，实测 5.7 MB/s）
python3 scripts/blender_env.py            # 找不到会打印可直接执行的安装命令

# 1. 建独立项目
python3 scripts/00-init.py 广州塔夜景 --duration 10 --profile preview

# 2. 专家出规格（任务书）
python3 scripts/16-team-dispatch.py step 3 --dir <项目>
python3 scripts/16-team-dispatch.py brief set-dresser --dir <项目> > <项目>/src/team-briefs/set-dresser.md

# 3. 构建 + 预检 + 单帧 + 闸门
python3 scripts/05-build.py <项目> --frame 45 --gates

# 4. 全片渲染 + 编码 + 交付闸门
python3 scripts/07-export.py <项目> --resume

# 5. 总检验签字
python3 scripts/15-chief-inspector.py <项目> sign 8 PASS "五项实测达标"
```

## 九、素材铁律

- **真实资产优先**：英雄主体与近景必须 T1（≥20k 面 或 ≥2k 贴图 + 完整 PBR）；
  T2 低模只许进远景群像；T3 程序化仅用于数学曲面、图表、抽象图形或有结构依据的自建。
- **许可红线**：CC0 直接用；CC-BY 署名进 credits.json；NC/ND 拒收。
- **GLB 陷阱**：不少模型自带辅助网格（`Soldier.glb` 有半径 1m 的 Icosphere）。
  只合并蒙皮到骨架的部件，其余隐藏，否则归一化后画面里只剩一颗球。
- **群像陷阱**：直接 copy 带 Armature 修改器的网格，所有副本共用同一副骨架，
  渲染时全部塌回原点。散布原型必须先 `bake_static()` 烘姿态。

## 十、依赖

- **Blender 4.5 LTS**（便携版即可，无需系统安装）；纯 CPU 可跑，无需显卡
- Python 3.9+：edge-tts / imageio-ffmpeg / pillow（口播与字幕用）
- 系统 ffmpeg
- 无需 API key；专家执行依赖编排层可派发子代理

完整引导 `references/GUIDE.md`；迁移对照 `references/MIGRATION-FROM-THREE.md`；名册 `references/TEAM-ROSTER.md`。