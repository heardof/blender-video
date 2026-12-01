# CHANGELOG

## 1.0.0 (2026-12-01)

首个版本。基于 `my-3d-video` v5.0.0 全面替换渲染引擎：Three.js/WebGL → Blender 4.5 LTS/Cycles。
**旧技能保持不动，本技能是独立新包。**

### 引擎替换

- 渲染器：WebGL 光栅化 → **Cycles 真实路径追踪**（CPU 可跑，OIDN 降噪）
- 反射/折射/景深/运动模糊/全局光照全部由物理产生，删除几何镜像 hack 与 BokehPass 经验参数
- 色彩管理：AgX（替代手工 tone mapping）
- 场景持久化为真实 `.blend`，可 GUI 打开继续编辑

### 架构：规格驱动

- 专家只写 `src/spec/*.json` 七份数值规格，不再手写大场景文件
- `scripts/bpy/build_scene.py` 唯一入口，确定性生成 `.blend` + `build-report.json`
- `scripts/bpy/inspect_scene.py` 从真实 `.blend` 导出 `scene-graph.json`，
  **成为所有闸门的唯一事实源**（消除「正则猜源码、写了≠实现了」）
- `scripts/bpy/projection_check.py` **渲染前**针孔投影预检构图

### 专家团：32 人 / 11 部门 → 34 人 / 12 部门

- 全部岗位改写为 Blender 原生职责
- 新增 `gn-artist` 几何节点专家、`sim-cache` 模拟缓存专家
- `three-engineer` → `blender-td`，`webgl-pipeline` → `pipeline-engineer`，
  `perf-budget` → `render-budget`，`shader-artist` 改走 Principled 节点
- 新增独立的渲染部与合成部
- 生成器 `scripts/make_team.py` 是内容的真正源，改后重跑，不手改 JSON

### 闸门：4 道 → 11 道

新增 G-FRAME（渲染前构图）、G-LOOKDEV（灯光材质）、G-SCENE（置景八层真实接地）、
G-REAL（资产真实度）、G-CLOCK（时钟确定性）、G-RENDER（帧完整性）等。
判据全部读真实场景图与真实渲染产物。

### 已修掉的真实 Blender 侧 bug（详见 MIGRATION-FROM-THREE.md）

1. 点路径赋值不支持 → `dof.focus_distance` AttributeError
2. Blender 4.5 合成节点接口改名与同名插槽（LensDistortion / MixRGB / ColorBalance / Blur）
3. **幕墙 UV 根因**：`cube_project` 的 UV 不是每面 0–1，`fract` 走样成纯色 → 新增 `facade_uv()` 逐面归一
4. **GLB 自带辅助网格**：`Soldier.glb` 含半径 1m 的 Icosphere → 只合并有 Armature 修改器的部件
5. join 后 RNA 失效 → 名字必须在 join 前取出
6. **群像副本共用骨架** → 新增 `bake_static()` 烘静态姿态
7. 原型提前隐藏污染副本 + 接地失败 → 副本显式置可见，散布完统一隐藏
8. 前景遮挡 → scatter 新增 `avoid` 与 manifest 级 `camera_corridor`

### 实测基线（2 核 / 3 GB / 纯 CPU）

- 冒烟 640×360 / 24 采样：6.54 s/帧
- 基准 1280×720 / 48 采样 / 40 盒：66.89 s/帧 → 300 帧约 5.6 小时
- 城市夜景 61 万面 / 640×360 / 20 采样 / 运动模糊：9.1 s/帧

据此定死 draft / preview / final 三档，超 2 小时必须回制片人确认。
### 1.0.0 收尾补丁（样片跑完回归后）

- `prims.water()` 细分级别改为按目标格子边长（默认 4m）反推，不再写死 5 级；220×340m 江面从 100 万面降到 4 千面
- 新增 `assets.decimate()` 与 `elements[].decimate` 字段；群像原型按入画像素高减面（样片取 0.16），38 人从 186 万面降到 30 万面
- 全场景面数 2,006,694 → **391,710**，G-REAL 回到 PASS
- `24-projection-audit.py` 改为按画面高度比例判据（hero 33% / person 11% / water 26% / blocker 35%）
- `blender_env.find_blender()` 增加 glob 兜底，能在项目 `tools/` 之外找到 Blender
- 样片端到端复跑：90/90 帧、G-RENDER 与 G-MOTION PASS、10 道闸门「全部通过」
