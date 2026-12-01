# 灯光与世界环境

归属：`lighting-artist`

## 一、World 是第一责任人

**没有环境光，金属就没有东西可反射，渲出来就是死黑塑料。**
这是上一代项目「建筑像没完工」的一号根因（`world.environment = null`）。

两条路：

1. **HDRI**（首选）：`world.hdri` 指向 `public/hdri/xxx.hdr`。
   夜景选 blue hour / night 类别，`strength` 0.2–0.6。
2. **程序天空**（无 HDRI 时）：`use_sky: true`，Nishita 模型。
   ```json
   {"use_sky":true,"strength":0.35,"sun_elevation_deg":-3.0,
    "sun_rotation_deg":200,"sun_intensity":0.25,"air_density":1.6,"dust_density":4.0}
   ```
   太阳仰角负值 = 地平线以下，得到蓝调暮光。`dust_density` 提高会让地平线偏暖。

**禁止纯色背景。** G-LOOKDEV 会检查 `env_texture` 或 `sky` 至少有一个。

## 二、三点光起步

| 角色 | 类型 | 作用 | 夜景典型值 |
|---|---|---|---|
| 主光 key | SUN 或 AREA | 定方向与明暗 | SUN energy 1.0–1.5，色温 4200–5600K |
| 补光 fill | AREA（大面积） | 定光比、抬暗部 | energy 600–1200，色温 7000–9000K（天光偏冷） |
| 轮廓光 rim | AREA | 分离主体与背景 | energy 1500–2500，色温 4000–4500K |

```json
{"id":"key","type":"SUN","energy":1.1,"temperature":5200,
 "loc":[-40,-60,45],"target":[0,-60,10],"angle_deg":1.2}
```

- `target` 给了就自动瞄准（`-Z` 轴指向目标），不用手算欧拉角。
- `temperature` 直接写 K，构建器用 `kelvin_to_rgb()` 转线性 RGB。
- SUN 的 `angle_deg` 控制软阴影边缘（太阳真实约 0.53°）。
- AREA 的 `size` / `size_y` 越大阴影越软。

## 三、光比与亮度下限（写死，不靠感觉）

- **光比**：主光 / 补光能量比，夜景建议 **2.5:1 – 3.5:1**。G-LOOKDEV 卡 1.5–8。
- **暗部下限**：建筑暗部约 0.15（AgX 后的相对亮度）。
- **人物亮度必须 ≥ 建筑暗部 × 2.2**，即 ≥0.33，否则观众「看不见人」。

人物提亮的两条路，都要用：
1. 材质侧：衣物 `base_color` 提亮、给一点 `emission_strength` 0.3–0.9 兜底。
2. 灯光侧：加一盏**只照人群的正面补光**（AREA，色温 4200–4500K，
   放在相机同侧、俯角 20–30°），能量按人物距离调。

## 四、实用光源必须真发光也真照明

路灯、窗光、招牌不能只给自发光材质 —— 那样它亮但周围不亮，画面假。

`prims.street_lamp()` 已经自动配一盏 POINT 灯（`energy` 参数可调）。
自建时记得同样处理：自发光材质 + 真实 Light 对象。

## 五、色彩管理

```json
{"view_transform":"AgX","look":"AgX - Medium High Contrast","exposure":0.35,"gamma":1.0}
```

- **AgX** 是 4.x 默认，高光滚降比 Filmic 干净，霓虹与窗光不容易炸成白团。
- `exposure` 是 stops，±0.3 就有明显差别，先小步调。
- `look` 名字随版本变化，构建器做了 try/except 回退，不会因此崩。

## 六、大气与体积

```json
"fx-spec": {"atmosphere":{"enabled":true,"density":0.0035,"color":"#7f95b8","anisotropy":0.35}}
```

World Volume Principled。density 过大会让整幅画发灰并大幅拖慢渲染，
城市夜景 0.002–0.006 起步。**这也是置景八层里 L6 的落地方式。**

## 七、验收清单

- [ ] World 有 HDRI 或程序天空，strength > 0
- [ ] 灯 ≥3 盏，含 AREA 或 SUN
- [ ] 主补光比写死且在 1.5–8
- [ ] 人物亮度下限写死并有对应补光
- [ ] 实用光源配真实 Light
- [ ] 色彩管理 AgX / Filmic，非 Standard
- [ ] 大气 density 有依据