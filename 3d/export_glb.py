"""xiaozhi 机器狗 · 导出 GLB + 元数据，给 3d/viewer/index.html（three.js 网页查看器）用

用法
  普通 Blender 窗口（模型已经建好，只导出当前场景）：
      import sys; sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
      import importlib, export_glb; importlib.reload(export_glb); export_glb.export()
  后台模式（先 build_robot.build_all() 再导出）：
      & "E:\\blender\\blender.exe" -b --factory-startup --python "C:\\Users\\mytu\\Desktop\\xiaozhi\\3d\\export_glb.py"

产物（默认写到 3d/viewer/）
  robot.glb          网格 + 空物体层级（关节节点保留原名）、材质基础色、已应用修改器、Y-up
  robot_meta.json    关节表、物体分组、整机尺寸、各物体包围盒、单位和轴变换说明

导出前做的事（导出后全部恢复原状，不改场景）
  1. 关节（HIP_xx、NECK_PAN、HEAD_TILT）旋转先归零，GLB 里存的是静止站立姿态。
  2. 舵盘挂到对应关节下（保持世界变换）：S1→HIP_左前、S2→HIP_右前、S3→HIP_左后、S4→HIP_右后、
     S5 舵盘→NECK_PAN（存在时）；S6 舵盘只在它没有父物体时挂到 HEAD_TILT。
  3. 跳过名字或所在集合以 "_"（_TMP 等）、"REF_" 开头的物体和隐藏的物体；关节空物体总是导出。

坐标（已在 Blender 5.0 实测验证，见 robot_meta.json 的 units / axes）
  glTF(x, y, z) = Blender(x, z, -y)；机器狗在 glTF 里朝 +Z，左侧是 +X，上是 +Y。
  导出器不换算场景单位（unit scale 0.001），GLB 里 1 个单位 = 1 BU = 1 mm。
"""
import datetime
import json
import math
import os
import struct
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ""
ROOT = _HERE if os.path.isfile(os.path.join(_HERE, "params.py")) else r"C:\Users\mytu\Desktop\xiaozhi\3d"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

DEFAULT_OUT = os.path.join(ROOT, "viewer")
GLB_NAME = "robot.glb"
META_NAME = "robot_meta.json"
# claude.ai artifact 不托管 .glb 文件，所以再写一份 base64 包在 JSON 里的副本，网页优先读它
GLB_JSON_NAME = "robot_glb.json"

try:
    import params as P
    _LEG, _PAN, _TILT = P.LEG_SWING_DEG, P.HEAD_PAN_RANGE_DEG, P.HEAD_TILT_RANGE_DEG
except Exception:  # params 缺失时用方案值
    P = None
    _LEG, _PAN, _TILT = 35, 60, 25

# 关节：(节点名, 网页里的 id, 中文名, 驱动的 Blender 本地轴, 最小角, 最大角, 正方向含义)
JOINTS = [
    ("HIP_左前", "lf", "左前腿", "X", -_LEG, _LEG, "正值脚往后摆"),
    ("HIP_右前", "rf", "右前腿", "X", -_LEG, _LEG, "正值脚往后摆"),
    ("HIP_左后", "lr", "左后腿", "X", -_LEG, _LEG, "正值脚往后摆"),
    ("HIP_右后", "rr", "右后腿", "X", -_LEG, _LEG, "正值脚往后摆"),
    ("NECK_PAN", "pan", "头左右", "Z", -_PAN, _PAN, "正值头转向机器狗左侧（+X）"),
    ("HEAD_TILT", "tilt", "头上下", "X", -_TILT, _TILT, "正值低头"),
]
JOINT_NAMES = [j[0] for j in JOINTS]
LEG_JOINTS = JOINT_NAMES[:4]

