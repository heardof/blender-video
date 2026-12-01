# -*- coding: utf-8 -*-
"""my-blender-video · bpy 建模工具箱

在 Blender 内部运行（blender -b -P）。所有函数必须确定性：
同一份 spec + 同一个 seed → 逐字节相同的场景。
"""
from . import core, materials, world_light, camera, prims, compositor, assets  # noqa

__all__ = ["core", "materials", "world_light", "camera", "prims", "compositor", "assets"]