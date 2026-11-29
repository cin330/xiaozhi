"""xiaozhi 机器狗 · 星火一号外接底座“小窝”（集合 PART_底座）

星火一号（RT-Thread Spark-1，STM32F407）不装进机身，放在这个桌面底座里，用 UART 线连到狗身上。
- 浅托盘：白色圆角，和机身一样的 R8 俯视圆角、顶边 R2 倒圆、底边 0.8 倒角（防象脚）。
- 板子长边沿 Y。四角 L 形托台把 PCB 托起 5mm（背面元件最高 4mm），不用螺丝。
- 两侧长边（±X）中间各一个水平悬臂卡扣，倒钩压住 PCB 上表面边缘 1.0mm，往下按就卡进去，
  从外侧凹槽把卡扣往外扳就能取下。
- 两个短边（±Y）各开 68mm 宽的大口，USB 口在哪条短边都能插线。
- 朝机器狗的一侧（-X）开 8mm 宽的走线槽，给到机器狗的 UART 杜邦线。
- 围边只比 PCB 上表面高 3mm，而且都在板子外面，板上的 LCD 和温湿度、光照/接近、红外传感器
  朝上，俯视完全不被遮挡。
- 底面四个 Ø10×1 的圆坑，贴硅胶脚垫。
- 打印方向：底面朝下，不用支撑（卡扣下方是 20mm 短桥接，倒钩下面 1.5mm 小悬垂）。

模型以底座中心为原点建模，然后放到 params.DOCK_ORIGIN 只为同屏展示。

运行：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import params, lib; importlib.reload(params); importlib.reload(lib)
    import parts.dock as m; importlib.reload(m); print(lib.report(m.build()))
"""
import math

import bpy
import bmesh
from mathutils import Matrix, Vector

import params as P
import lib

COL_NAME = "PART_底座"

# ------------------------------------------------------------------ 本模块新增常数（待总装合并进 params）
PCB_X, PCB_Y, PCB_T = P.SPARK["pcb"][1], P.SPARK["pcb"][0], P.SPARK["pcb"][2]   # 89 × 115（长边沿 Y）× 1.6
DOCK_PCB_CLEAR = 0.5            # PCB 四周间隙
DOCK_WALL = 3.0
DOCK_FLOOR = 2.4
DOCK_UNDER = P.SPARK["bottom_h"] + 1.0   # 5.0 PCB 底下的空间
DOCK_RIM = 3.0                  # 围边高出 PCB 上表面
DOCK_CORNER_R = P.BODY_CORNER_R # 8 俯视圆角，和机身一致
DOCK_TOP_R = 2.0                # 顶边倒圆
DOCK_BOT_CHAMFER = 0.8          # 底边倒角

POCKET_X = PCB_X + 2 * DOCK_PCB_CLEAR      # 90
POCKET_Y = PCB_Y + 2 * DOCK_PCB_CLEAR      # 116
DOCK_X = POCKET_X + 2 * DOCK_WALL          # 96
DOCK_Y = POCKET_Y + 2 * DOCK_WALL          # 122
Z_PCB0 = DOCK_FLOOR + DOCK_UNDER           # 7.4 PCB 底面
Z_PCB1 = Z_PCB0 + PCB_T                    # 9.0 PCB 上表面
DOCK_H = Z_PCB1 + DOCK_RIM                 # 12.0 围边顶

LEDGE_LEN, LEDGE_W = 10.0, 3.0             # 角部 L 托台每条边长、宽
USB_OPEN_W = 68.0                          # 短边开口宽（端点避开托台端面，防共面）
USB_OPEN_Z = 4.0                           # 开口底边高度
CABLE_SLOT_W = 8.0                         # UART 走线槽
CABLE_SLOT_Y = 36.0                        # 走线槽中心 Y（在 -X 侧壁上）
CABLE_SLOT_Z = 4.0

CLIP_Y0, CLIP_Y1 = -10.0, 10.0             # 卡扣悬臂：根部在 Y0，自由端在 Y1
CLIP_T = 1.4                               # 悬臂厚（X 方向），按 1mm 变形算应变 < 1%
CLIP_SLOT = 0.8                            # 悬臂四周的缝
CLIP_Z0 = 6.8                              # 悬臂下沿
HOOK_Y0, HOOK_Y1 = 3.0, 9.0                # 倒钩位置（靠自由端）
HOOK_IN = 1.5                              # 倒钩伸进口袋的量（压住 PCB 边 1.0）
HOOK_GAP = 0.1                             # 倒钩下沿离 PCB 上表面

