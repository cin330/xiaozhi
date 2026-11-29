"""xiaozhi 机器狗 · 总装脚本

在 Blender 里运行（或通过 MCP 执行）：
    import sys; sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import importlib, build_robot as B; importlib.reload(B)
    B.build_all(); B.run_check(); B.export_stl(); B.save_blend()
在 Blender 的文本编辑器里直接运行这个文件时，会自动执行 build_all()。

做的事：
1. 重新加载 params / lib / 各零件模块，依次 build()。
2. 运行干涉检查 check.check()。
3. 可选：把所有 PRINT_ 零件导出成 STL（3d/stl/），保存 .blend。
"""
import importlib
import os
import sys

import bpy

ROOT = r"C:\Users\mytu\Desktop\xiaozhi\3d"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import params  # noqa: E402
import lib  # noqa: E402

importlib.reload(params)
importlib.reload(lib)

PART_MODULES = ["parts.body", "parts.head", "parts.legs", "parts.dock", "parts.electronics"]


def build_all():
    lib.setup_scene()
    built = {}
    for name in PART_MODULES:
        try:
            mod = importlib.import_module(name)
            importlib.reload(mod)
            built[name] = mod.build()
            print(f"[ok] {name}: {len(built[name] or [])} objects")
        except Exception as e:  # 某个模块出错不影响其他模块
            import traceback
            print(f"[失败] {name}: {e}")
            traceback.print_exc()
    # 参考 STL 默认隐藏
    ref = bpy.data.collections.get("REF_机器狗参考")
    if ref is not None:
        ref.hide_viewport = True
        ref.hide_render = True
    return built


def run_check():
    import check
    importlib.reload(check)
    return check.check(verbose=True)


def export_stl(out_dir=os.path.join(ROOT, "stl")):
    """每个 PRINT_ 物体单独导出一个 STL（单位 mm，按建模姿态，打印朝向在切片软件里调）。"""
    os.makedirs(out_dir, exist_ok=True)
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("PRINT_") and o.visible_get()]
    view_layer = bpy.context.view_layer
    done = []
    for o in objs:
        for s in bpy.context.selected_objects:
            s.select_set(False)
        o.select_set(True)
        view_layer.objects.active = o
        path = os.path.join(out_dir, o.name[len("PRINT_"):] + ".stl")
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                              global_scale=1.0, use_scene_unit=False, apply_modifiers=True)
        done.append(path)
    for s in bpy.context.selected_objects:
        s.select_set(False)
    print(f"导出 {len(done)} 个 STL 到 {out_dir}")
    return done


def save_blend(path=os.path.join(os.path.dirname(ROOT), "3d", "xiaozhi_robot.blend")):
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    print("已保存", path)
    return path


if __name__ == "__main__":
    BUILT = build_all()
