# 设计 ↔ 代码沟通协议（视效项目经理 visual-pm）

**原则：设计与代码之间只有一条沟通通道——视效项目经理。所有跨域沟通必须翻译并落盘，口头传话不算数。**

## 一、为什么需要这个岗位

| 没有 PM 时 | 有 PM 后 |
|---|---|
| 设计师说「塔要更通透」，TD 不知道改哪个参数 | PM 翻译成：opacity 0.78→0.55、emissiveIntensity 0.32→0.14、环带 torus 半径 0.014→0.018 |
| TD 说「面数超预算」，设计师不知道损失什么 | PM 翻译成：广州塔分段 11→9，观感损失=塔身曲线略硬，需设计师确认 |
| 设计师直接改代码 / TD 擅自改设计 | 双向禁止；修改必须经交接单/台账流转 |
| 实现偏差到成片才发现 | 第5步差异台账逐项仲裁，G-HANDOFF 闸门卡死 |

## 二、交接单 handoff-spec.json（第3步末产出）

visual-pm 读取 style-bible / storyboard / animation-spec / camera-plan / engine-spec，
把每个分镜元素翻译成工程参数：

```json
{
  "elements": [
    {
      "scene": "skyline",
      "mesh": "广州塔",
      "design_intent": "细腰扭转、彩色光环、通透格构感",
      "geometry": "cylinder-segments(11)",
      "position": [2.15, -0.05, -0.9],
      "size": [0.6, 4.0, 0.6],
      "color": "#B9CFDF",
      "material": { "metalness": 0.92, "roughness": 0.22, "opacity": 0.55 },
      "emissive": { "palette": ["#FF5F8D", "#2DD4FF", "#FFB020", "#7C5CFF"], "intensity": 0.14 },
      "easing": "easeInOutCubic",
      "duration_s": 7.6,
      "focus_line": 2,
      "camera": { "move": "orbit-fly", "from": [-2.6, 1.9, 9.2], "to": [1.2, 2.4, 8.0] }
    }
  ]
}
```

**TD 只认交接单**：交接单没写的参数，TD 可按引擎规范自定；交接单写了的，偏离必须走台账。

## 三、差异台账 design-code-diff.json（第5步产出，第7步复核）

visual-pm 对照交接单与实际 scenes.mjs / 渲染抽帧：

```json
{
  "diffs": [
    {
      "element": "广州塔",
      "status": "deviation",
      "detail": "实现 opacity=0.78，交接单 0.55",
      "options": ["改代码回归设计", "改设计接受实现"],
      "ruling": "改代码：通透感是本场核心设计意图",
      "escalated": false
    },
    {
      "element": "数据粒子",
      "status": "missing",
      "detail": "交接单 30 个粒子，实现 0 个",
      "options": ["补实现", "删除该元素并更新分镜"],
      "ruling": "补实现",
      "escalated": false
    }
  ],
  "verdict": "PASS 当且仅当无未仲裁偏差"
}
```

仲裁规则：
1. 工程参数偏差 → PM 直接仲裁（默认回归设计，除非有性能/可行性理由）。
2. 创意级冲突（改设计意图本身）→ 升级 director，PM 只记录不拍板。
3. 合规/闸门问题 → 升级 chief-inspector。
4. **G-HANDOFF**：CI 第5步签字前必须核对台账 verdict=PASS。

## 四、双向翻译纪律

- 设计师 → TD：修改意见先给 PM，PM 转成工程参数追加进交接单（版本号+1），TD 按新版执行。
- TD → 设计师：实现困难先给 PM，PM 转成「哪个元素、什么观感损失、替代方案」回设计师。
- 每次交接落盘 JSON；team-reports 里引用交接单版本号，杜绝「我以为你说的是」。

## 五、分权边界

| 角色 | 权力 | 禁止 |
|---|---|---|
| visual-pm | 翻译、对齐、工程级仲裁 | 创意判断、闸门签字 |
| director | 创意一票否决 | 改工程参数细节 |
| chief-inspector | 闸门签字/否决 | 创意偏好 |
| TD | 工程实现自定权（交接单未覆盖处） | 擅改交接单已定参数 |

## 附录：仿真/事件数据接入（sim 数据 → 视觉动画）

外部仿真器、事件流或数据日志先统一转成 `src/sim-events.json`：

```json
{
  "source": "仿真器名称/版本",
  "time_unit": "s",
  "events": [
    { "t": 0.0, "scene": "berth", "event": "vessel_arrive", "value": 3, "label": "3 艘船到港" },
    { "t": 4.2, "scene": "berth", "event": "berth_alloc", "value": 1, "label": "泊位分配" }
  ]
}
```

流转：info-designer 把事件映射为节拍行（无口播模式）或口播句（口播模式）+ 图表/3D 元素规格
→ visual-pm 写进交接单 → TD 实现「事件驱动揭示」（G-CLOCK：事件索引=ctx.step，禁止句内进度驱动）。
时间轴由事件真实时间戳重建（05-plan 的 ffprobe 原则同样适用：禁止魔法留白）。