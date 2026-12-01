# 特效仿真与缓存

归属：`sim-artist` / `sim-cache`

## 一、铁律：先烘缓存，再渲染

**禁止渲染时现算仿真。** 现算不可 seek、不可复现，
断点续渲时前后帧的物理状态对不上，画面会跳。

```json
{"sims":[{"id":"smoke_plume","type":"smoke","cache_frames":[-10,309],
          "baked":true,"cache_dir":"out/cache/smoke_plume"}]}
```

缓存帧范围 = 全片帧范围 **+ 前后 handles**（各 10 帧起步）。
缺 handles 会让首尾帧的物理状态不自然（烟还没升起来 / 布料还没落定）。

## 二、各类仿真的确定性要点

| 类型 | 工具 | 要点 |
|---|---|---|
| 烟雾火焰 | Mantaflow Gas | 必须 bake data；noise 也要 bake |
| 流体 | Mantaflow Liquid | bake mesh 很慢，先低分辨率试构图 |
| 布料 | Cloth | bake 后固定；碰撞体不能动 |
| 软体 | Soft Body | 同上 |
| 粒子 | Particle System | **散布改用构建器 scatter**；真粒子要 bake |
| 破碎 | Cell Fracture + Rigid Body | bake rigid body world |

## 三、体积雾（L6 大气）

不需要仿真，World Volume Principled 即可：

```json
{"atmosphere":{"enabled":true,"density":0.0035,"color":"#7f95b8","anisotropy":0.35}}
```

- density 0.002–0.006 适合城市夜景；过大会发灰且大幅拖慢渲染。
- anisotropy 0.3 让光有方向性散射，体积光更真实。
- 这是置景八层里 L6 的标准落地方式。

## 四、缓存交付

- 缓存目录随项目走（`out/cache/`），与 `.blend` 一起交付。
- 换机器能直接渲，不需要重新 bake。
- `cache-report.json` 记录每个缓存的帧范围、文件数、字节数、校验结果。

## 五、验收

- [ ] 全部仿真已烘缓存（`baked: true` 且目录里有文件）
- [ ] 帧范围含前后 handles
- [ ] 粒子散布已改用确定性 scatter
- [ ] 每个特效写明叙事目的，没目的的删掉
- [ ] 缓存随项目交付