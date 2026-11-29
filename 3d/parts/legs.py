"""xiaozhi 机器狗 · 四条腿（集合 PART_腿）

每条腿 = 白色腿板（PLA/PETG）+ 黑色脚垫（TPU），用舵机自带的单臂舵盘连接：
- 腿板内侧面开舵盘沉槽（舵盘臂 + 轴套，单边留 0.2 间隙），舵盘整个埋进腿里，
  舵盘顶面（舵机本地 z = horn_z1，世界 |x| = 46.1）就是沉槽底面。
- 槽底中心 M2 过孔，外侧面沉头孔；舵盘臂上两个 Ø1.2 引导孔，用舵机附带的小自攻螺丝
  先把舵盘从内侧拧在腿上，再整体压到花键上，最后从外侧拧中心螺丝。
- 腿板底部开一个盲孔，TPU 脚垫上的凸榫插进去（过盈不大，建议点胶）。
- 打印方向：腿板内侧面（开槽那面）朝下贴床，不用支撑；脚垫底面朝下。

装配骨架：每条腿一个空物体 HIP_左前 等，放在髋轴上；腿板和脚垫都挂在它下面，
转 HIP_xx.rotation_euler.x 就是腿前后摆（正角度脚往 +Y，也就是往后摆）。

运行：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import params, lib; importlib.reload(params); importlib.reload(lib)
    import parts.legs as m; importlib.reload(m); print(lib.report(m.build()))
"""
import math

import bpy
import bmesh
from mathutils import Matrix, Vector

import params as P
import lib

COL_NAME = "PART_腿"

# ------------------------------------------------------------------ 本模块新增常数（待总装合并进 params）
LEG_INNER_X = 43.0                       # 腿板内侧面离中线距离：比机身外壁 |x|=41 多 2.0
LEG_OUTER_X = LEG_INNER_X + P.LEG_T      # 49.0 腿板外侧面
LEG_MID_X = (LEG_INNER_X + LEG_OUTER_X) / 2
LEG_TOP_R = P.LEG_W / 2                  # 7.0 髋部半圆顶
LEG_EDGE_R = 1.5                         # 外侧面四周圆角
LEG_BOTTOM_Z = P.FOOT_PAD_H              # 6.0 腿板下端 = 脚垫上表面
LEG_ARC_SEGS = 16
LEG_ROUND_SEGS = 4

HORN_FACE_X = P.LEG_INNER_FACE_X         # 46.1 舵盘顶面 = 沉槽底面
HORN_POCKET_CLEAR = 0.2                  # 沉槽单边间隙
SCREW_CB_D = 4.4                         # M2 螺丝头沉孔直径
SCREW_CB_DEPTH = 1.6                     # 沉孔深（槽底到沉孔底还剩 1.3）
PILOT_D = 1.2                            # 舵盘臂固定螺丝引导孔
PILOT_R = (8.0, 13.0)                    # 引导孔离轴心距离（假设，按实物舵盘孔位复核）
PILOT_DEPTH = 2.3                        # 从槽底往外打的深度（外侧面还剩 0.6 不打穿）

FOOT_BOTTOM_R = 1.2                      # 脚垫底边圆角
TENON_T, TENON_W, TENON_H = 3.0, 10.0, 4.0   # 脚垫凸榫（X 厚、Y 宽、Z 高）
TENON_CLEAR = 0.1                        # 榫孔单边间隙（TPU 可略紧）

# 腿名: (舵机键, X 符号 s(+1 在 +X / -1 在 -X), 髋轴 Y)。机器狗朝 -Y，左腿在 +X、右腿在 -X。
LEGS = {
    "左前": ("S1_左前腿", +1, P.LEG_Y_FRONT),
    "右前": ("S2_右前腿", -1, P.LEG_Y_FRONT),
    "左后": ("S3_左后腿", +1, P.LEG_Y_REAR),
    "右后": ("S4_右后腿", -1, P.LEG_Y_REAR),
}