FOOT_D, FOOT_DEPTH = 10.0, 1.0             # 底面硅胶脚垫坑
FOOT_XY = (36.0, 47.0)


# ------------------------------------------------------------------ 小工具
def _skin(name, loops, col):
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


def _rr_loop(sx, sy, r, z, inset=0.0, segs=8):
    """俯视圆角矩形的一圈点（整体内缩 inset，圆角半径跟着减小）。"""
    hx, hy, rr = sx / 2 - inset, sy / 2 - inset, max(r - inset, 0.05)
    pts = []
    for cx, cy, a0 in ((hx - rr, -hy + rr, -90), (hx - rr, hy - rr, 0),
                       (-hx + rr, hy - rr, 90), (-hx + rr, -hy + rr, 180)):
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z))
    return pts


def _prism_xz(name, poly_xz, y0, y1, col):
    """(x, z) 多边形沿 Y 拉伸。"""
    return _skin(name, [[(x, y, z) for x, z in poly_xz] for y in (y0, y1)], col)


def nonmanifold(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


# ------------------------------------------------------------------ 托盘
def _tray(col):
    c, re = DOCK_BOT_CHAMFER, DOCK_TOP_R
    layers = [(0.0, c), (c, 0.0), (DOCK_H - re, 0.0)]
    n = 4
    for k in range(1, n + 1):
        ph = math.radians(90 * k / n)
        layers.append((DOCK_H - re + re * math.sin(ph), re * (1 - math.cos(ph))))
    tray = _skin("PRINT_底座", [_rr_loop(DOCK_X, DOCK_Y, DOCK_CORNER_R, z, i) for z, i in layers], col)

    # ---- 加料：四角 L 托台 + 两个卡扣倒钩
    adds = []
    hx, hy = POCKET_X / 2, POCKET_Y / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = [(sx * (hx - LEDGE_W), sy * (hy - LEDGE_LEN), DOCK_FLOOR - 0.4), (sx * (hx + 0.5), sy * (hy + 0.5), Z_PCB0)]
            b = [(sx * (hx - LEDGE_LEN), sy * (hy - LEDGE_W), DOCK_FLOOR - 0.4), (sx * (hx + 0.5), sy * (hy + 0.5), Z_PCB0)]
            for nm, (p, q) in (("ledge_a", a), ("ledge_b", b)):
                mn = [min(u, v) for u, v in zip(p, q)]
                mx = [max(u, v) for u, v in zip(p, q)]
                adds.append(lib.box_minmax(nm, mn, mx, col))
    zb = Z_PCB1 + HOOK_GAP
    for sx in (-1, 1):
        poly = [(hx + 0.3, zb), (hx - HOOK_IN, zb), (hx - HOOK_IN, zb + 0.6),
                (hx + 0.3, zb + 0.6 + HOOK_IN + 0.3)]
        poly = [(sx * x, z) for x, z in poly]
        adds.append(_prism_xz("hook", poly, HOOK_Y0, HOOK_Y1, col))

    # ---- 减料：口袋、短边 USB 口、走线槽、卡扣缝、底面脚垫坑
    cuts = []
    cuts.append(_skin("c_pocket", [_rr_loop(POCKET_X, POCKET_Y, 1.0, z) for z in (DOCK_FLOOR, DOCK_H + 2)], col))
    for sy in (-1, 1):
        y0, y1 = sorted((sy * (hy - 3.0), sy * (DOCK_Y / 2 + 2)))
        cuts.append(lib.box_minmax("c_usb", (-USB_OPEN_W / 2, y0, USB_OPEN_Z), (USB_OPEN_W / 2, y1, DOCK_H + 2), col))
    cuts.append(lib.box_minmax("c_cable", (-DOCK_X / 2 - 2, CABLE_SLOT_Y - CABLE_SLOT_W / 2, CABLE_SLOT_Z),
                               (-hx + 0.5, CABLE_SLOT_Y + CABLE_SLOT_W / 2, DOCK_H + 2), col))
    zs = CLIP_Z0 - CLIP_SLOT
    for sx in (-1, 1):
        def bx(nm, x0, x1, y0, y1, z0, z1):
            xa, xb = sorted((sx * x0, sx * x1))
            return lib.box_minmax(nm, (xa, y0, z0), (xb, y1, z1), col)
        xi = hx + CLIP_T                       # 悬臂外表面
        cuts.append(bx("c_clip_out", xi, DOCK_X / 2 + 2, CLIP_Y0, CLIP_Y1 + CLIP_SLOT, zs, DOCK_H + 2))   # 外侧让位槽
        cuts.append(bx("c_clip_low", hx - 0.5, xi + 0.1, CLIP_Y0, CLIP_Y1 + CLIP_SLOT, zs, CLIP_Z0))      # 悬臂下方的缝
        cuts.append(bx("c_clip_end", hx - 0.5, xi + 0.1, CLIP_Y1, CLIP_Y1 + CLIP_SLOT, zs, DOCK_H + 2))   # 自由端的缝
    for sx in (-1, 1):
        for sy in (-1, 1):
            cuts.append(lib.cyl("c_foot", FOOT_D, 2 * FOOT_DEPTH, (sx * FOOT_XY[0], sy * FOOT_XY[1], 0), "Z", 32, col))

    lib.boolean(tray, cuts)
    lib.union(tray, adds)
    return tray


# ------------------------------------------------------------------ 星火一号占位
def _spark(col):
    pcb = lib.box("ELEC_星火一号", (PCB_X, PCB_Y, PCB_T), (0, 0, (Z_PCB0 + Z_PCB1) / 2), col)
    lib.paint(pcb, "pcb")
    pcb.data.materials.append(lib.material("spark_parts", (0.22, 0.22, 0.24, 1.0)))
    m = 4.0                                            # 元件包络离板边内缩
    top = lib.box("top", (PCB_X - 2 * m, PCB_Y - 2 * m, P.SPARK["top_h"]), (0, 0, Z_PCB1 + P.SPARK["top_h"] / 2), col)
    bot = lib.box("bot", (PCB_X - 2 * m, PCB_Y - 2 * m, P.SPARK["bottom_h"]), (0, 0, Z_PCB0 - P.SPARK["bottom_h"] / 2), col)
    for o in (top, bot):
        for p in o.data.polygons:
            p.material_index = 1
    return pcb, top, bot


def build(check=True):
    lib.setup_scene()
    col = lib.collection(COL_NAME, clear=True)
    tray = _tray(col)
    lib.paint(tray, "shell")
    lib.smooth(tray, 35)
    pcb, top, bot = _spark(col)

    lines = [f"非流形边 PRINT_底座: {nonmanifold(tray)}"]
    if check:
        # PCB 抬高 0.02 不应碰底座；降 0.05 应压到托台上（说明正好坐在托台上）
        for dz, expect in ((0.02, False), (-0.05, True)):
            pcb.matrix_world = Matrix.Translation((0, 0, dz))
            bpy.context.view_layer.update()
            lines.append(f"PCB 偏移 {dz:+.2f}: 碰底座={lib.overlaps(pcb, tray)}（期望 {expect}）")
        pcb.matrix_world = Matrix.Identity(4)
        bpy.context.view_layer.update()
        lines.append(f"正面元件包络碰底座={lib.overlaps(top, tray)}，背面元件包络碰底座={lib.overlaps(bot, tray)}")
        # 俯视遮挡：底座顶面以上（z>PCB 上表面）且落在 PCB 投影内的顶点
        cover = [v.co for v in tray.data.vertices
                 if v.co.z > Z_PCB1 + 1e-3 and abs(v.co.x) < PCB_X / 2 - 1.01 and abs(v.co.y) < PCB_Y / 2 - 1e-3]
        lines.append(f"PCB 上方伸进板边 >1mm 的底座顶点数: {len(cover)}（只有倒钩压边 1.0mm）")
    elec = lib.join([pcb, top, bot], "ELEC_星火一号")
    for ob in (tray, elec):
        ob.location = P.DOCK_ORIGIN
    bpy.context.view_layer.update()
    print("\n".join(lines))
    return [tray, elec]
