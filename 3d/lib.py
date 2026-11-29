"""xiaozhi 机器狗 · Blender 建模工具（各零件模块共用）

在 Blender 里这样加载：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import params, lib; importlib.reload(params); importlib.reload(lib)

约定：
- 1 BU = 1 mm。所有尺寸、坐标都是世界坐标 mm。
- 每个零件模块只在自己的 collection 里建东西、删东西，绝不清空整个场景。
- 3D 打印件命名 "PRINT_xxx"，元器件占位命名 "ELEC_xxx"，切割用的临时体放 "_TMP"。
"""
import math

import bpy
import bmesh
from mathutils import Matrix, Vector

import params as P


# ------------------------------------------------------------------ 场景和集合
def setup_scene():
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 0.001
    s.unit_settings.length_unit = "MILLIMETERS"
    return s


def collection(name, clear=True, parent=None):
    """取得（或新建）集合；clear=True 时先删掉里面的物体。"""
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    if clear:
        for ob in list(col.all_objects):
            delete(ob)
    return col


def delete(ob):
    data = ob.data if ob.type == "MESH" else None
    bpy.data.objects.remove(ob, do_unlink=True)
    if data is not None and data.users == 0:
        bpy.data.meshes.remove(data)


def _link(ob, col):
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


# ------------------------------------------------------------------ 材质
def material(key_or_name, rgba=None):
    """material("shell") 用 params.COLORS 里的颜色；也可以 material("名字", (r,g,b,a))。"""
    if rgba is None:
        rgba = P.COLORS[key_or_name]
    name = "M_" + key_or_name
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = rgba
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.5
    mat.diffuse_color = rgba
    return mat


def paint(ob, key_or_name, rgba=None):
    mat = material(key_or_name, rgba)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


# ------------------------------------------------------------------ 基本形体
def _mesh_obj(name, bm, col):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    return _link(ob, col)


