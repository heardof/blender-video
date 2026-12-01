# 置景施工规范

归属：`set-dresser`

## 一、八层分解（一层不能空）

| 层 | 集合名 | 内容 | 落地方式 |
|---|---|---|---|
| L0 | `L0_terrain` | 地形、地面、水面、道路 | terrain / water / road / plane |
| L1 | `L1_hero` | 英雄主体（塔、产品、主角） | kit 或 T1 资产 |
| L2 | `L2_mid` | 中景建筑与体量 | building |
| L3 | `L3_far` | 远景天际线、远山、远景群像 | 低模 + scatter |
| L4 | `L4_props` | 道具：路灯、栏板、长椅、标识 | kit + scatter |
| L5 | `L5_life` | **生活痕迹**：垃圾、水渍、磨损、临时物 | scatter |
| L6 | `L6_atmos` | 大气：体积雾、尘埃、光晕 | `fx-spec.atmosphere` |
| L7 | `L7_scale_ref` | 比例参照：人、车（让观众知道多大） | 人形资产 + scatter |

**L5 是超写实的分水岭** —— 真实世界没有一尘不染的物体。
L6 可以由 `fx-spec` 的 atmosphere 承担，G-SCENE 认这种落地方式。

## 二、每元素 12 字段

```json
{"id":"east_tower","name":"东塔","layer":"L2","source":"kit","kind":"building",
 "loc":[-26,-100,0],"rot":[0,0,0],"scale":[1,1,1],"size":[11,11,53],
 "facade_material":"facade_a","shell_material":"concrete",
 "ground":"sit","ground_z":0,"lod":"mid","in_out":[0,299],
 "params":{"floors":110,"bays":14,"podium":true,"crown":true}}
```

核心字段（G-SCENE 会卡）：`id / name / layer / source / loc / size / material / ground`。
材质可由 `facade_material` / `shell_material` / `leaf_material` / `emit_material` 承担；
资产类元素的尺寸由 `target_height` 决定，可不写 `size`。

## 三、禁止占位词

**「等 / 其他 / 若干 / 一些 / TODO / 待定」一律不许出现。** 数量必须写死。
G-SCENE 会全文扫描 `scene-manifest.json`。

## 四、★ 镜头走廊（camera_corridor）

```json
"camera_corridor": [[-7, 7, -10, 20]]
```

矩形 `[x0, x1, y0, y1]`，散布时禁放。
**镜头推进路径前方必须留空**，否则一棵树或一个人贴到镜头前就挡掉三分之一画面。

单个 scatter 也可以用 `avoid` 覆盖全局走廊。
G-SCENE 检查走廊是否定义，G-FRAME 检查实际有没有近距大物体挡在画面中心。

## 五、接地

| 模式 | 行为 | 用在 |
|---|---|---|
| `sit` | 底面贴 `ground_z` | 绝大多数物体 |
| `embed` | 下沉高度的 5% | 石头、灌木，避免「浮空感」 |
| `float` | 不动 | 水面、地面本身、天空元素 |

构建器统一执行 `core.ground_object()`，G-SCENE 用真实 bbox 复核（容差 0.35m）。
**散布原型被隐藏后不参与求值，接地检查会跳过它们**，这是正确行为。

## 六、密度与留白

- 留白率 ≥0.25，防「玩偶堆」。
- 近景群像 `min_dist` 1.0–1.3m（人挤人但不穿模）。
- 中景 0.8–1.0m，远景可更密。
- 树木 `min_dist` ≥6m，且必须避开镜头走廊。

## 七、验收清单

- [ ] 八层齐全（L6 可由 atmosphere 承担）
- [ ] 每元素核心字段齐全
- [ ] 零占位词，数量写死
- [ ] 有 camera_corridor
- [ ] 真实集合非空
- [ ] sit 元素真实接地
- [ ] 落地率 ≥90%（G-ELEM-LAND）