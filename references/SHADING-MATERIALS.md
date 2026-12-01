# 材质与着色节点

归属：`shader-artist`

## 一、Principled BSDF 通道口径（Blender 4.x）

| 参数 | 4.x 输入名 | 典型值 | 说明 |
|---|---|---|---|
| 基础色 | `Base Color` | sRGB 转线性 | 构建器接受 `#RRGGBB`，自动转线性 |
| 金属度 | `Metallic` | 金属 0.9–1.0，非金属 0 | **金属必须有环境反射才不死黑** |
| 粗糙度 | `Roughness` | 金属 0.15–0.4，混凝土 0.7–0.85 | 低于 0.05 会出萤火虫 |
| 折射率 | `IOR` | 水 1.333，玻璃 1.45 | |
| 透射 | `Transmission Weight` | 玻璃 0.9，水 0.3 | 4.0 前叫 `Transmission` |
| 清漆 | `Coat Weight` | 车漆 0.6 | 4.0 前叫 `Clearcoat` |
| 绒感 | `Sheen Weight` | 布料 0.3 | |
| 次表面 | `Subsurface Weight` | 皮肤 0.15 | |
| 自发光 | `Emission Color` + `Emission Strength` | 窗光 2.0–2.6 | **不靠 Base Color 假装发光** |

`kit/materials.py` 的 `ALIASES` 做了 4.x 新旧名兼容，spec 里写小写键即可。

## 二、色彩空间（错一个通道就假）

| 通道 | 色彩空间 |
|---|---|
| Base Color / Emission | **sRGB** |
| Roughness / Metallic / Normal / AO / Displacement / Alpha | **Non-Color** |
| HDRI (.hdr/.exr) | Linear Rec.709 |

G-LOOKDEV 会按文件名关键词核对，错配直接 FAIL。

## 三、贴图映射

有贴图必须给 `texture_scale`，禁止一张图糊满整面墙：

```json
{"id":"plaza","base_color":"#2a2f38","roughness":0.62,
 "textures":{"base_color":"textures/plaza_diff.jpg","normal":"textures/plaza_nor.jpg",
             "roughness":"textures/plaza_rough.jpg"},
 "texture_scale":[24,14],"normal_strength":0.8}
```

法线必须经 `Normal Map` 节点再接 `Normal`，不能直连。
位移接 `Displacement` 输出，`disp_scale` 控制强度。

## 四、程序化幕墙（`facades`）

```json
"facades":[{"id":"facade_a","cols":14,"rows":110,"lit_ratio":0.34,
            "wall":"#141b28","lit":"#ffd9a0","emission_strength":2.6}]
```

节点树做三件事：
1. `fract(uv.x × cols) < 0.72` 与 `fract(uv.y × rows) < 0.66` 相乘 → 窗格掩膜（留出竖挺与楼层带）
2. 用 cell id 做哈希 → 逐窗随机亮灯，比例 `lit_ratio`
3. 窗格掩膜混基础色，亮窗掩膜混自发光

**前提：UV 必须逐面归一到 0–1。**
`prims.facade_uv()` 负责这件事。不做的话 `fract` 会在一个立面上重复上万次，
抗锯齿把它平均成一片纯色 —— 楼就「看不出层数、像没完工」。

## 五、材质验收清单

- [ ] 金属 `metallic ≈ 1` 且 World 有环境（否则死黑塑料）
- [ ] 玻璃 `transmission > 0` 或 `alpha < 1`
- [ ] 自发光走 Emission，不是亮 Base Color
- [ ] 贴图色彩空间逐通道正确
- [ ] 有贴图必有 `texture_scale`
- [ ] 幕墙 `cols/rows` 与真实开间层数一致，且 UV 已归一
- [ ] 法线经 Normal Map 节点

## 六、常见观感问题与对应参数

| 观感 | 原因 | 改哪里 |
|---|---|---|
| 塑料玩具 | metallic=0 且 roughness 一刀切 | 分材质给真实粗糙度，金属提 metallic |
| 死黑一片 | World strength=0 或无环境 | 给 HDRI / 程序天空 |
| 楼像没完工 | 立面无结构 | 用 facades，且 UV 归一 |
| 整面墙糊成光斑 | Glare 阈值太低 | 阈值提到 0.85–0.95 |
| 人看不见 | 人物亮度低于建筑暗部 | 人物材质提亮 + 正面补光，见 LIGHTING-WORLD.md |
| 水面像镜子不像水 | roughness=0 且无起伏 | roughness 0.05 + 微位移 |