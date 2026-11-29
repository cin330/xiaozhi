"""xiaozhi 机器狗 · 预览出图（Workbench，自动取景）

用法（Blender 里，先建好模型）：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import render_preview as R; importlib.reload(R)
    paths = R.render()                                   # 默认 7 张，输出到 3d/preview/
    R.render(views=("iso", "interior"), size=(1600, 1200))
    R.render(views=("iso",), collections=["PART_腿", "ELEC_元器件"], prefix="legs_")
后台运行：blender -b --factory-startup --python render_preview.py（先 build_all() 再 render()）

render(out_dir=3d/preview, views=DEFAULT_VIEWS, size=(1000, 750), collections=None, prefix="", floor=False)
  - views：VIEWS 里的键，或中文别名（外观/正面/左侧/俯视/内部/爆炸/底座）。
  - collections：只拍这些集合里的物体；None = 所有 PART_* 和 ELEC_* 集合，但不含 PART_底座
    （“dock” 视图固定只拍 PART_底座）。floor=True 时透视图加一块地面接阴影。
  - 返回 PNG 路径列表。渲染完恢复场景：隐藏状态、位置、材质槽、引擎和着色设置、相机、世界背景。

视图：
  iso 斜 45° 外观（透视）、front 正面 / left 左侧 / top 俯视（正交三视图）、
  interior 内部（上盖隐藏，机身和头部外壳半透明，元器件看得见）、
  exploded 爆炸图（上盖上移、头部上移、腿向外移，只在渲染时临时移动）、dock 星火底座。
"""
import math
import os
import re
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

OUT_DIR = os.path.join(ROOT, "preview")

# ================================================================== 可调常数
BG_COLOR = (0.78, 0.78, 0.78)               # 背景浅灰（Workbench 用世界颜色当背景）
FLOOR_RGBA = (1.0, 1.0, 1.0, 1.0)          # 地面（只在透视图里加，用来接阴影；斜看时被打光压暗成浅灰）
GHOST_RGBA = (0.80, 0.86, 0.95, 0.18)       # 内部视图里外壳的半透明颜色
INTERIOR_HIDE = [r"上盖", r"顶盖"]           # 内部视图里直接隐藏的打印件（按名字正则）
GHOST_COLLECTIONS = ("PART_机身", "PART_头部")   # 内部视图里这些集合的 PRINT_ 变半透明
EXPLODE = dict(cover=45.0, head=80.0, legs=30.0)  # 爆炸图位移（mm）：上盖上移、头部上移、腿向外
DEFAULT_COLLECTION_PREFIXES = ("PART_", "ELEC_")   # collections=None 时拍这些前缀的集合
EXCLUDE_DEFAULT = ("PART_底座",)            # 默认不拍（底座放在狗右边 150mm，单独一张）
LENS = 50.0
MARGIN = 1.08                               # 取景留白

VIEWS = {
    "iso": dict(label="斜45°外观", dir=(-1.0, -1.25, 0.95), ortho=False),
    "front": dict(label="正面", dir=(0.0, -1.0, 0.0), ortho=True),
    "left": dict(label="左侧", dir=(-1.0, 0.0, 0.0), ortho=True),
    "top": dict(label="俯视", dir=(0.0, 0.0, 1.0), ortho=True),
    "interior": dict(label="内部（上盖隐藏、外壳半透明）", dir=(-0.8, -1.0, 1.5), ortho=False, mode="interior"),
    "exploded": dict(label="爆炸图", dir=(-1.0, -1.25, 0.8), ortho=False, mode="explode"),
    "dock": dict(label="星火底座", dir=(1.0, -1.2, 1.2), ortho=False, collections=("PART_底座",)),
}
DEFAULT_VIEWS = ("iso", "front", "left", "top", "interior", "exploded", "dock")
ALIASES = {"外观": "iso", "斜45": "iso", "正面": "front", "左侧": "left", "俯视": "top",
           "内部": "interior", "透视": "interior", "爆炸": "exploded", "爆炸图": "exploded", "底座": "dock"}
TMP = "_TMP_preview"


# ================================================================== 撤销记录
class _Undo:
    """记下改过的属性和要做的恢复动作，restore() 倒序恢复。"""

    def __init__(self):
        self.items = []

    @staticmethod
    def _snap(v):
        if hasattr(v, "copy"):
            return v.copy()
        if isinstance(v, (str, bytes, int, float, bool)) or v is None:
            return v
        try:
            return tuple(v)
        except TypeError:
            return v

    def set(self, owner, attr, value):
        self.items.append((owner, attr, self._snap(getattr(owner, attr))))
        setattr(owner, attr, value)

    def call(self, fn):
        self.items.append(fn)

    def restore(self):
        for it in reversed(self.items):
            try:
                if callable(it):
                    it()
                else:
                    owner, attr, val = it
                    setattr(owner, attr, val)
            except Exception as e:  # noqa: BLE001
                print(f"[preview] 恢复失败：{e}")
        self.items.clear()