# 舵盘 → 关节。force=True 表示不管原来挂在哪都改挂；False 表示只在它没有父物体时才挂。
HORN_PARENTS = [
    ("ELEC_S1_", "HIP_左前", True),
    ("ELEC_S2_", "HIP_右前", True),
    ("ELEC_S3_", "HIP_左后", True),
    ("ELEC_S4_", "HIP_右后", True),
    ("ELEC_S5_", "NECK_PAN", True),
    ("ELEC_S6_", "HEAD_TILT", False),
]

GROUPS = ["机身外壳", "头部", "腿", "元器件", "底座", "其他"]
# 头部打印件里名字含这些字的当作“外壳”，网页里“外壳半透明”会让它们变透明
HEAD_SHELL_KEYS = ("壳", "盖", "罩", "面", "框", "脸", "SHELL", "COVER")
LID_KEYS = ("上盖", "顶盖", "LID")

# Blender(Z-up) → glTF(Y-up)：glTF(x, y, z) = Blender(x, z, -y)
B2G = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])
_AXIS_B = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}


def b2g(v):
    return [float(v[0]) + 0.0, float(v[2]) + 0.0, -float(v[1]) + 0.0]   # +0.0 去掉 -0.0


def _r(x, nd=2):
    return [round(float(a), nd) + 0.0 for a in x]


# ------------------------------------------------------------------ 选哪些物体
def _temp_name(name):
    return name.startswith("_") or name.startswith("REF_")


def _is_temp(ob):
    if _temp_name(ob.name):
        return True
    return any(_temp_name(c.name) for c in ob.users_collection)


def _is_hidden(ob):
    try:
        vis = ob.visible_get()
    except Exception:
        vis = not (ob.hide_get() or ob.hide_viewport)
    return (not vis) or ob.hide_render


def collect():
    """要导出的物体：网格/空物体，非临时、非隐藏；关节空物体总是导出。"""
    vl = bpy.context.view_layer
    out = []
    for ob in vl.objects:
        if ob.type not in {"MESH", "EMPTY", "CURVE", "FONT"}:
            continue
        if ob.name in JOINT_NAMES:
            out.append(ob)
            continue
        if _is_temp(ob) or _is_hidden(ob):
            continue
        out.append(ob)
    return out


# ------------------------------------------------------------------ 分组
def _ancestors(ob):
    p = ob.parent
    while p is not None:
        yield p
        p = p.parent


def classify(ob):
    """分组：机身外壳 / 头部 / 腿 / 元器件 / 底座 / 其他。先看底座和 ELEC_，再看挂在哪个关节下，
    再看所在集合名，最后看物体名。"""
    name = ob.name
    cols = " ".join(c.name for c in ob.users_collection)
    up = (name + " " + cols).upper()
    if "底座" in name or "底座" in cols or "星火" in name or "DOCK" in up:
        return "底座"
    if name.startswith("ELEC_"):
        return "元器件"
    anc = [a.name for a in _ancestors(ob)]
    if name in ("NECK_PAN", "HEAD_TILT") or "NECK_PAN" in anc or "HEAD_TILT" in anc:
        return "头部"
    if name.startswith("HIP_") or any(a.startswith("HIP_") for a in anc):
        return "腿"
    if "腿" in cols:
        return "腿"
    if "头" in cols or "HEAD" in cols.upper():
        return "头部"
    if "机身" in cols or "BODY" in cols.upper():
        return "机身外壳"
    if "腿" in name or "脚垫" in name:
        return "腿"
    if any(k in name for k in ("头", "脸", "颈", "脖")) or name.upper().startswith(("NECK", "HEAD")):
        return "头部"
    if name.startswith("PRINT_") or "机身" in name:
        return "机身外壳"
    return "其他"


def is_shell(ob, group):
    if ob.type != "MESH" or not ob.name.startswith("PRINT_"):
        return False
    if group == "机身外壳":
        return True
    if group == "头部":
        up = ob.name.upper()
        return any(k in up for k in HEAD_SHELL_KEYS)
    return False


