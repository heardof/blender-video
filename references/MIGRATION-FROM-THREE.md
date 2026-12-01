# Three.js → Blender 迁移对照

归属：全员。**这份文档记录的是真实踩过的坑，不是理论对照。**

## 一、概念对照

| Three.js / WebGL | Blender / bpy | 说明 |
|---|---|---|
| `Scene` / `Group` | `Scene` / `Collection` | 集合可嵌套，闸门能直接数对象 |
| `Mesh` + `BufferGeometry` | `Object` + `Mesh` | 物体与数据分离，副本可共享网格 |
| `MeshStandardMaterial` | `Principled BSDF` 节点树 | 参数更完整：透射/清漆/绒感/次表面 |
| `InstancedMesh` | 共享 mesh 的副本 / `Instance on Points` | 面数不翻倍 |
| `PMREMGenerator` + `envMap` | `World` 节点 + Environment Texture | **不需要预滤波，Cycles 直接采样** |
| `DirectionalLight` / `PointLight` | `SUN` / `POINT` / `AREA` / `SPOT` | AREA 有真实面积与软阴影 |
| `EffectComposer` 后处理栈 | `Compositor` 节点 + Cycles 物理效果 | DOF/运动模糊/GI 不再靠后处理假装 |
| `UnrealBloomPass` | `CompositorNodeGlare` (FOG_GLOW) | 阈值口径不同，见 COMPOSITING.md |
| `BokehPass` | 相机 `dof.aperture_fstop` | **物理景深，不需要 maxblur 调参** |
| `seek(frame)` 手工确定性 | `scene.frame_set(n)` | 引擎原生支持 |
| Puppeteer 截帧 | `bpy.ops.render.render(write_still=True)` | 无需浏览器 |
| `renderer.shadowMap` | Cycles 光线路径 | **真实阴影，无 bias/normalBias 调参** |

## 二、可以直接删掉的 WebGL 补丁

这些在 Blender 里不但没必要，做了反而出错：

1. **几何镜像倒影**（`mirror.scale.y = -1` + `DoubleSide`）
   Cycles 的反射是物理真实的。水面给 `IOR 1.333` + `roughness 0.05` 就有倒影。
   镜像法还会被水面下的不透明面挡住，上一代为它把江面延伸到塔基、对岸地面后退 52 米。

2. **`applyFade` / `applyFocus` 的材质去重**
   构建器统一创建材质，不存在 32 根斜柱共用一个材质被乘算 32 次的问题。

3. **阴影 bias / normalBias 调参**
   Cycles 没有 shadow map，没有阴影痤疮，也没有 peter-panning。

4. **`uv2` for aoMap**
   Blender 的 AO 走 Cycles 真实环境光遮蔽，或在着色节点里显式接 AO 贴图。

5. **SwiftShader 软渲染的 draw call 预算**
   Cycles 的代价模型是「像素 × 采样 × 弹射」，不是 draw call。预算口径完全不同。

## 三、迁移时新踩的坑（Blender 侧，已在代码里修掉）

### 1. 幕墙 UV 必须逐面归一

`cube_project` / `smart_project` 的 UV **不是每面 0–1**。
直接拿去做 `fract(uv * cols)`，一个立面上会重复上万次，走样成一片纯色 ——
这就是「楼像没完工、看不出层数」的数学根因。

解法：`prims.facade_uv(ob)` 按多边形法线主轴，把每个面的 UV 归一到 0–1。
这样 `cols` 就真的等于开间数，`rows` 真的等于层数。

### 2. GLB 自带辅助网格

`Soldier.glb` 里有一个 42 顶点、半径 1 米的 `Icosphere`。
按导入顺序取 `meshes[0]` 会把真人合并进这颗球，归一化后画面里只剩球。

解法：`assets.join_meshes()` **只合并有 Armature 修改器的部件**，
其余隐藏；并按顶点数选最大者当主体。

### 3. 群像副本共用骨架

直接 `proto.copy()` 一个带 Armature 修改器的网格，
所有副本仍指向同一副骨架，渲染时全部塌回骨架原点 —— 画面里只剩一个人。

解法：散布原型先 `assets.bake_static()` 烘成静态姿态网格。
要真走路动画则需逐副本骨架或集合实例。

### 4. 原型提前隐藏污染副本

`scatter()` 里散布完就 `proto.hide_render = True`，
第二个 scatter 的 `copy()` 会连隐藏标志一起继承；
而 `hide_viewport` 的物体不参与 depsgraph 求值，`bound_box` 拿到陈旧值，接地失败。

解法：副本显式 `hide_render = False; hide_viewport = False`；
原型统一在**全部散布完成后**由 `prims.hide_protos()` 隐藏。

### 5. join 之后 RNA 引用失效

`bpy.ops.object.join()` 之后访问被合并对象的 `.name` 会抛
`ReferenceError: StructRNA of type Object has been removed`。

解法：名字必须在 join **之前**取出来存成字符串列表。

### 6. Blender 4.5 节点接口改名

| 节点 | 旧写法 | 4.5 实际 |
|---|---|---|
| LensDistortion | `inputs["Distort"]` | `inputs["Distortion"]`，Fit/Jitter 变成输入插槽 |
| MixRGB（合成） | `inputs["Color1"/"Color2"]` | 两个颜色输入**同名 Image**，必须按索引 1/2 |
| ColorBalance | `inputs["Lift"]` | Lift/Gamma/Gain 各有两套同名插槽，按索引 2/4/6 |
| Blur | `size_x` / `size_y` | 属性仍在，失败时回退 `inputs["Size"]` 向量 |