def _enum_ids(owner, prop):
    return [i.identifier for i in owner.bl_rna.properties[prop].enum_items]


def _try_set(undo, owner, attr, *values):
    """依次尝试几个值（枚举值在不同版本可能不同），成功一个就停。"""
    if not hasattr(owner, attr):
        return False
    for v in values:
        try:
            undo.set(owner, attr, v)
            return True
        except (TypeError, ValueError, AttributeError):
            undo.items.pop()
    return False


# ================================================================== 场景设置
def _set_engine(sc, undo):
    old = sc.render.engine
    try:
        sc.render.engine = "BLENDER_WORKBENCH"
    except TypeError as e:          # 枚举列表会写在错误信息里
        ids = re.findall(r"'([A-Z0-9_]+)'", str(e))
        eng = next((i for i in ids if "WORKBENCH" in i), None)
        if eng is None:
            raise RuntimeError(f"找不到 Workbench 引擎：{e}") from e
        sc.render.engine = eng
    undo.items.append((sc.render, "engine", old))


def _setup_render(sc, size, undo):
    _set_engine(sc, undo)
    r = sc.render
    undo.set(r, "resolution_x", int(size[0]))
    undo.set(r, "resolution_y", int(size[1]))
    undo.set(r, "resolution_percentage", 100)
    undo.set(r, "film_transparent", False)
    undo.set(r, "filepath", r.filepath)
    im = r.image_settings
    if hasattr(im, "media_type"):
        _try_set(undo, im, "media_type", "IMAGE")
    _try_set(undo, im, "file_format", "PNG")
    _try_set(undo, im, "color_mode", "RGB")
    _try_set(undo, sc.view_settings, "view_transform", "Standard")
    _try_set(undo, sc.view_settings, "look", "None")
    disp = sc.display
    aa = _enum_ids(disp, "render_aa")
    _try_set(undo, disp, "render_aa", *[a for a in ("16", "11", "8", "FXAA") if a in aa])
    undo.set(disp, "light_direction", (-0.45, -0.35, 0.82))
    undo.set(disp, "shadow_shift", 0.1)
    sh = disp.shading
    _try_set(undo, sh, "light", "STUDIO")
    undo.set(sh, "color_type", _pick(_enum_ids(sh, "color_type"), "MATERIAL"))
    undo.set(sh, "show_object_outline", True)
    undo.set(sh, "object_outline_color", (0.0, 0.0, 0.0))
    undo.set(sh, "show_cavity", True)
    _try_set(undo, sh, "cavity_type", "BOTH", "WORLD")
    for attr, v in (("cavity_ridge_factor", 1.0), ("cavity_valley_factor", 1.0),
                    ("curvature_ridge_factor", 1.0), ("curvature_valley_factor", 1.0)):
        if hasattr(sh, attr):
            undo.set(sh, attr, v)
    undo.set(sh, "show_shadows", True)
    undo.set(sh, "shadow_intensity", 0.35)
    undo.set(sh, "show_xray", False)
    undo.set(sh, "show_backface_culling", False)
    undo.set(sh, "show_specular_highlight", True)
    # 背景：世界颜色
    if sc.world is None:
        w = bpy.data.worlds.new(TMP + "_world")
        undo.set(sc, "world", w)
        undo.call(lambda w=w: bpy.data.worlds.remove(w) if w.users == 0 else None)
    undo.set(sc.world, "color", BG_COLOR)


def _pick(ids, *prefs):
    for p in prefs:
        if p in ids:
            return p
    return ids[0]


def _ghost_material(undo):
    m = bpy.data.materials.new(TMP + "_ghost")
    m.diffuse_color = GHOST_RGBA
    if hasattr(m, "surface_render_method"):
        ids = _enum_ids(m, "surface_render_method")
        m.surface_render_method = _pick(ids, "BLENDED", "DITHERED")
    if hasattr(m, "blend_method"):          # 旧版本
        try:
            m.blend_method = "BLEND"
        except (TypeError, ValueError):
            pass
    if hasattr(m, "use_backface_culling"):
        m.use_backface_culling = False
    undo.call(lambda m=m: bpy.data.materials.remove(m))
    return m


def _floor_material(undo):
    m = bpy.data.materials.new(TMP + "_floor")
    m.diffuse_color = FLOOR_RGBA
    undo.call(lambda m=m: bpy.data.materials.remove(m))
    return m


# ================================================================== 物体选择
def _hidden_collections(view_layer):
    """渲染时看不见的集合（自己或上级 hide_render，或在视图层里被排除）。"""
    hidden = set()

    def walk(lc, parent_hidden):
        h = parent_hidden or lc.exclude or lc.collection.hide_render
        if h:
            hidden.add(lc.collection)
        for ch in lc.children:
            walk(ch, h)
    for ch in view_layer.layer_collection.children:
        walk(ch, False)
    return hidden


