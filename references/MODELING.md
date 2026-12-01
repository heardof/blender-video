# 建模：C1–C8 全类目与构件库

归属：`modeler` / `gn-artist`

## 一、决策顺序（不许跳步）

1. **先找现成 T1 资产**（`asset-scout`，见 ASSET-SOURCES.md）。
2. 找不到 → 用构件库 `kit` 自建，**必须按真实结构推算尺寸**。
3. 数学曲面 / 数据图表 / 抽象图形 → 才允许纯程序化 `primitive` / 几何节点。

每个元素在 `scene-manifest` 里写 `source`：`asset` / `kit` / `primitive` / `proto`。

## 二、类目矩阵

| 类目 | 内容 | 首选路径 |
|---|---|---|
| C1 | 自然环境·地形植被 | Poly Haven 扫描资产；自建用 `terrain` / `tree` |
| C2 | 载具·工业·设备 | Khronos / three.js 官方 GLB；自建按真实轮距轴距 |
| C3 | 道具·静物 | Poly Haven props / furniture |
| C4 | 生物·奇幻生物 | 带 Walk/Idle 的 GLB；远景才用低模 |
| C5 | 科学可视化 | 真实结构数据；图表用几何节点 |
| C6 | 抽象视觉艺术 | 程序化正当用途，必须确定性 |
| C7 | 人物 | **必须有脸有衣有骨骼**，禁止胶囊+球 |
| C8 | 建筑地标 | 现成扫描优先；自建用 `building` / `lattice_tower` |

## 三、构件库（`scripts/bpy/kit/prims.py`）

### `building` —— 写字楼

```json
{"source":"kit","kind":"building","size":[11,11,53],"loc":[-26,-100,0],
 "facade_material":"facade_a","shell_material":"concrete","ground":"sit",
 "params":{"floors":110,"bays":14,"podium":true,"crown":true,"setback":0.12}}
```

强制结构（这是「像没完工」的解药）：
- **裙楼** `H×0.18`，上限 5.2 m —— 体量接地
- **主体** 幕墙按 `floors × bays` 生成窗格
- **冠** ≤1.9 m + **屋顶设备层** —— 顶部非平切
- **竖挺** 按开间给真实几何凸起（开间 ≤40 时生成）
- `setback` 上段收分，避免一根直筒到顶

层数与开间怎么定：**层高 4.0 m、开间 3.6 m** 推算，不写死假数字。
53 m 楼 → 约 13 层？不对——53 m 是场景尺度，真实 530 m 塔楼按 1:10 缩比时，
`floors` 要写真实的 110 层，让窗格密度读起来对。**层数写真实值，尺寸写场景值。**

### `lattice_tower` —— 双向斜柱格构塔

```json
{"source":"kit","kind":"lattice_tower","loc":[0,-95,0],"material":"tower_steel",
 "params":{"height":60,"r_base":8.6,"r_waist":3.95,"r_top":6.6,
           "columns":32,"twist_deg":135,"tube_r":0.16}}
```

曲线 + bevel 生成真实杆件，加 11 道环梁。
`radius_at(u)` 双曲线收腰：底 → 腰（u=0.62）→ 顶。

### `water` —— 水面

```json
{"source":"kit","kind":"water","size":[220,70,1],"loc":[0,-45,-0.55],
 "material":"river","ground":"float","params":{"waves":true,"scale":6.0}}
```

细分 + 噪波位移给微起伏。**反射由 Cycles 物理产生，不要做镜像几何。**
材质给 `IOR 1.333`、`roughness 0.05`、`transmission 0.3`。

### 其余构件

| kind | 关键 params | 说明 |
|---|---|---|
| `terrain` | `size, relief, seed` | 细分 + 云层噪波位移 |
| `road` | `length, width` | 带厚度的路面 |
| `railing` | `length, height, posts` | 栏板 + 立柱，合并成一个对象 |
| `street_lamp` | `height, energy` | 灯杆 + 灯臂 + 灯头，**自带真实 POINT 光源** |
| `tree` | `height, seed` | 树干 + 4 团树冠，随机变异确定性 |

## 四、散布（群像 / 植被 / 道具）

```json
"scatters":[{"id":"crowd_near","layer":"L7","proto":"person","count":16,
             "area":[[-18,18],[-16,-5]],"min_dist":1.1,"scale_jitter":0.06,
             "avoid":[[-4,4,4,20]]}]
```

- 用**真实副本共享网格**，不用粒子系统（粒子 seek 不一定确定）。
- `min_dist` 防重叠，`scale_jitter` 防克隆人。
- **`avoid` 或全局 `camera_corridor` 必须给**：镜头推进路径前方不许摆树或人。
  上一代项目就是一棵树贴到镜头前挡掉三分之一画面。
- 原型必须已烘姿态（见 MIGRATION-FROM-THREE.md 第 3 条）。

## 五、面数与 LOD

- 英雄主体：不设上限，但要进 `render-budget` 的总量核算。
- 中景：单体 ≤5 万面。
- 远景群像：共享网格，总量按 `count × tris` 算，不按个数卡。
- 总面数闸门：≤120 万（G-REAL）。超了先减远景，不许减英雄主体。

## 六、UV

程序化构件必须有 UV，否则贴图落不了地。
- 一般构件：`prims.uv_project(ob, "SMART")`
- **幕墙立面：必须再调 `prims.facade_uv(ob)` 逐面归一到 0–1**，
  否则 `fract(uv × cols)` 重复上万次，走样成一片纯色。