# 合成与色彩管理

归属：`compositor`

## 一、栈顺序（不可乱）

```
RenderLayers → Glare(Bloom) → LensDistortion → ColorBalance → Vignette → Grain → Composite
```

**景深与运动模糊不在这里** —— 它们由 Cycles 物理产生（相机 f-stop / 快门）。
这是与 Three.js 后处理栈最大的区别：那边要用 BokehPass 假装景深，参数一猛就把细格构糊掉。

```json
{"nodes":[
  {"type":"GLARE","mode":"FOG_GLOW","quality":"HIGH","threshold":0.9,"size":7,"mix":-0.78},
  {"type":"LENS_DISTORTION","distort":0.004,"dispersion":0.0035},
  {"type":"VIGNETTE","width":0.9,"height":0.9,"softness":200,"strength":0.3},
  {"type":"GRAIN","strength":0.03}]}
```

构建器按 `ORDER` 自动排序，写乱顺序也会被纠正。

## 二、辉光阈值：别把结构糊掉

`threshold` 是**辉光起作用的亮度下限**。

- 0.5–0.6：整面幕墙都超过阈值 → 全糊成光斑 → **楼「看不出结构」**。
- **0.85–0.95：只有真正的高光（灯头、亮窗）起辉光**，结构保留。

`mix = -0.78` 表示偏向原图（-1 = 完全原图，0 = 各半，+1 = 完全辉光）。
`size` 7–8 是辉光扩散尺度。

## 三、Blender 4.5 接口坑（已在代码里处理）

| 节点 | 坑 | 正确写法 |
|---|---|---|
| LensDistortion | 没有 `Distort` 输入 | `inputs["Distortion"]`；Fit/Jitter 也变成输入 |
| MixRGB（合成） | 两个颜色输入**同名 `Image`** | 按索引 `inputs[1]` / `inputs[2]` |
| ColorBalance | Lift/Gamma/Gain 各有两套同名插槽 | LGG 模式按索引 2 / 4 / 6 |
| Blur | `size_x/size_y` 可能失效 | 回退 `inputs["Size"]` 向量 |
| EllipseMask | `width/height` 属性可能失效 | 回退 `inputs["Size"]` |

`kit/compositor.py` 的 `_set_in()` 做「按名 → 按索引 → 按属性」三级回退，
不会因为版本改名就崩。

## 四、暗角与颗粒

- **暗角**：椭圆遮罩 → 模糊 → MULTIPLY 混合。`strength` 0.25–0.4，过大会像隧道。
- **颗粒**：固定 Noise 纹理 + OVERLAY 混合，`strength` 0.02–0.04。
  **必须确定性** —— 逐帧随机种子会让颗粒像脏点在跳，触发 G-MOTION 闪烁失败。

## 五、色彩管理

在 `light-plan.json` 里设，不在合成里：

```json
{"view_transform":"AgX","look":"AgX - Medium High Contrast","exposure":0.35}
```

AgX 的高光滚降比 Filmic 干净，霓虹与窗光不容易炸成白团。
冷调调色时要留**中间调保护窗**，否则人物被压成剪影 —— 这是「人看不见」的另一个根因。

## 六、验收清单

- [ ] 栈顺序正确
- [ ] Glare 阈值 ≥0.85，结构没被糊掉
- [ ] 颗粒确定性（固定纹理，非逐帧随机）
- [ ] 暗角 strength ≤0.4
- [ ] 色彩管理 AgX / Filmic
- [ ] 冷调没有把人物压成剪影