def box(name, size, center=(0, 0, 0), col=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    return _mesh_obj(name, bm, col)


def box_minmax(name, mn, mx, col=None):
    size = [b - a for a, b in zip(mn, mx)]
    center = [(a + b) / 2 for a, b in zip(mn, mx)]
    return box(name, size, center, col)


def cyl(name, d, h, center=(0, 0, 0), axis="Z", segs=48, col=None):
    """圆柱：center 是圆柱中心；axis 取 'X' / 'Y' / 'Z' 或一个方向向量。"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=d / 2, radius2=d / 2, depth=h)
    ob = _mesh_obj(name, bm, col)
    _orient(ob, axis, center)
    return ob


def cone(name, d0, d1, h, center=(0, 0, 0), axis="Z", segs=48, col=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=d0 / 2, radius2=d1 / 2, depth=h)
    ob = _mesh_obj(name, bm, col)
    _orient(ob, axis, center)
    return ob


def _orient(ob, axis, center):
    v = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}.get(axis) if isinstance(axis, str) else Vector(axis).normalized()
    rot = Vector((0, 0, 1)).rotation_difference(v).to_matrix().to_4x4()
    ob.data.transform(rot)
    ob.data.transform(Matrix.Translation(Vector(center)))


def rounded_rect_prism(name, size, center=(0, 0, 0), r_xy=0.0, r_edge=0.0, segs=8, col=None):
    """俯视圆角的长方体（竖直棱圆角 r_xy），r_edge>0 时再给上下边缘倒圆。"""
    sx, sy, sz = size
    r = min(r_xy, sx / 2 - 0.01, sy / 2 - 0.01)
    pts = []
    if r <= 0:
        pts = [(-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)]
    else:
        corners = [(sx / 2 - r, -sy / 2 + r, -90), (sx / 2 - r, sy / 2 - r, 0),
                   (-sx / 2 + r, sy / 2 - r, 90), (-sx / 2 + r, -sy / 2 + r, 180)]
        for cx, cy, a0 in corners:
            for i in range(segs + 1):
                a = math.radians(a0 + 90 * i / segs)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    bm = bmesh.new()
    bottom = [bm.verts.new((x, y, -sz / 2)) for x, y in pts]
    face = bm.faces.new(bottom)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    top_verts = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, sz)), verts=top_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    ob = _mesh_obj(name, bm, col)
    if r_edge > 0:
        mod = ob.modifiers.new("edge_round", "BEVEL")
        mod.width = r_edge
        mod.segments = 4
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(50)
        apply_modifiers(ob)
    return ob


# ------------------------------------------------------------------ 布尔和修改器
def _enum_ids(prop_owner, prop):
    return [i.identifier for i in prop_owner.bl_rna.properties[prop].enum_items]


def _pick(ids, *prefs):
    for p in prefs:
        if p in ids:
            return p
    return ids[0]


def apply_modifiers(ob):
    """把所有修改器的结果烘进网格（不依赖 bpy.ops 和上下文）。"""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = ob.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def tmp_collection():
    col = bpy.data.collections.get("_TMP")
    if col is None:
        col = bpy.data.collections.new("_TMP")
        bpy.context.scene.collection.children.link(col)
    col.hide_render = True
    return col


def boolean(target, cutters, op="DIFFERENCE", keep=False):
    """target 减去 / 并上 / 交上 cutters（一个物体或列表）。默认用完删掉 cutters。"""
    if not isinstance(cutters, (list, tuple)):
        cutters = [cutters]
    cutters = [c for c in cutters if c is not None]
    if not cutters:
        return target
    solver_ids = _enum_ids(bpy.types.BooleanModifier, "solver")
    op_ids = _enum_ids(bpy.types.BooleanModifier, "operation")
    operand_ids = _enum_ids(bpy.types.BooleanModifier, "operand_type")
    tmp = bpy.data.collections.new("_BOOL_OPERANDS")
    bpy.context.scene.collection.children.link(tmp)
    for c in cutters:
        tmp.objects.link(c)
    mod = target.modifiers.new("bool", "BOOLEAN")
    mod.solver = _pick(solver_ids, "EXACT", "MANIFOLD")
    mod.operation = _pick(op_ids, op)
    if len(cutters) > 1 and "COLLECTION" in operand_ids:
        mod.operand_type = "COLLECTION"
        mod.collection = tmp
    else:
        mod.object = cutters[0]
    apply_modifiers(target)
    for c in cutters:
        tmp.objects.unlink(c)
    bpy.data.collections.remove(tmp)
    if not keep:
        for c in cutters:
            delete(c)
    return target


def union(target, others):
    return boolean(target, others, op="UNION")


def join(objs, name=None):
    """把多个网格物体合成一个（保持世界坐标）。"""
    objs = [o for o in objs if o is not None]
    base = objs[0]
    bm = bmesh.new()
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name or base.name)
    bm.to_mesh(me)
    bm.free()
    mats = list(base.data.materials)
    col = base.users_collection[0] if base.users_collection else None
    for o in objs:
        delete(o)
    ob = bpy.data.objects.new(name or "joined", me)
    for m in mats:
        ob.data.materials.append(m)
    return _link(ob, col)


def smooth(ob, angle_deg=35):
    """按角度平滑着色（只影响显示）。"""
    for p in ob.data.polygons:
        p.use_smooth = True
    if hasattr(ob.data, "set_sharp_from_angle"):
        ob.data.set_sharp_from_angle(angle=math.radians(angle_deg))
    return ob


# ------------------------------------------------------------------ 舵机
def servo_matrix(origin, z_axis, x_axis):
    """舵机本地坐标 → 世界坐标的 4x4 矩阵（见 params.SERVO 的约定）。"""
    z = Vector(z_axis).normalized()
    x = Vector(x_axis).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def servo_point(matrix, local):
    """舵机本地坐标里的点 → 世界坐标。"""
    return matrix @ Vector(local)


def mg90s(name, matrix, col=None, horn=True, horn_angle_deg=0.0):
    """MG90S 占位模型（壳体 + 安装耳 + 凸台 + 花键 + 单臂舵盘），按 matrix 摆到世界里。
    horn_angle_deg：舵盘臂绕输出轴的角度，0° 指向本地 +X。"""
    S = P.SERVO
    parts = []
    bx = (S["body_x1"] - S["body_x0"])
    parts.append(box(name + "_body", (bx, S["body_w"], S["body_h"]),
                     ((S["body_x0"] + S["body_x1"]) / 2, 0, S["body_h"] / 2), col))
    tx = S["tab_x1"] - S["tab_x0"]
    tab = box(name + "_tab", (tx, S["body_w"], S["tab_z1"] - S["tab_z0"]),
              ((S["tab_x0"] + S["tab_x1"]) / 2, 0, (S["tab_z0"] + S["tab_z1"]) / 2), col)
    holes = [cyl("h", S["tab_hole_d"], 10, (hx, 0, (S["tab_z0"] + S["tab_z1"]) / 2), "Z", 16, col) for hx in S["tab_hole_x"]]
    boolean(tab, holes)
    parts.append(tab)
    parts.append(cyl(name + "_boss", S["boss_d"], S["boss_z1"] - S["body_h"], (0, 0, (S["body_h"] + S["boss_z1"]) / 2), "Z", 32, col))
    parts.append(cyl(name + "_spline", S["spline_d"], S["spline_z1"] - S["boss_z1"], (0, 0, (S["boss_z1"] + S["spline_z1"]) / 2), "Z", 16, col))
    ob = join(parts, name)
    ob.matrix_world = matrix
    paint(ob, "servo")
    result = [ob]
    if horn:
        h = horn_mesh(name + "_horn", col)
        h.matrix_world = matrix @ Matrix.Rotation(math.radians(horn_angle_deg), 4, "Z")
        paint(h, (0.95, 0.95, 0.95, 1.0)) if False else paint(h, "horn_white", (0.95, 0.95, 0.95, 1.0))
        result.append(h)
    return result


def horn_mesh(name, col=None):
    """单臂舵盘（本地坐标：以输出轴为原点，臂指向 +X，占 horn_z0..horn_z1）。"""
    S = P.SERVO
    hub = cyl(name + "_hub", S["horn_hub_d"], S["horn_z1"] - S["horn_z0"], (0, 0, (S["horn_z0"] + S["horn_z1"]) / 2), "Z", 24, col)
    L, w0, w1, t = S["horn_arm_len"], S["horn_arm_w0"], S["horn_arm_w1"], S["horn_arm_t"]
    z0 = S["horn_z1"] - t
    bm = bmesh.new()
    pts = [(0, -w0 / 2), (L, -w1 / 2), (L, w1 / 2), (0, w0 / 2)]
    vs = [bm.verts.new((x, y, z0)) for x, y in pts]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=Vector((0, 0, t)), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    arm = _mesh_obj(name + "_arm", bm, col)
    tip = cyl(name + "_tip", w1, t, (L, 0, z0 + t / 2), "Z", 16, col)
    return join([hub, arm, tip], name)


# ------------------------------------------------------------------ 检查
def bbox_world(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def overlaps(a, b, tol=0.0):
    """用 BVH 判断两个网格物体是否真的相交（不只是包围盒）。"""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    ta = BVHTree.FromObject(a, dg, deform=True)
    tb = BVHTree.FromObject(b, dg, deform=True)
    # FromObject 用的是物体本地坐标，需要换到世界坐标
    ma, mb = a.matrix_world, b.matrix_world
    bm_a = bmesh.new(); bm_a.from_mesh(a.data); bm_a.transform(ma)
    bm_b = bmesh.new(); bm_b.from_mesh(b.data); bm_b.transform(mb)
    ta = BVHTree.FromBMesh(bm_a, epsilon=tol)
    tb = BVHTree.FromBMesh(bm_b, epsilon=tol)
    hit = bool(ta.overlap(tb))
    bm_a.free(); bm_b.free()
    return hit


def report(objs):
    lines = []
    for o in objs:
        mn, mx = bbox_world(o)
        d = mx - mn
        lines.append(f"{o.name}: size {d.x:.1f}x{d.y:.1f}x{d.z:.1f}  min ({mn.x:.1f},{mn.y:.1f},{mn.z:.1f})  max ({mx.x:.1f},{mx.y:.1f},{mx.z:.1f})")
    return "\n".join(lines)