def _renderable(ob, hidden_cols):
    if ob.hide_render or ob.name.startswith(TMP):
        return False
    return any(c not in hidden_cols for c in ob.users_collection)


def _default_collections(sc):
    """项目集合（PART_* / ELEC_*），去掉 EXCLUDE_DEFAULT；默认场景的 Collection（方块、灯）不拍。"""
    out = []
    for c in sc.collection.children_recursive:
        if c.name.startswith(DEFAULT_COLLECTION_PREFIXES) and c.name not in EXCLUDE_DEFAULT:
            out.append(c.name)
    return out


def _objects_in(cols):
    out = set()
    for n in cols:
        c = bpy.data.collections.get(n)
        if c is not None:
            out |= set(c.all_objects)
    return out


def _desc_of(name):
    ob = bpy.data.objects.get(name)
    return set(ob.children_recursive) if ob is not None else set()


# ================================================================== 模式：内部 / 爆炸
def _apply_interior(shown, undo, ghost):
    hidden, ghosted = [], []
    shells = _desc_of("NECK_PAN") | _objects_in(GHOST_COLLECTIONS)
    for ob in shown:
        if ob.type != "MESH" or not ob.name.startswith("PRINT_"):
            continue
        if any(re.search(p, ob.name) for p in INTERIOR_HIDE):
            undo.set(ob, "hide_render", True)
            hidden.append(ob.name)
            continue
        if ob in shells:
            if not ob.material_slots:
                undo.set(ob, "hide_render", True)
                hidden.append(ob.name)
                continue
            for slot in ob.material_slots:
                old_link = slot.link
                slot.link = "OBJECT"
                old_mat = slot.material
                slot.material = ghost

                def restore(slot=slot, old_link=old_link, old_mat=old_mat):
                    slot.link = "OBJECT"
                    slot.material = old_mat
                    slot.link = old_link
                undo.call(restore)
            ghosted.append(ob.name)
    return hidden, ghosted


def _move(ob, d, undo):
    undo.set(ob, "matrix_world", Matrix.Translation(Vector(d)) @ ob.matrix_world)


def _apply_explode(shown, undo):
    moved = []
    bpy.context.view_layer.update()
    # 上盖
    for ob in shown:
        if ob.type == "MESH" and ob.name.startswith("PRINT_") and ob.parent is None and \
                any(re.search(p, ob.name) for p in INTERIOR_HIDE):
            _move(ob, (0, 0, EXPLODE["cover"]), undo)
            moved.append(ob.name)
    # 头部：整棵 NECK_PAN 上移；没有 NECK_PAN 时移 PART_头部 里没有父物体的物体
    pan = bpy.data.objects.get("NECK_PAN")
    if pan is not None:
        _move(pan, (0, 0, EXPLODE["head"]), undo)
        moved.append(pan.name)
    else:
        col = bpy.data.collections.get("PART_头部")
        if col is not None:
            for ob in col.all_objects:
                if ob.parent is None:
                    _move(ob, (0, 0, EXPLODE["head"]), undo)
                    moved.append(ob.name)
    # 腿：HIP_ 空物体沿 X 向外
    for ob in bpy.data.objects:
        if ob.name.startswith("HIP_") and ob.name in bpy.context.scene.objects:
            s = 1.0 if ob.matrix_world.translation.x >= 0 else -1.0
            _move(ob, (s * EXPLODE["legs"], 0, 0), undo)
            moved.append(ob.name)
    bpy.context.view_layer.update()
    return moved


# ================================================================== 取景
def _bbox_points(objs):
    pts = []
    for ob in objs:
        if ob.type in ("EMPTY", "CAMERA", "LIGHT"):
            continue
        mw = ob.matrix_world
        pts += [mw @ Vector(c) for c in ob.bound_box]
    return pts


def _cam_rotation(d):
    if abs(d.z) > 0.999:      # 俯视/仰视：+Y 朝上
        return Quaternion() if d.z > 0 else Quaternion((0, 1, 0, 0))
    return d.to_track_quat("Z", "Y")


