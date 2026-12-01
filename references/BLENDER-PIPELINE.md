# Blender 管线总纲

归属：`pipeline-engineer` / `blender-td`

## 一、管线全貌

```
专家 → src/spec/*.json（七份数值规格）
        ↓  scripts/bpy/build_scene.py      ← 唯一场景生成入口
     out/scene.blend  +  src/build-report.json
        ↓  scripts/bpy/inspect_scene.py
     src/scene-graph.json                  ← 所有闸门的事实源
        ↓  scripts/bpy/projection_check.py
     src/projection-report.json            ← 渲染前构图预检
        ↓  scripts/bpy/render_frames.py    ← 分块 + 断点续渲
     out/frames/frame_0000.png …
        ↓  ffmpeg
     out/final.mp4
```

**每一步都可单独重跑，互不污染。** 改规格只影响第一步，后面全部自动跟着变。

## 二、为什么必须是规格驱动

上一代 Three.js 项目的真实事故：

- 用字符串 `replace` 改 900 行的 `scenes.mjs`，一次拼接把文件复制成两段，
  `LAYOUT` / `smooth` / `clamp01` 重复声明，语法直接坏掉。
- `makeTowerBlock` 创建了 group 却从未 `g.add()`，五栋楼根本没进场景，
  肉眼看渲染图看不出来，要靠 probe 脚本 evaluate 才查得到。
- `applyFade()` 对被 32 根斜柱共用的同一材质重复乘算 32 次，`0.625^32 ≈ 2.9e-7`，
  结尾格构直接消失。

这些都不是「不够小心」，是**手工维护大文件 + 用文本猜引擎状态**的必然结果。

规格驱动把这三类事故物理消除：

1. 场景由构建器生成，没有「改了 A 忘了 B」的空间。
2. 每个元素落地与否由 `build-report.json` 逐条记录，BLOCKED 必须查明。
3. 材质由构建器统一创建与赋值，不存在共享材质被重复乘算。

## 三、确定性契约

| 项 | 要求 |
|---|---|
| 随机 | 一律 `core.rng(seed)`，seed 写进 `scene-manifest.seed` |
| Cycles 采样 | `seed` 固定，`use_animated_seed = False` |
| 动画 | 全部 `keyframe_insert(frame=…)`，由 Blender 的 frame 驱动 |
| 缓动 | 稀疏关键帧 + 缓动名 → `bake_eased_keys()` 烘成密集关键帧 |
| 仿真 | 先烘磁盘缓存再渲染，禁止渲染时现算 |
| 时间函数 | 源码禁止 `time.time()` / `datetime.now()` / 无种子 `random` |

Blender 的 `frame_set(n)` 天然可 seek，不需要 WebGL 那套 `seek(ms)` 补丁。

## 四、缓动为什么要烘焙

Blender 原生插值只有 BEZIER / LINEAR / CONSTANT 等几种，
没有 `expo_out`、`cubic_in_out` 这类命名缓动。

`core.bake_eased_keys()` 的做法：把相邻两个关键帧之间按缓动函数采样 N 次，
每次都插一个真实关键帧，最后统一设成 LINEAR。
结果仍然是纯关键帧动画，可 seek、可复现、可被闸门读出。

默认 `samples_per_seg=10`（相机位移），焦距与景深用 6。
帧数多的长镜头可调低，避免关键帧爆炸。

## 五、单位与坐标

- `unit_settings.system = 'METRIC'`，`scale_length = 1.0`，**1 unit = 1 米**。
- 禁止双尺度（上一代项目前景带 ×14.3 观感尺度，导致路灯算出来 74 米，物理不成立）。
- 相机默认看 -Y，Z 向上。人物面向相机通常 `face = "-Y"`。
- 接地由 `core.ground_object(obj, mode, z)` 统一执行：
  `sit` 底面贴 z，`embed` 下沉 5%，`float` 不动。

## 六、集合分层

`core.ensure_layers()` 建八个集合，对应置景八层：

```
L0_terrain  L1_hero  L2_mid  L3_far  L4_props  L5_life  L6_atmos  L7_scale_ref
```

元素的 `layer` 字段写 `"L1"` / `"L1_hero"` / `"hero"` 都能识别。
闸门直接数每个集合里的真实对象数，空集合会被 G-SCENE 抓出来。

## 七、常见失败与定位

| 现象 | 先看哪里 |
|---|---|
| 构建报 BLOCKED | `src/build-report.json` 的 `reason` 与 `trace` |
| 元素在但画面没有 | `projection-report.json` 的 `in_frame` 与 `px_height` |
| 画面里有不该有的东西 | `scene-graph.json` 搜 `hide_render: false` 的物体 |
| 材质不生效 | `scene-graph.json` 的 `materials[].principled` 与 `uv_layers` |
| 渲染慢 | `out/render-summary.json` 的 `avg_frame_s`，对照 CYCLES-RENDER.md |