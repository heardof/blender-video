# 动画与时间轴

归属：`animation-director` / `rig-animator`

## 一、时间轴唯一事实源

`src/plan.json` 是唯一时间轴。所有动画关键帧、转场、字幕、音频 cue 都对齐它。

- **fps 固定 30**（`render-budget.json` 里写死），全链路不许各算各的。
- 帧号从 0 起，`frame_end = ceil(总秒数 × fps) - 1`。
- 口播模式：每句时长来自 `ffprobe` **实测**，不许按字数估。
- 无口播模式：来自 `beat-map.json` 的节拍行。

## 二、步骤表（动画总监交付物）

```json
{"steps":[
  {"id":"s1","line_id":"L1","frames":[0,89],
   "action":"相机沿 -Y 推进 11 米，仰角从 3° 抬到 9°",
   "easing":"linear","focus":"tower","motivation":"让观众走近塔"}]}
```

每步必须写：**帧范围 / 具体动作 / 缓动函数名 / 焦点对象 / 叙事动机**。
「镜头动起来」「加个动画」这类描述一律退回。

## 三、缓动

`linear` / `ease_in` / `ease_out` / `ease_in_out` / `cubic_in_out` / `expo_out`

Blender 原生只有 BEZIER/LINEAR/CONSTANT，没有这些命名缓动。
`core.bake_eased_keys()` 按缓动函数采样，烘成密集 LINEAR 关键帧。
**烘完仍是纯关键帧**，任意帧可 seek，断点续渲不会跳。

匀速段必须 `linear`，别用 BEZIER —— Blender 默认贝塞尔会自动加减速，
推镜就变成「一顿一顿」。

## 四、绑定与人物动画

### 选段必须实测

```json
{"asset":"Xbot.glb","action":"walk","in_out":[0,30],"speed_scale":1.0,
 "loop":true,"foot_ground":true}
```

Action 名必须来自导入后实测的清单，不能凭印象写。
已实测：`Xbot` = agree/headShake/idle/run/sad_pose/sneak_pose/walk；
`Soldier` = Idle/Run/TPose/Walk；`Michelle` **只有 SambaDance/TPose，不能走路**。

### 群像不能用共用骨架的副本

带 Armature 修改器的网格直接 `copy()`，所有副本共用同一副骨架，
渲染时全部塌回骨架原点 —— 画面里只剩一个人。

**散布原型必须先 `assets.bake_static()`**：
选 action → 设 `pose_frame` → `convert(target='MESH')` 烘成静态姿态。
烘完的网格没有修改器，副本各走各的位置。

### 接地

烘完按真实 bbox 把脚底贴到 `ground_z`。`core.ground_object(ob, mode='sit')`。

### ★ 两个必查的资产姿态坑

1. **Y-up 资产会躺平**：`Soldier.glb` 导入后身高落在 Y 轴（Y≈1.73、Z≈0.85），
   归一化按躺着的长度缩放 → 人变成贴地扁片。`assets.fix_up_axis()` 按
   「顶点最多的网格的局部尺寸」判定，Y 明显大于 Z 就绕 X 转 90°。
2. **散布会抹掉立正修正**：`scatter()` 若写 `rotation_euler=(0,0,yaw)`，
   会把原型的 X 轴修正清零，所有副本又躺平。必须继承原型 X/Y 旋转。
   排查就看原型 `rotation_euler[0]` 是不是 1.57。

## 五、确定性红线

- `cycles.use_animated_seed = False` —— 否则每帧噪点图案不同，成片会「沙沙跳」。
- 禁止 `time.time()` / `random.random()` 无种子调用 / `Scene Time` 驱动随机。
- 所有随机走 `random.Random(seed)`，seed 写进 `scene-manifest.json`。
- G-CLOCK 会扫描源码里的实时时钟调用。

## 六、验收

- [ ] 每步有帧范围 / 动作 / 缓动名 / 焦点 / 动机
- [ ] fps 全链路一致
- [ ] Action 名实测存在
- [ ] 群像原型已烘静态姿态
- [ ] 人物真实接地
- [ ] animated_seed 关闭，seed 固定
- [ ] 相机关键帧覆盖到片尾（G-CLOCK）