def _frame(cam, pts, spec, size):
    d = Vector(spec["dir"]).normalized()
    q = _cam_rotation(d)
    R = q.to_matrix()
    right, up = R.col[0], R.col[1]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (mn + mx) / 2
    xs = [(p - c).dot(right) for p in pts]
    ys = [(p - c).dot(up) for p in pts]
    c = c + right * (max(xs) + min(xs)) / 2 + up * (max(ys) + min(ys)) / 2
    W, H = size
    cd = cam.data
    cd.clip_start, cd.clip_end = 1.0, 5000.0
    cd.sensor_fit = "AUTO"
    extent = (mx - mn).length
    if spec.get("ortho"):
        cd.type = "ORTHO"
        w = (max(xs) - min(xs)) * MARGIN
        h = (max(ys) - min(ys)) * MARGIN
        cd.ortho_scale = max(w, h * W / H) if W >= H else max(h, w * H / W)
        cam.location = c + d * (extent + 200.0)
    else:
        cd.type = "PERSP"
        cd.lens = LENS
        t = (cd.sensor_width / 2) / LENS
        tan_h, tan_v = (t, t * H / W) if W >= H else (t * W / H, t)
        dist = 0.0
        for p in pts:
            r = p - c
            x, y, z = r.dot(right), r.dot(up), r.dot(d)
            dist = max(dist, abs(x) * MARGIN / tan_h + z, abs(y) * MARGIN / tan_v + z)
        cam.location = c + d * dist
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = q
    return mn, mx


def _add_floor(mn, mx, mat, undo):
    me = bpy.data.meshes.new(TMP + "_floor")
    s = max(mx.x - mn.x, mx.y - mn.y, mx.z - mn.z) * 20 + 2000
    cx, cy, z = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2, min(mn.z, 0.0) - 0.05
    me.from_pydata([(cx - s, cy - s, z), (cx + s, cy - s, z), (cx + s, cy + s, z), (cx - s, cy + s, z)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    ob = bpy.data.objects.new(TMP + "_floor", me)
    bpy.context.scene.collection.objects.link(ob)

    def rm(ob=ob, me=me):
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)
    undo.call(rm)
    return ob


# ================================================================== 主函数
def render(out_dir=OUT_DIR, views=DEFAULT_VIEWS, size=(1000, 750), collections=None, prefix="", floor=False, verbose=True):
    """按视图逐张渲染 PNG，返回路径列表。场景在结束时恢复原样。"""
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    os.makedirs(out_dir, exist_ok=True)
    g = _Undo()                       # 整个渲染过程的改动
    paths = []
    try:
        _setup_render(sc, size, g)
        cam_data = bpy.data.cameras.new(TMP + "_cam")
        cam = bpy.data.objects.new(TMP + "_cam", cam_data)
        sc.collection.objects.link(cam)

        def rm_cam(cam=cam, cam_data=cam_data):
            bpy.data.objects.remove(cam, do_unlink=True)
            bpy.data.cameras.remove(cam_data)
        g.call(rm_cam)
        g.set(sc, "camera", cam)
        ghost = _ghost_material(g)
        floor_mat = _floor_material(g)
        vl.update()

        for v in views:
            key = ALIASES.get(v, v)
            spec = VIEWS.get(key)
            if spec is None:
                print(f"[preview] 不认识的视图 {v!r}，可用：{', '.join(VIEWS)}")
                continue
            u = _Undo()               # 这张图的临时改动
            try:
                hidden_cols = _hidden_collections(vl)
                cols = spec.get("collections") or collections or _default_collections(sc)
                wanted = _objects_in(cols)
                shown = [o for o in sc.objects if o in wanted and _renderable(o, hidden_cols)]
                shown_set = set(shown)
                for ob in sc.objects:
                    if ob is not cam and ob not in shown_set and not ob.hide_render:
                        u.set(ob, "hide_render", True)
                note = ""
                mode = spec.get("mode")
                if mode == "interior":
                    hid, gh = _apply_interior(shown, u, ghost)
                    note = f"隐藏 {hid or '无'}，半透明 {len(gh)} 个"
                elif mode == "explode":
                    moved = _apply_explode(shown, u)
                    note = f"移动 {moved}"
                vl.update()
                pts = _bbox_points([o for o in shown if not o.hide_render])
                if not pts:
                    print(f"[preview] 视图 {key}：没有可拍的物体，跳过")
                    continue
                mn, mx = _frame(cam, pts, spec, size)
                if floor and not spec.get("ortho"):
                    _add_floor(mn, mx, floor_mat, u)
                vl.update()
                path = os.path.join(out_dir, f"{prefix}{key}.png")
                sc.render.filepath = path
                bpy.ops.render.render(write_still=True)
                paths.append(path)
                if verbose:
                    print(f"[preview] {spec['label']}：{path}" + (f"（{note}）" if note else ""))
            finally:
                u.restore()
                vl.update()
    finally:
        g.restore()
        vl.update()
    if verbose:
        print(f"[preview] 共 {len(paths)} 张，输出目录 {out_dir}")
    return paths


if __name__ == "__main__":
    # 后台 --factory-startup 时场景里没有模型，先 build_all()；已经打开了建好的 .blend 就直接拍
    if not any(o.name.startswith(("PRINT_", "ELEC_")) for o in bpy.data.objects):
        import importlib
        import build_robot as _B
        importlib.reload(_B)
        _B.build_all()
    render()
