# 资产源（已实测）

归属：`asset-scout` / `texture-hdri-scout`

Blender 能直接吃 `.blend / .glb / .gltf / .fbx / .obj / .usd / .usdc / .usda / .stl`，
比 WebGL 时代宽得多。`.blend` 原生最佳（材质节点、修改器、动画全保留）。

## 一、可用源（实测可下载）

| 源 | 直链模式 | 许可 | 备注 |
|---|---|---|---|
| **Poly Haven** | `https://api.polyhaven.com/assets?t=models` 列清单 | CC0 | 522 个真实扫描模型 + HDRI + PBR |
| **Khronos glTF 样例** | `https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/<Name>/glTF-Binary/<Name>.glb` | 各异，逐个看 | 影视级 PBR 参考 |
| **three.js 官方模型** | `https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/models/gltf/<file>` | MIT/各异 | `Xbot.glb` `Soldier.glb` `Michelle.glb` `LittlestTokyo.glb` |
| **ambientCG** | PBR 三件套 | CC0 | 地面/墙面/金属 |

**Poly Haven 下载必须带 UA**，否则 403：

```bash
curl -sL -A "Mozilla/5.0" -e "https://polyhaven.com/" -o model.glb "<直链>"
```

## 二、人形资产实测数据

| 文件 | 字节 | 三角面 | 动画 | 用途 |
|---|---|---|---|---|
| `Xbot.glb` | 2,930,032 | 49,112 | agree/headShake/idle/run/sad_pose/sneak_pose/walk | 主用，机器人外观 |
| `Soldier.glb` | 2,160,468 | 11,376 | Idle/Run/TPose/Walk | 辅助，科幻兵 |
| `Michelle.glb` | 3,276,888 | 28,106 | **仅 SambaDance/TPose** | **不可用于步行，弃用** |

## 三、★ GLB 陷阱（必读）

### 辅助网格

`Soldier.glb` 内含一个 42 顶点、半径 1 米的 `Icosphere`（无骨骼）。
按导入顺序取第一个网格会把真人合并进这颗球，归一化后画面里只剩球。

**只合并有 Armature 修改器的部件**，其余隐藏。
`kit/assets.join_meshes()` 已实现这条规则。搜寻专家交付时要在 `model-review.json`
的 `helper_meshes` 字段标注出来。

### 单位与朝向

glTF 常以厘米建模并带 0.01 缩放。导入后必须按真实高度归一：
人 1.74m、车 1.5m、树 6m。`kit/assets.normalize()` 负责。

### 群像散布

带 Armature 修改器的网格直接 copy，所有副本共用同一副骨架，
渲染时全部塌回原点。**散布原型必须先 `bake_static()` 烘姿态。**

## 四、已验证做不通的源（别重复试）

`api.github.com` 403 限流 / `3d-api.si.edu` 503 / `api.objaverse.allenai.org` 000 /
`files.rcsb.org` 503 / Europeana 401 需 key / `openheritage3d.org` 走 Google Drive /
`kartta.hel.fi` 503 / `3d.bk.tudelft.nl` 503 / `commons.wikimedia.org/w/api.php` 503 /
Quixel 403 / Sketchfab 需登录 token / Renderpeople 与 3dscanstore 需注册。

**诚实结论：GitHub 上不存在「真实扫描城市地标 + 真人」的现成 GLB 库。**
城市地标要么自建（按真实结构），要么去需要注册的站点人工下载。

## 五、许可红线

- CC0 → 直接用
- CC-BY → 署名进 `credits.json`
- NC / ND → **拒收**

每个资产必须实测下载成功并记录字节数、面数、动画清单，禁止只给链接。