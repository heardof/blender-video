# 完整引导

从零到成片的最短路径。所有命令都在技能根目录下执行。

## 0. 装 Blender（一次性）

```bash
python3 scripts/blender_env.py
```

找不到就按它打印的命令装。清华镜像实测 5.7 MB/s：

```bash
mkdir -p tools && cd tools
curl -L -o b.tar.xz https://mirrors.tuna.tsinghua.edu.cn/blender/release/Blender4.5/blender-4.5.17-linux-x64.tar.xz
tar xf b.tar.xz && mv blender-4.5.17-linux-x64 blender
```

便携版解压即用，**纯 CPU 可跑，不需要显卡**。
`blender_env.py` 会依次找：环境变量 `BLENDER_BIN` → PATH → 项目 `tools/blender/blender` → 常见安装位置。

## 1. 定档位（第 0 步，必须先跟用户确认）

| 档位 | 分辨率 | 采样 | 实测单帧 | 300 帧 |
|---|---|---|---|---|
| draft | 640×360 | 16–20 | 6–9 s | 30–45 min |
| preview | 960×540 | 24 | 20–43 s | 1.7–3.6 h |
| final | 1280×720 | 48 | 67 s | **5.6 h** |

运动模糊约翻倍。**超 2 小时必须回制片人确认，不许开工后才发现渲不完。**

## 2. 建独立项目

```bash
python3 scripts/00-init.py 广州塔夜景 --duration 10 --profile preview
```

产出 `<项目>/`，含 `config/ src/spec/ src/team-briefs/ public/ scripts/ out/`。
七份规格骨架已写好空壳，专家往里填数值。项目完全隔离，不与其他视频共享。

## 3. 派专家出规格

```bash
python3 scripts/16-team-dispatch.py step 3 --dir <项目>
python3 scripts/16-team-dispatch.py brief set-dresser --dir <项目>
```

`step` 打印本步到岗专家与交付物；`brief` 打印某位专家的完整任务书。
`roster` 生成名册文档（**该命令自己写文件，不要用 shell 重定向覆盖**）。

七份规格是唯一契约：

```
scene-manifest  置景清单 + scatter + camera_corridor
material-spec   materials + facades
light-plan      world + lights + view_transform
camera-plan     camera.keys + dof
render-budget   res / samples / bounces / motion_blur
post-stack      合成节点栈
fx-spec         atmosphere + sims
```

## 4. 构建 + 预检 + 单帧 + 闸门

```bash
python3 scripts/05-build.py <项目> --frame 45 --gates
```

这一条命令做四件事：

1. `build_scene.py` 从规格生成 `out/scene.blend`，写 `src/build-report.json`
2. `inspect_scene.py` 导出 `src/scene-graph.json`（**所有闸门的唯一事实源**）
3. `projection_check.py` 渲染前算人物/水面/主体的像素高度与前景遮挡
4. 渲一帧 `out/frames/frame_0045.png`，跑闸门

**先过 G-FRAME 再往下走。** 人物 <40px、水面 <95px、主体 <120px 就先改机位，
不要渲完几小时才发现构图废了。

单独跑闸门：

```bash
python3 scripts/run.py gates <项目>
```

## 5. 停下给用户过目

把单帧交给用户看。要改就**改 `src/spec/*.json` 的数值，重跑构建器**。
禁止字符串替换改场景，禁止一次改十个变量再猜哪个起作用。

## 6. 声音

口播模式：

```bash
python3 scripts/02b-voice-lines.py <项目>
python3 scripts/04-voice.py <项目>
python3 scripts/05-plan.py <项目>     # ffprobe 实测每句时长 → plan.json
python3 scripts/06-subtitles.py <项目>
```

无口播模式：音频总监出 `beat-map.json`，再走 `05-plan.py`。

## 7. 全片渲染 + 编码

```bash
python3 scripts/07-export.py <项目> --resume
```

- 分块渲染 + 断点续渲，已存在的帧自动跳过
- 启动前检查残留 `render_frames.py` 进程（两个进程同写 frames 会互相覆盖）
- 渲完 ffmpeg 编码 h264 + aac
- 写 `out/render-report.json`

## 8. 交付闸门 + 签字

```bash
python3 scripts/23-render-audit.py <项目>
python3 scripts/18-motion-audit.py <项目>
python3 scripts/15-chief-inspector.py <项目> sign 8 PASS "五项实测达标"
```

## 9. 打包

```bash
python3 scripts/10-package.py <项目>
```

产出 zip：规格 + `.blend` + 成片 + 报告 + 素材清单，可换机器复现。

## 常见卡点

| 现象 | 原因 | 解法 |
|---|---|---|
| 闸门报「找不到 scene-graph」 | 没先导出 | 先跑 `05-build.py`，或手动跑 `inspect_scene.py` |
| bpy 脚本报参数错误 | 参数位置不对 | 必须 `blender -b <blend> -P <script> -- <args>`，参数在 `--` 之后 |
| 楼像没完工 | 幕墙 UV 没归一 | `prims.facade_uv()`，见 SHADING-MATERIALS.md |
| 画面里只剩一个人 | 副本共用骨架 | 原型先 `bake_static()`，见 ANIMATION.md |
| 归一化后满屏是球 | GLB 自带辅助网格 | 只合并有 Armature 修改器的部件 |
| 渲染慢得离谱 | 没开 persistent_data | 见 CYCLES-RENDER.md 提速优先级 |
| 成片沙沙跳 | animated_seed 没关 | `cycles.use_animated_seed = False` |