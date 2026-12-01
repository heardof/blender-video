# 参与贡献

## 铁律：内容只有一个源

- 专家团的内容源是 `scripts/make_team.py`。**改它，然后重跑生成器**，不要手改 `config/production-team.json`。
  手改会在下一次生成时被覆盖，而且两份内容会悄悄分叉。
- 名册由 `python3 scripts/16-team-dispatch.py roster <project> --out <path>` 生成，该命令自己写文件。
  **不要用 `>` 重定向接它的输出**，否则首行提示语会混进 Markdown。

## 改脚本前

1. 假设你说的「Blender 支持」是错的。所有 bpy API 都要在 `blender -b <file> -P <script> -- <args>` 下实跑验证，
   参数一致放在 `--` 之后。
2. 闸门只能读 `src/scene-graph.json`。任何从源码正则推断场景状态的写法都是上一代架构的遗留，不接受。
3. 新增或修改构件后，跑一次 `inspect_scene.py` 刷新场景图，再看 `19-asset-realism.py` 的面数。水面与群像是两个
   默认会把预算吃光的地方，改完顺手确认。
4. 一次改动一次重建，不要攒；攒着的改动出了问题无法二分定位。

## 提交

- 提交信息写「为什么」，不是「做了什么」。
- 真跑过的验证结果写进提交说明（帧数、单帧耗时、哪几道闸门过没过）。
- 不要提交 `.blend`、成片、渲染帧、`out/` 目录，`.gitignore` 已经拦住了。

## 遇到没记录过的坑

补进 `references/MIGRATION-FROM-THREE.md`，写清「症状 → 根因 → 解法 → 判据」。
这份文档是踩坑账本，不写下来就等着下一个人再踩一遍。