# ------------------------------------------------------------------ 小工具
def _skin(name, loops, col):
    """把一串点数相同的闭合截面依次连成封闭网格（首尾封面）。截面必须是凸的。"""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in loop] for loop in loops]
    n = len(loops[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return lib._mesh_obj(name, bm, col)


def nonmanifold(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


def _w(s, t, u, z, y0):
    """腿局部 (t=从内侧面往外的距离, u=Y 偏移, z) → 世界坐标。"""
    return (s * (LEG_INNER_X + t), y0 + u, z)


def _x_span(name, d, s, t0, t1, y, z, segs, col):
    """沿 X 的圆柱，占腿局部 t0..t1。"""
    x0, x1 = s * (LEG_INNER_X + t0), s * (LEG_INNER_X + t1)
    return lib.cyl(name, d, abs(x1 - x0), ((x0 + x1) / 2, y, z), "X", segs, col)


# ------------------------------------------------------------------ 腿板
def _leg_outline(inset, zc):
    """腿板侧面轮廓 (u, z)：下端平、上端半圆（圆心在髋轴）。inset 只往两侧和顶部收。"""
    R = LEG_TOP_R - inset
    pts = [(-R, LEG_BOTTOM_Z), (R, LEG_BOTTOM_Z)]
    for k in range(LEG_ARC_SEGS + 1):
        a = math.pi * k / LEG_ARC_SEGS
        pts.append((R * math.cos(a), zc + R * math.sin(a)))
    return pts


def _leg_plate(name, s, y0, col):
    zc = P.HIP_Z
    T, r = P.LEG_T, LEG_EDGE_R
    layers = [(0.0, 0.0), (T - r, 0.0)]
    for k in range(1, LEG_ROUND_SEGS + 1):
        ph = math.radians(90 * k / LEG_ROUND_SEGS)
        layers.append((T - r + r * math.sin(ph), r * (1 - math.cos(ph))))
    loops = [[_w(s, t, u, z, y0) for u, z in _leg_outline(i, zc)] for t, i in layers]
    leg = _skin(name, loops, col)

    S = P.SERVO
    c = HORN_POCKET_CLEAR
    floor_t = HORN_FACE_X - LEG_INNER_X          # 3.1 槽深
    cutters = []
    # 舵盘沉槽：轴套 + 臂（梯形）+ 臂尖圆
    cutters.append(_x_span("c_hub", S["horn_hub_d"] + 2 * c, s, -1.0, floor_t, y0, zc, 32, col))
    L, w0, w1 = S["horn_arm_len"], S["horn_arm_w0"] / 2 + c, S["horn_arm_w1"] / 2 + c
    trap = [(-w0, zc), (-w1, zc - L), (w1, zc - L), (w0, zc)]
    cutters.append(_skin("c_arm", [[_w(s, t, u, z, y0) for u, z in trap] for t in (-1.0, floor_t)], col))
    cutters.append(_x_span("c_tip", S["horn_arm_w1"] + 2 * c, s, -1.0, floor_t, y0, zc - L, 24, col))
    # 中心 M2 过孔 + 外侧沉孔
    cutters.append(_x_span("c_screw", P.SCREW_M2_CLEAR, s, floor_t - 0.6, T + 1.0, y0, zc, 20, col))
    cutters.append(_x_span("c_cb", SCREW_CB_D, s, T - SCREW_CB_DEPTH, T + 1.0, y0, zc, 24, col))
    # 舵盘臂上的两个引导孔（盲孔）
    for rr in PILOT_R:
        cutters.append(_x_span("c_pilot", PILOT_D, s, floor_t - 0.6, floor_t + PILOT_DEPTH, y0, zc - rr, 12, col))
    # 脚垫凸榫的榫孔
    tc = TENON_CLEAR
    t0, t1 = (T - TENON_T) / 2 - tc, (T + TENON_T) / 2 + tc
    x0, x1 = sorted((s * (LEG_INNER_X + t0), s * (LEG_INNER_X + t1)))
    cutters.append(lib.box_minmax("c_socket", (x0, y0 - TENON_W / 2 - tc, LEG_BOTTOM_Z - 1.0),
                                  (x1, y0 + TENON_W / 2 + tc, LEG_BOTTOM_Z + TENON_H + 0.2), col))
    lib.boolean(leg, cutters)
    return leg


# ------------------------------------------------------------------ 脚垫
def _foot_section(d):
    """脚垫水平截面 (t, u)，外侧两角是 R=LEG_EDGE_R 的圆角（和腿板外侧圆角对上），整体内缩 d。"""
    T, h, r = P.LEG_T, LEG_TOP_R, LEG_EDGE_R
    rr = r - d
    pts = [(d, -(h - d)), (d, h - d)]
    n = 4
    for k in range(n + 1):                       # 右外角：90° → 0°
        a = math.radians(90 - 90 * k / n)
        pts.append((T - r + rr * math.cos(a), h - r + rr * math.sin(a)))
    for k in range(n + 1):                       # 左外角：0° → -90°
        a = math.radians(-90 * k / n)
        pts.append((T - r + rr * math.cos(a), -(h - r) + rr * math.sin(a)))
    return pts


def _foot(name, s, y0, col):
    rb = FOOT_BOTTOM_R
    layers = []
    for k in range(LEG_ROUND_SEGS + 1):
        ph = math.radians(90 * k / LEG_ROUND_SEGS)
        layers.append((rb * (1 - math.cos(ph)), rb * (1 - math.sin(ph))))
    layers.append((P.FOOT_PAD_H, 0.0))
    loops = [[_w(s, t, u, z, y0) for t, u in _foot_section(d)] for z, d in layers]
    foot = _skin(name, loops, col)
    T = P.LEG_T
    x0, x1 = sorted((s * (LEG_INNER_X + (T - TENON_T) / 2), s * (LEG_INNER_X + (T + TENON_T) / 2)))
    tenon = lib.box_minmax("c_tenon", (x0, y0 - TENON_W / 2, P.FOOT_PAD_H - 0.5),
                           (x1, y0 + TENON_W / 2, P.FOOT_PAD_H + TENON_H), col)
    lib.union(foot, tenon)
    return foot


# ------------------------------------------------------------------ 组装
def _hip_empty(name, loc, col):
    emp = bpy.data.objects.new(name, None)
    ids = lib._enum_ids(bpy.types.Object, "empty_display_type")
    emp.empty_display_type = lib._pick(ids, "ARROWS", "PLAIN_AXES")
    emp.empty_display_size = 12.0
    emp.location = loc
    emp.rotation_mode = "XYZ"
    emp.lock_rotation = (False, True, True)       # 只绕 X 转
    col.objects.link(emp)
    return emp


def _parent_keep(ob, emp):
    """把物体挂到空物体下，保持世界位置：网格挪到以髋轴为原点，本地变换为单位阵。"""
    ob.data.transform(Matrix.Translation(-Vector(emp.location)))
    ob.parent = emp
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = Matrix.Identity(4)


def build(check=True):
    lib.setup_scene()
    col = lib.collection(COL_NAME, clear=True)
    out = []
    for key, (sname, s, y0) in LEGS.items():
        leg = _leg_plate("PRINT_腿_" + key, s, y0, col)
        foot = _foot("PRINT_脚垫_" + key, s, y0, col)
        lib.paint(leg, "shell")
        lib.paint(foot, "foot")
        lib.smooth(leg, 35)
        lib.smooth(foot, 35)
        emp = _hip_empty("HIP_" + key, (s * LEG_MID_X, y0, P.HIP_Z), col)
        _parent_keep(leg, emp)
        _parent_keep(foot, emp)
        out += [leg, foot]
    bpy.context.view_layer.update()
    if check:
        print(run_checks(col))
    return out


# ------------------------------------------------------------------ 检查
def run_checks(col=None):
    col = col or bpy.data.collections[COL_NAME]
    lines = []
    for ob in col.objects:
        if ob.name.startswith("PRINT_"):
            lines.append(f"非流形边 {ob.name}: {nonmanifold(ob)}")

    # 1) 摆动检查：临时机身块，腿转到 ±LEG_SWING_DEG
    blk = lib.rounded_rect_prism("_TMP_机身块", (P.BODY_W, P.BODY_L, P.BODY_H),
                                 (0, 0, P.BODY_Z0 + P.BODY_H / 2), r_xy=P.BODY_CORNER_R, col=col)
    sw = P.LEG_SWING_DEG
    for key in LEGS:
        emp = bpy.data.objects["HIP_" + key]
        leg = bpy.data.objects["PRINT_腿_" + key]
        foot = bpy.data.objects["PRINT_脚垫_" + key]
        hits = []
        for ang in (-sw, -sw / 2, 0, sw / 2, sw):
            emp.rotation_euler.x = math.radians(ang)
            bpy.context.view_layer.update()
            if lib.overlaps(leg, blk) or lib.overlaps(foot, blk):
                hits.append(ang)
        emp.rotation_euler.x = math.radians(sw)
        bpy.context.view_layer.update()
        mn, mx = lib.bbox_world(foot)
        emp.rotation_euler.x = 0.0
        bpy.context.view_layer.update()
        gap = min(abs((leg.matrix_world @ v.co).x) for v in leg.data.vertices) - P.BODY_W / 2
        lines.append(f"摆动 {key}: ±{sw}° 碰机身 {hits or '无'}；腿板离机身外壁最小 {gap:.2f}；"
                     f"+{sw}° 时脚底最低 z={mn.z:.1f}")
    lib.delete(blk)

    # 2) 舵盘配合：临时 MG90S（带舵盘）
    for key, (sname, s, y0) in LEGS.items():
        leg = bpy.data.objects["PRINT_腿_" + key]
        cfg = P.SERVOS[sname]
        m = lib.servo_matrix(cfg["origin"], cfg["z_axis"], cfg["x_axis"])
        servo, horn = lib.mg90s("_TMP_" + sname, m, col=col, horn=True)
        bpy.context.view_layer.update()
        hit_body = lib.overlaps(leg, servo)
        hmn, hmx = lib.bbox_world(horn)
        base = horn.matrix_world.copy()
        horn.matrix_world = Matrix.Translation((-s * 0.05, 0, 0)) @ base   # 往机身方向退 0.05
        bpy.context.view_layer.update()
        hit_side = lib.overlaps(leg, horn)
        horn.matrix_world = Matrix.Translation((s * 0.1, 0, 0)) @ base     # 往外推 0.1 应该顶到槽底
        bpy.context.view_layer.update()
        seated = lib.overlaps(leg, horn)
        lines.append(f"舵盘 {key}: 腿碰舵机壳体/凸台={hit_body}，舵盘侧面干涉={hit_side}，"
                     f"舵盘顶面贴槽底={seated}；舵盘 |x| {min(abs(hmn.x), abs(hmx.x)):.1f}..{max(abs(hmn.x), abs(hmx.x)):.1f}")
        lib.delete(servo)
        lib.delete(horn)
    return "\n".join(lines)