`kit/compositor.py` 的 `_set_in()` 做了「按名 → 按索引 → 按属性」三级回退。

### 7. 点路径属性赋值

`dof.focus_distance` 这类点路径不能 `getattr(obj, "dof.focus_distance")`。
`core._assign()` 逐段走 `getattr`，最后一段才赋值。

## 四、口径变化清单

| 项 | Three.js 口径 | Blender 口径 |
|---|---|---|
| 焦距 | FOV 度 | **mm 焦距 + 36mm 传感器** |
| 光圈 | aperture 0.00052（经验值） | **f-stop 5.6（真实光学）** |
| 灯光强度 | intensity 1.6（无量纲） | **能量 W（AREA/POINT）或 W/m²（SUN）** |
| 色温 | 手调 RGB | **直接写 K，构建器转线性 RGB** |
| 曝光 | toneMappingExposure | `view_settings.exposure` + AgX |
| 性能预算 | draw call / 三角面 | **像素 × 采样 × 弹射 → 秒/帧** |
| 人物身高 | 1.74 unit（双尺度） | **1.74 米（统一米制）** |
### 8. ★ Y-up 资产进 Blender 会「躺平」

不是所有 glTF 都按规范转好轴。`Soldier.glb` 导入后人是躺着的：
身高落在 **Y 轴**（Y≈1.73、Z≈0.85），归一化按「躺着的长度」缩放，
人变成贴地的扁片 —— 画面上是一团分不清的色块，这就是「人物看不见」的一半原因。

判据不能拿全场景 bbox：资产常自带半径 1m 的辅助球，把 X/Z 撑到 2m，
躺着的人看起来就像方块，判据失效。**只看顶点数最多的那个网格的局部顶点范围**，
纵深 Y 明显大于高度 Z 就绕 X 转 +90°（`kit/assets.fix_up_axis()`）。

### 9. ★ 散布把原型的立正修正抹掉

`scatter()` 里若直接写 `ob.rotation_euler = (0, 0, yaw)`，
会把原型身上的 X 轴修正清成 0，所有副本又躺回地面。
**必须保留原型 X/Y 旋转，只叠加绕 Z 的朝向角。**

这条和上一条是同一现象的两个断点，任一处漏了，画面里的人都躺一片。
排查顺序：先看原型（`bpy.data.objects['crowd_proto'].rotation_euler[0]` 应为 1.57），
再看副本。

### 10. 投影预检的三个口径坑

`projection_check.py` 第一版把「水面 0.35px」报成致命缺陷，其实是口径错了：

1. **不能用世界 Z 高度算水平面**。水面/地面的 Z 跨度≈0，算出来永远是 0px。
   必须把包围盒角点投影到屏幕，取纵向跨度。
2. **不能只用 8 个角点**。超宽物体（江面 x=±110）的角点横向张角极大，
   透视下纵向投影失真。补上「面中心」才拿得到真实跨度。
3. **只统计真正入画的实例**。画面外的人再大也不该算进「观众看得见的人物尺寸」。

改对之后同一场景从「水面 0.35px」变成「91px」，闸门才真的在拦东西。

### 11. 阈值要按画面高度比例，不要写死像素

`120px / 40px / 95px` 这套在 640×360 下等于 33% / 11% / 26% 画高，
放到 1920×1080 就形同虚设。`24-projection-audit.py` 已改成比例判据
（`src/spec/frame-targets.json` 里给 >1 的数才按像素解释）。

## 五、人物「看不见」的完整排查链

按这个顺序查，一次定位：

1. **资产轴**：原型 `rotation_euler[0]` 是否为 90°？否 → 第 8 条
2. **副本旋转**：副本是否继承了原型 X 旋转？否 → 第 9 条
3. **像素高**：G-FRAME 报的中位像素高是否 ≥11% 画高？否 → 改机位或把人放近
4. **入画**：`in_frame` 是否 >0？否 → 机位俯角超过半竖直角，人掉出画面底部
5. **亮度**：人物区域亮度是否 ≥ 建筑暗部 × 2.2？否 → 加正面补光 + 提亮衣物
6. **对比**：人物与地面是否同色系？是 → 换深/浅色服装或压暗地面

### 12. 水面细分写死 5 级 → 单块江面 100 万面
`prims.water()` 原来固定 `levels = 5`。对一块 220×340m 的江面，SIMPLE 细分 5 级 = 1024×1024 面 = **单水面就 100 万面**，直接把 G-REAL 的 120 万预算吃光，渲染还慢一倍，肉眼完全看不出差别。
**解法**：细分级别由**目标格子边长**反推 —— `levels = round(log2(span / cell))`，`cell` 默认 4m，夹在 2–9 级之间。同样的江面降到约 4 千面，4m 的格子远小于水面被扰动出的波长，反射照样是碎的。

### 13. 群像逐个拷高模 → 38 人 186 万面
Xbot 一个就 4.9 万三角。把原型 copy 38 次得到 186 万面，这才是面数超标的真正大头（水面只占 100 万里的 4 千）。
**解法**：`elements[].decimate = 0.16`，由 `assets.decimate()` 在烘焙后立刻 COLLAPSE 减面。1.7m 高的人在 16% 密度下轮廓与姿态仍然成立，贴近镜头的主角单独保留高模即可。
**判据**：决定减面比例的不是「好不好看」，而是「这个人在画面里占多少像素」—— 低于 60px 高的群像，8k 面与 49k 面在成片里是同一张脸。