def explode_role(ob, group, exported):
    """爆炸视图里怎么动：lid 上盖上移，head 头部上移，leg 腿往外。只标最上层的那个物体。"""
    if ob.name in LEG_JOINTS:
        return "leg"
    if group == "机身外壳" and any(k in ob.name.upper() for k in LID_KEYS):
        return "lid"
    if ob.name.startswith("ELEC_S5_") and not ob.name.endswith("_horn"):
        return "lid"                       # 头部左右舵机吊装在上盖下面，跟上盖一起走
    if group == "头部":
        par = ob.parent
        while par is not None and par not in exported:
            par = par.parent
        if par is None or classify(par) != "头部":
            return "head"
    return None


# ------------------------------------------------------------------ 几何
def _verts_world(ob, dg):
    """物体（含修改器）的顶点世界坐标，N×3，单位 mm（Blender 坐标）。"""
    if ob.type != "MESH":
        return np.zeros((0, 3))
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        n = len(me.vertices)
        if n == 0:
            return np.zeros((0, 3))
        co = np.empty(n * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(np.float64)
        m = np.array(ob.matrix_world)
        return co @ m[:3, :3].T + m[:3, 3]
    finally:
        ev.to_mesh_clear()


def _hull2d(pts):
    """单调链凸包，返回 (下链, 上链)，各自按 y 从小到大。"""
    pts = sorted(set((round(p[0], 2), round(p[1], 2)) for p in pts))
    if len(pts) <= 2:
        return pts, pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower, list(reversed(upper))


def _yz_candidates(yz, step=0.5):
    """按 y 分箱，每箱只留 z 最小和最大的点，凸包误差 < step。"""
    if len(yz) == 0:
        return []
    b = np.round(yz[:, 0] / step).astype(np.int64)
    order = np.lexsort((yz[:, 1], b))
    bs, ys, zs = b[order], yz[order, 0], yz[order, 1]
    _, first = np.unique(bs, return_index=True)
    last = np.r_[first[1:] - 1, len(bs) - 1]
    idx = np.unique(np.r_[first, last])
    return np.c_[ys[idx], zs[idx]].tolist()


# ------------------------------------------------------------------ 导出前的临时调整（导出后恢复）
def _zero_joints():
    saved = []
    for name in JOINT_NAMES:
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        saved.append((ob, ob.rotation_mode, ob.rotation_euler.copy(), ob.rotation_quaternion.copy(),
                      ob.rotation_axis_angle[:]))
        if ob.rotation_mode == "QUATERNION":
            ob.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        elif ob.rotation_mode == "AXIS_ANGLE":
            ob.rotation_axis_angle = (0.0, 0.0, 1.0, 0.0)
        else:
            ob.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    return saved


def _restore_joints(saved):
    for ob, mode, eul, quat, aa in saved:
        ob.rotation_mode = mode
        ob.rotation_euler = eul
        ob.rotation_quaternion = quat
        ob.rotation_axis_angle = aa
    bpy.context.view_layer.update()


def _attach_horns():
    """舵盘挂到关节下，保持世界变换。返回恢复用的记录。"""
    saved = []
    for ob in list(bpy.data.objects):
        if not ob.name.endswith("_horn"):
            continue
        for prefix, joint_name, force in HORN_PARENTS:
            if not ob.name.startswith(prefix):
                continue
            joint = bpy.data.objects.get(joint_name)
            if joint is None or ob.parent == joint:
                break
            if ob.parent is not None and not force:
                break
            saved.append((ob, ob.parent, ob.parent_type, ob.matrix_parent_inverse.copy(), ob.matrix_basis.copy()))
            mw = ob.matrix_world.copy()
            ob.parent = joint
            ob.matrix_parent_inverse = joint.matrix_world.inverted()
            ob.matrix_basis = Matrix.Identity(4)
            bpy.context.view_layer.update()
            if (ob.matrix_world.translation - mw.translation).length > 1e-4:   # 保险：直接还原世界矩阵
                ob.matrix_world = mw
            print(f"[export_glb] 舵盘 {ob.name} → {joint_name}")
            break
    bpy.context.view_layer.update()
    return saved


def _restore_horns(saved):
    for ob, parent, ptype, pinv, basis in reversed(saved):
        ob.parent = parent
        ob.parent_type = ptype
        ob.matrix_parent_inverse = pinv
        ob.matrix_basis = basis
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ glTF 导出
def _gltf_kwargs(path):
    props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    want = dict(
        filepath=path,
        check_existing=False,
        export_format="GLB",
        use_selection=True,
        export_apply=True,               # 应用修改器
        export_yup=True,                 # Y-up
        export_materials="EXPORT",       # 材质基础色
        export_normals=True,
        export_texcoords=False,
        export_tangents=False,
        export_attributes=False,
        export_extras=False,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_hierarchy_flatten_objs=False,
        export_hierarchy_full_collections=False,
        export_draco_mesh_compression_enable=False,
        export_use_gltfpack=False,
        export_image_format="NONE",
    )
    skipped = sorted(k for k in want if k not in props)
    if skipped:
        print("[export_glb] 这个 Blender 版本没有这些导出参数，已跳过：", ", ".join(skipped))
    return {k: v for k, v in want.items() if k in props}


def _run_gltf(path, objs):
    vl = bpy.context.view_layer
    prev_sel = [o for o in vl.objects if o.select_get()]
    prev_active = vl.objects.active
    flags = []
    try:
        for o in vl.objects:
            o.select_set(False)
        for o in objs:
            flags.append((o, o.hide_get(), o.hide_viewport, o.hide_select))
            if o.hide_get():
                o.hide_set(False)
            o.hide_viewport = False
            o.hide_select = False
            o.select_set(True)
        if objs:
            vl.objects.active = objs[0]
        kwargs = _gltf_kwargs(path)
        try:
            res = bpy.ops.export_scene.gltf(**kwargs)
        except TypeError as e:            # 某个枚举值不被接受：去掉可选参数再试
            print("[export_glb] 导出参数出错，改用最少参数重试：", e)
            keep = ("filepath", "export_format", "use_selection", "export_apply", "export_yup", "check_existing")
            res = bpy.ops.export_scene.gltf(**{k: v for k, v in kwargs.items() if k in keep})
        if "FINISHED" not in res:
            raise RuntimeError(f"glTF 导出失败：{res}")
    finally:
        for o in vl.objects:
            o.select_set(False)
        for o, hid, hvp, hsel in flags:
            o.hide_viewport = hvp
            o.hide_set(hid)
            o.hide_select = hsel
        for o in prev_sel:
            try:
                o.select_set(True)
            except Exception:
                pass
        vl.objects.active = prev_active


def read_glb_json(path):
    """读 GLB 的 JSON 块（不依赖第三方库）。"""
    with open(path, "rb") as f:
        data = f.read()
    magic, _ver, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError("不是 GLB 文件")
    clen, ctype = struct.unpack_from("<I4s", data, 12)
    if ctype != b"JSON":
        raise ValueError("GLB 第一个块不是 JSON")
    return json.loads(data[20:20 + clen].decode("utf-8")), length


def _gltf_tree(js):
    nodes = js.get("nodes", [])
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    names = [n.get("name", f"node{i}") for i, n in enumerate(nodes)]
    return nodes, names, parent


def _units_mm_per_unit(js, objs):
    """用根节点的平移（或网格包围盒）和 Blender 里的 mm 值对比，算出 GLB 1 个单位是多少 mm。"""
    nodes, names, parent = _gltf_tree(js)
    by_name = {o.name: o for o in objs}
    best = None
    for i, n in enumerate(nodes):
        if i in parent or "translation" not in n or names[i] not in by_name:
            continue
        ob = by_name[names[i]]
        L = ob.matrix_world.translation
        if L.length < 5.0:
            continue
        t = Vector(n["translation"])
        expect = Vector(b2g(L))
        if best is None or L.length > best[0]:
            best = (L.length, expect.length / max(t.length, 1e-9), (expect - t * (expect.length / max(t.length, 1e-9))).length)
    if best is not None:
        return best[1], "根节点平移"
    # 兜底：比较一个网格的 POSITION 包围盒
    acc = js.get("accessors", [])
    for i, n in enumerate(nodes):
        if "mesh" not in n or names[i] not in by_name:
            continue
        prim = js["meshes"][n["mesh"]]["primitives"][0]
        a = acc[prim["attributes"]["POSITION"]]
        ext_g = max(b - c for b, c in zip(a["max"], a["min"]))
        ob = by_name[names[i]]
        ext_b = max(ob.dimensions) / max(max(ob.scale), 1e-9)
        if ext_g > 1e-9 and ext_b > 1e-6:
            return ext_b / ext_g, "网格包围盒"
    return 1.0, "未能验证（默认按 1）"


# ------------------------------------------------------------------ GLB 的 JSON 副本
def write_glb_json(glb_path, out_path):
    """把 GLB 字节 base64 后写成 {"format": "glb-base64", "bytes": N, "data": "..."}。"""
    import base64
    with open(glb_path, "rb") as f:
        raw = f.read()
    with open(out_path, "w", encoding="ascii") as f:
        json.dump({"format": "glb-base64", "bytes": len(raw), "data": base64.b64encode(raw).decode("ascii")}, f)
    return out_path


# ------------------------------------------------------------------ 主函数
def export(out_dir=DEFAULT_OUT, build=False):
    """导出 robot.glb 和 robot_meta.json 到 out_dir，返回 meta 字典。"""
    built = None
    if build:
        import importlib
        import build_robot
        importlib.reload(build_robot)
        built = build_robot.build_all()

    os.makedirs(out_dir, exist_ok=True)
    glb_path = os.path.join(out_dir, GLB_NAME)
    meta_path = os.path.join(out_dir, META_NAME)

    joints_saved = _zero_joints()
    horns_saved = _attach_horns()
    try:
        objs = collect()
        if not any(o.type == "MESH" for o in objs):
            raise RuntimeError("场景里没有可导出的网格。先运行 build_robot.build_all()，或用 export(build=True)。")
        _run_gltf(glb_path, objs)
        meta = _build_meta(objs, glb_path, built)
    finally:
        _restore_horns(horns_saved)
        _restore_joints(joints_saved)

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    write_glb_json(glb_path, os.path.join(out_dir, GLB_JSON_NAME))
    print(f"[export_glb] 已写出 {glb_path}（{os.path.getsize(glb_path) / 1024:.0f} KB，{meta['counts']['nodes']} 个节点）")
    print(f"[export_glb] 已写出 {meta_path}")
    print(f"[export_glb] 已写出 {os.path.join(out_dir, GLB_JSON_NAME)}（base64 副本，给 artifact 发布用）")
    for w in meta["warnings"]:
        print("[export_glb] 注意：", w)
    return meta


def _build_meta(objs, glb_path, built):
    dg = bpy.context.evaluated_depsgraph_get()
    js, glb_len = read_glb_json(glb_path)
    nodes, names, parent = _gltf_tree(js)
    gl_index = {n: i for i, n in enumerate(names)}
    exported = set(objs)
    warnings = []

    mm_per_unit, unit_how = _units_mm_per_unit(js, objs)
    if abs(mm_per_unit - 1.0) > 1e-3:
        warnings.append(f"GLB 单位不是 1 mm：1 单位 = {mm_per_unit:g} mm（网页会按 meta 换算）")

    # --- 物体
    objects = {}
    verts_cache = {}
    for ob in objs:
        g = classify(ob)
        info = {"group": g, "type": ob.type}
        par = ob.parent
        while par is not None and par not in exported:
            par = par.parent
        info["parent"] = par.name if par is not None else None
        if ob.type == "MESH":
            v = _verts_world(ob, dg)
            verts_cache[ob.name] = v
            if len(v):
                mn, mx = v.min(axis=0), v.max(axis=0)
                info["size_mm"] = _r(mx - mn)
                info["center_mm"] = _r((mn + mx) / 2)
                info["min_mm"] = _r(mn)
                info["max_mm"] = _r(mx)
            info["shell"] = is_shell(ob, g)
            mats = [m.name for m in ob.data.materials if m is not None] if ob.data else []
            info["materials"] = mats
        else:
            info["position_mm"] = _r(ob.matrix_world.translation)
        role = explode_role(ob, g, exported)
        if role:
            info["explode"] = role
        info["in_glb"] = ob.name in gl_index
        if not info["in_glb"]:
            warnings.append(f"{ob.name} 没有出现在 GLB 节点里")
        objects[ob.name] = info

    # --- 整机尺寸（排除底座；静止站立姿态）
    robot_v = [verts_cache[n] for n, i in objects.items() if i["group"] != "底座" and n in verts_cache and len(verts_cache[n])]
    if robot_v:
        allv = np.vstack(robot_v)
        rmn, rmx = allv.min(axis=0), allv.max(axis=0)
        robot = {"width_mm": round(float(rmx[0] - rmn[0]), 1), "length_mm": round(float(rmx[1] - rmn[1]), 1),
                 "height_mm": round(float(rmx[2] - rmn[2]), 1), "min_mm": _r(rmn), "max_mm": _r(rmx),
                 "note": "宽=X、长=Y、高=Z（Blender 坐标，mm），排除星火底座，站立姿态"}
    else:
        rmn = rmx = np.zeros(3)
        robot = {"width_mm": 0, "length_mm": 0, "height_mm": 0, "min_mm": [0, 0, 0], "max_mm": [0, 0, 0]}

    # --- 关节
    def descendants(root):
        out = []
        stack = list(root.children)
        while stack:
            c = stack.pop()
            if c in exported:
                out.append(c)
            stack.extend(c.children)
        return out

    joints = []
    for node, jid, label, axis_b, lo, hi, positive in JOINTS:
        ob = bpy.data.objects.get(node)
        present = ob is not None and node in gl_index
        axis_local_g = b2g(_AXIS_B[axis_b])
        j = {"node": node, "id": jid, "label": label, "present": present,
             "axis": axis_local_g, "axis_frame": "glTF 节点本地坐标（Y-up），节点静止旋转为单位阵时等于世界轴",
             "axis_blender": axis_b, "sign": 1, "positive": positive,
             "min_deg": lo, "max_deg": hi}
        if ob is not None:
            mw = ob.matrix_world
            ax_w = (mw.to_3x3() @ Vector(_AXIS_B[axis_b])).normalized()
            j["axis_world_gltf"] = _r(b2g(ax_w), 4)
            j["origin_mm"] = _r(mw.translation)
            j["origin_gltf_mm"] = _r(b2g(mw.translation))
            if node in gl_index:
                gn = nodes[gl_index[node]]
                j["gltf_rest_rotation_xyzw"] = gn.get("rotation", [0, 0, 0, 1])
            if node in LEG_JOINTS:
                vs = [verts_cache.get(c.name) for c in descendants(ob)]
                vs = [v for v in vs if v is not None and len(v)]
                if vs:
                    v = np.vstack(vs) - np.array(mw.translation)
                    lower, upper = _hull2d(_yz_candidates(v[:, 1:3]))
                    hull = lower[:-1] + list(reversed(upper))[:-1] if len(lower) > 2 else lower
                    j["contact_hull_yz_mm"] = [[round(a, 1), round(b, 1)] for a, b in hull]
        else:
            warnings.append(f"关节 {node}（{label}）不存在：网页里这个滑块会禁用")
        joints.append(j)

    # --- 机身贴地轮廓（不跟关节动的部分，排除底座）：侧视 (y, z) 下凸包
    rigid = []
    for name, info in objects.items():
        if info["group"] == "底座" or name not in verts_cache or not len(verts_cache[name]):
            continue
        ob = bpy.data.objects[name]
        if any(a.name in JOINT_NAMES for a in _ancestors(ob)):
            continue
        rigid.append(verts_cache[name])
    body_lower = []
    if rigid:
        v = np.vstack(rigid)
        lower, _ = _hull2d(_yz_candidates(v[:, 1:3]))
        body_lower = [[round(a, 1), round(b, 1)] for a, b in lower]

    # --- GLB 层级检查
    for name, info in objects.items():
        if not info["in_glb"]:
            continue
        gi = gl_index[name]
        gp = names[parent[gi]] if gi in parent else None
        if gp != info["parent"]:
            warnings.append(f"层级不一致：{name} 在 GLB 里的父节点是 {gp}，场景里是 {info['parent']}")

    groups = {g: sorted(n for n, i in objects.items() if i["group"] == g) for g in GROUPS}
    groups = {g: v for g, v in groups.items() if v}
    present = {
        "机身": any(i["group"] == "机身外壳" and i["type"] == "MESH" for i in objects.values()),
        "头部": any(i["group"] == "头部" and i["type"] == "MESH" for i in objects.values()),
        "腿": any(i["group"] == "腿" and i["type"] == "MESH" for i in objects.values()),
        "元器件": any(i["group"] == "元器件" for i in objects.values()),
        "底座": any(i["group"] == "底座" for i in objects.values()),
    }
    for k, v in present.items():
        if not v:
            warnings.append(f"{k}还没有建模，这次导出里没有")

    now = datetime.datetime.now().astimezone()
    return {
        "format": "xiaozhi-robot-meta/1",
        "glb": GLB_NAME,
        "exported_at": now.isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "built_modules": ({k: bool(v) for k, v in built.items()} if isinstance(built, dict) else None),
        "present": present,
        "units": {
            "mm_per_unit": round(mm_per_unit, 6),
            "verified_by": unit_how,
            "note": "Blender 场景 unit scale=0.001（1 BU=1 mm），glTF 导出器不换算场景单位，GLB 里的数值就是 mm。"
                    "网页把模型乘以 mm_per_unit 后按 mm 显示。",
        },
        "axes": {
            "gltf_from_blender": "glTF(x, y, z) = Blender(x, z, -y)",
            "up": "+Y（glTF）= +Z（Blender）",
            "front": "+Z（glTF）= -Y（Blender），机器狗朝前的方向",
            "left": "+X（两边相同），机器狗的左侧",
            "note": "本文件里的 *_mm 坐标和尺寸都是 Blender 坐标（+X 机器狗左侧、+Y 后、+Z 上），*_gltf* 字段是 glTF 坐标。",
        },
        "robot": robot,
        "contact": {
            "body_lower_yz_mm": body_lower,
            "com_y_mm": round(float((rmn[1] + rmx[1]) / 2), 1),
            "note": "网页“贴地”用：机身不随关节动的部分的侧视下凸包，和各腿 contact_hull_yz_mm（相对髋轴）",
        },
        "joints": joints,
        "groups": groups,
        "objects": objects,
        "counts": {"objects": len(objects), "nodes": len(nodes), "meshes": len(js.get("meshes", [])),
                   "materials": len(js.get("materials", [])), "glb_bytes": glb_len},
        "warnings": warnings,
    }


# ------------------------------------------------------------------ 直接运行
def _clear_default_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)


if __name__ == "__main__":
    has_model = any(o.name.startswith("PRINT_") for o in bpy.data.objects)
    if bpy.app.background:
        _clear_default_scene()
        export(build=True)
    else:
        export(build=not has_model)
