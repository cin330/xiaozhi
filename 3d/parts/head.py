"""xiaozhi 机器狗 · 头部和脖子（集合 PART_头部，两个自由度：S5 左右 + S6 上下）

打印件（4 个）：
- PRINT_头_脖子支架（白）：底座 + 立柱，跟着 S5 左右转。底座底面开 S5 单臂舵盘的沉槽，舵盘整个埋进去
  （舵盘顶面 z=81.1 = 槽底），中心 M2 螺丝从上往下拧进 S5 花键；立柱从底座伸进头壳底部的开槽，
  内侧面开 S6 舵盘沉槽，舵盘臂朝下，同 legs.py：两颗舵机附带的小自攻螺丝把舵盘拧在立柱上，
  中心 M2 螺丝从立柱外侧（+X）拧进 S6 花键。
- PRINT_头_外壳（白）：前框 + 顶/底/左右四壁，后面敞开。前框开“对话气泡”形窗口（尾巴在机器狗右下，
  即正面看的左下，同 1.png），开口前沿倒 0.8 斜角；顶面前部（离前脸 9.6）开 Ø1.6 麦克风孔，顶面内侧两条
  L 形滑轨托住麦克风小板；底面 +X 侧（机器狗左侧）开槽让立柱穿过，槽一直开到外壳后沿（装配时外壳从前往后套）。
  麦克风孔没放在正面：1.3 寸 OLED 模块高 33.5，几乎占满头壳内腔高度（41.2），前框上边只剩 7mm，
  14×14 的 INMP441 小板竖着放不下，所以小板平贴在顶面、声孔朝上。
- PRINT_头_面板（黑）：贴在前框内侧的黑色面板，从气泡窗口里看到的就是它（比前框凹进 2.4）。
  面板上开 OLED 显示窗（对准有效显示区），背面 4 根矮柱固定 OLED，3 根长柱一直伸到后盖
  （后盖的 3 颗螺丝拧进来，把外壳夹在面板和后盖之间），下方一条挡块顶住 S6 下耳的前沿。
- PRINT_头_后盖（白）：后面板 + 插进外壳的定位唇边 + 两条带槽的托臂。S6 的上下安装耳卡在托臂的槽里
  （不用耳朵螺丝），后盖底边开出线口。

点头机构：S6 竖着装在头壳里（随点头转），壳体在输出轴上方，输出轴朝 +X，舵盘装在脖子立柱上（只随左右转）。
HEAD_TILT 轴线 = S6 输出轴（沿 X，y=-46，z=105）；NECK_PAN 轴线 = S5 输出轴（x=0，y=-48）。
头壳 52×46×40 前后居中在 S5 轴上（y -68…-28），底面 z=90、顶面 z=136。
头是单边挂在 S6 输出轴上的（同腿的做法，点头部分约 36 g，重心离轴 ≤7mm，扭矩很小）。

关节层级：
  NECK_PAN（空物体，(0,-48,81.1)，只绕 Z 转；正值 = 从上往下看逆时针 = 头转向 +X/机器狗左侧）
    ├─ PRINT_头_脖子支架
    ├─ ELEC_S6_头部上下_horn（舵盘固定在立柱上）
    └─ HEAD_TILT（空物体，在 S6 输出轴上，只绕 X 转；正值 = 低头）
         ├─ PRINT_头_外壳、PRINT_头_面板、PRINT_头_后盖
         └─ ELEC_S6_头部上下、ELEC_OLED、ELEC_麦克风

装配顺序：
1. 台面：OLED 用 4 颗 M2×4 自攻（加垫片，OLED 孔径 3）拧在面板背面矮柱上；面板从外壳后口塞进去贴住前框；
   麦克风小板声孔面朝上，从后面顺着顶面滑轨推到底（板前沿顶住前框），点一点热熔胶；焊好 OLED 4 根、麦克风 6 根线。
2. S5 摆到中位，S5 舵盘压进脖子支架底面沉槽（盖住舵盘臂的那段只有 1.2 厚，不打臂螺丝，扭矩靠沉槽侧壁传），
   整体压到 S5 花键上，从上面拧中心 M2×6（这时上面还没有东西挡着）。
3. S6 舵盘用 2 颗小自攻螺丝拧进立柱沉槽（臂朝下）；S6 摆到中位，把花键压进舵盘，从立柱外侧拧中心 M2×6。
   S6 现在挂在立柱上。
4. 外壳（里面已经装好面板、OLED、麦克风）从机器狗前方往后套：S6 从后口进去，立柱顺着底面开槽滑进去，
   直到 S6 下耳前沿碰到面板上的挡块。
5. 后盖从后面推上：两条托臂的槽套住 S6 上下耳，唇边插进外壳后口；3 颗 M2×8 自攻从后盖拧进面板长柱，
   把外壳夹紧。S6 线、OLED 线、麦克风线从后盖底边出线口出来。
螺丝合计：M2 自攻 ×9（S5/S6 中心各 1 颗 M2×6、OLED 4 颗 M2×4、后盖 3 颗 M2×8），
舵机附带小自攻 ×2（S6 舵盘臂）。S6 安装耳不用螺丝（卡在后盖托臂槽里，前面有面板挡块）。

打印方向（都不用支撑）：
- 外壳：前脸朝下。四壁、滑轨都从前壁竖直长上去；麦克风孔、底槽是侧向孔/开口；前脸周边 R2.4 倒圆贴床。
- 面板：正面朝下，矮柱、长柱、挡块朝上长（挡块抬高那段是 45° 斜面）。
- 后盖：外表面朝下，唇边和托臂朝上长，槽口朝上；沉孔在贴床面。
- 脖子支架：底面朝下。S5 舵盘沉槽的槽顶是 7mm 宽的搭桥；立柱竖直长上去，侧面沉槽和螺丝孔是侧向孔。

走线：OLED（4 根，从板子上边的焊孔往后）、麦克风（6 根，从小板后沿）、S6（3 根，从舵机上端）
在头壳里沿右侧（-X）和顶面往后走（OLED 线先往 -X 拐，避开后盖上托臂），顺着后盖内侧下到底边
出线口（x -7.5…-2.3，高 6）出来，在脖子底座后端后面垂下来，留 ~45mm 余量弯一个圈，从上盖走线孔 (0,-22) 进机身。
出线口离 NECK_PAN 轴约 21mm，转头 ±60° 时出线口到走线孔的水平距离在 8–28mm 之间变化，点头时出线口再动约 ±9mm。

运行：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import params, lib; importlib.reload(params); importlib.reload(lib)
    import parts.head as m; importlib.reload(m); print(lib.report(m.build()))
"""
import math

import bpy
import bmesh
from mathutils import Matrix, Vector

import params as P
import lib

COL_NAME = "PART_头部"
S = P.SERVO

# ------------------------------------------------------------------ 本模块新增常数（待总装合并进 params）
# 头壳外形：沿用 params 的 52×46×40、R7；前后周边再倒 R2.4
HEAD_EDGE_R = 2.4
HEAD_Z0 = 90.0                               # 头壳底面（静止时）。点头 ±25° 时头壳前后底边会下沉约 7mm，
                                             # 90 保证头壳到上盖顶面 ≥5mm，脖子底座到头壳底面 ≥1.5mm
HEAD_Z1 = HEAD_Z0 + P.HEAD_H                 # 136
HEAD_ZC = (HEAD_Z0 + HEAD_Z1) / 2
HEAD_YC = P.PAN_AXIS_XY[1]                   # -48：头壳前后居中在 S5 轴上
HEAD_Y0 = HEAD_YC - P.HEAD_D / 2             # -68 前脸
HEAD_Y1 = HEAD_YC + P.HEAD_D / 2             # -28 后脸
IN_X = P.HEAD_W / 2 - P.WALL                 # 23.6
IN_Z0, IN_Z1 = HEAD_Z0 + P.WALL, HEAD_Z1 - P.WALL   # 92.4 / 133.6
IN_ZC = (IN_Z0 + IN_Z1) / 2
IN_HZ = (IN_Z1 - IN_Z0) / 2
IN_Y0 = HEAD_Y0 + P.WALL                     # -65.6 前框内表面
IN_R = P.HEAD_CORNER_R - P.WALL              # 4.6
SPLIT_Y = HEAD_Y1 - P.WALL                   # -30.4 外壳后沿 = 后盖内表面
FUSE = 0.3                                   # 加上去的筋伸进壁里的重叠量

# 点头轴（= S6 输出轴）
TILT_Y = -46.0                               # 比头壳中心靠后 2mm（让立柱下端在点头时离后盖唇边远一点）
TILT_Z = HEAD_Z0 + 15.0                      # 105：离头壳底面 15，立柱短、底面开槽也短
S6_X0 = -16.0                                # S6 本地原点（壳体底面）的 X；立柱外侧面因此在 x=18.7，避开头壳底角圆弧
S6_HORN_ANGLE = 180.0                        # 舵盘臂朝 -Z（顺着立柱往下）
TILT_SERVO = dict(origin=(S6_X0, TILT_Y, TILT_Z), z_axis=(1, 0, 0), x_axis=(0, 0, 1), gpio=17)
# 本地 X 朝上：壳体在输出轴上方（z 98.1–120.9），安装耳 z 93.25–125.75，出线在上端

# 脖子支架
HORN_POCKET = 3.1                            # 舵盘沉槽深（同 legs.py）
HORN_CLEAR = 0.2                             # 沉槽单边间隙
SCREW_CB_D, SCREW_CB_DEPTH = 4.4, 1.6        # M2 沉孔
PILOT_D, PILOT_R, PILOT_DEPTH = 1.2, (8.0, 13.0), 2.3   # 舵盘臂小自攻螺丝引导孔（同 legs.py）
HORN_FACE_X = S6_X0 + S["horn_z1"]           # 15.8 S6 舵盘顶面 = 立柱沉槽底
UP_X0 = HORN_FACE_X - HORN_POCKET            # 12.7 立柱内侧面
UP_T = 6.0
UP_X1 = UP_X0 + UP_T                         # 18.7 立柱外侧面
UP_R = 5.7                                   # 立柱半宽（Y）/ 顶部圆弧半径
NECK_Z0 = P.PAN_HORN_TOP_Z - S["horn_arm_t"]  # 79.5 底座底面：S5 舵盘臂刚好埋进去，离上盖 3.5
NECK_Z1 = P.PAN_HORN_TOP_Z + 1.3 + SCREW_CB_DEPTH   # 84.0 底座顶面（舵盘轴套上方：槽底 1.3 + 沉孔 1.6）
NECK_ARM_TOP = P.PAN_HORN_TOP_Z + 1.2        # 82.3 盖住舵盘臂那段的顶面（压低，点头时头壳底面不碰）
NECK_WALL = 2.0                              # 沉槽外壁厚
NECK_BOSS_R = SCREW_CB_D / 2 + 1.4           # 3.6 底座加厚部分（z 82.3–84）只围住 S5 螺丝沉孔，
                                             # 再大的话低头时头壳底板前段会扫到它

# OLED（尺寸按 lcd屏幕.jpg 放大核对）
OLED_GLASS_T, OLED_PCB_T = 1.5, 1.2          # 玻璃 + PCB = 2.7（图纸侧视）
OLED_ACTIVE_TOP = 7.35                       # 有效显示区上边离板上边 7.35。注意：params.OLED 里的
                                             # active_offset_top = 7.35 + 5.25 = 12.6 是把两段尺寸加在一起了，
                                             # 图纸上 5.25 是玻璃上边离板上边，玻璃高 23.0
OLED_GLASS_TOP, OLED_GLASS = 5.25, (34.5, 23.0)
OLED_PIN_TOP, OLED_PIN_X0, OLED_PIN_PITCH = 2.0, 13.89, 2.54   # 4 针焊孔：离上边 2.0，第一针离左边 13.89
OLED_TOP_Z = IN_Z1 - 5.0                     # 128.6 板上边（上面留给麦克风）
OLED_HOLES = [(sx * P.OLED["holes_pitch"][0] / 2, OLED_TOP_Z - P.OLED["hole_edge"] - dz)
              for dz in (0.0, P.OLED["holes_pitch"][1]) for sx in (-1, 1)]
PANEL_T = 2.0
PANEL_Y0, PANEL_Y1 = IN_Y0, IN_Y0 + PANEL_T  # -65.6 / -63.6；OLED 玻璃正面贴 PANEL_Y1
ACTIVE_W, ACTIVE_H = P.OLED["active"]
ACTIVE_ZC = OLED_TOP_Z - OLED_ACTIVE_TOP - ACTIVE_H / 2   # 113.9
WINDOW_MARGIN = 0.8                          # 显示窗比有效区每边大 0.8
WINDOW_CHAMFER = 0.8

# 对话气泡窗口（前框上的开口，正视 x 向右（机器狗左侧）、z 向上）
BUBBLE_W, BUBBLE_H, BUBBLE_R = 40.0, 28.0, 6.0
BUBBLE_ZC = ACTIVE_ZC
TAIL_A_X, TAIL_C_X = -13.5, -4.5             # 尾巴根部（在气泡下边上）
TAIL_TIP = (-15.5, -5.0)                     # 尾巴尖：x，和离气泡下边的 dz。尾巴在机器狗右侧（-X），同 1.png
BUBBLE_CHAMFER = 0.8                         # 开口前沿倒角

# 面板长柱（后盖螺丝拧进来）、OLED 矮柱
POSTS = ((-20.3, IN_Z1 - 4.1), (20.3, IN_Z1 - 4.1), (-20.3, IN_Z0 + 3.6))   # 三个角，贴着内腔 R4.6 圆角，
POST_D = 4.6                                                                 # 离 OLED 板边 0.3
STANDOFF_D = 4.4
POST_PILOT_DEPTH = 9.0

# 麦克风（INMP441 小板，声孔面朝上贴顶面）
MIC_W, MIC_PCB_T, MIC_T = P.MIC["size"][0], 1.0, P.MIC["size"][2]
MIC_TOP_Z = IN_Z1 - 0.3                      # 133.3 板背面（声孔面）离顶面留 0.3 垫泡棉
MIC_Y0 = IN_Y0 + 0.2                         # -65.4 板前沿
MIC_YC = MIC_Y0 + MIC_W / 2                  # -58.4 声孔（板中心）
MIC_HOLE_D = 1.6
RAIL_T, RAIL_LIP, RAIL_CLEAR = 1.2, 1.3, 0.3

# 后盖托臂（S6 安装耳卡槽）
CR_C = 0.2                                   # 槽单边间隙
CR_WALL = 1.6
LIP_T, LIP_D = 1.2, 3.0                      # 后盖唇边厚、插入深度
CB_LID_D, CB_LID_DEPTH = 4.2, 1.2            # 后盖螺丝沉孔
CABLE_NOTCH = (-7.5, -2.3, 6.0)              # 出线口 x0, x1, 高（从头壳底面算）

SLOT_CLEAR = 1.2                             # 立柱和底面开槽之间的间隙

CHECK_WHITELIST = []                         # 不需要：头部各件之间都是贴合（体积≈0）或留间隙
CHECK_SWEEP_WHITELIST = []


# ------------------------------------------------------------------ 小工具
def _bx(col, x0, x1, y0, y1, z0, z1, name="_c"):
    return lib.box_minmax(name, (min(x0, x1), min(y0, y1), min(z0, z1)),
                          (max(x0, x1), max(y0, y1), max(z0, z1)), col)


def _cyl(col, d, a0, a1, c, axis, segs=24, name="_c"):
    """沿 axis（'X'/'Y'/'Z'）从 a0 到 a1 的圆柱，c = 另外两个坐标（按 xyz 顺序去掉轴）。"""
    mid = (a0 + a1) / 2
    if axis == "X":
        ctr = (mid, c[0], c[1])
    elif axis == "Y":
        ctr = (c[0], mid, c[1])
    else:
        ctr = (c[0], c[1], mid)
    return lib.cyl(name, d, abs(a1 - a0), ctr, axis, segs, col)


_MAP = {
    "Z": lambda u, v, w: (u, v, w),     # (x, y) 平面沿 Z 拉伸
    "Y": lambda u, v, w: (u, w, v),     # (x, z) 平面沿 Y 拉伸
    "X": lambda u, v, w: (w, u, v),     # (y, z) 平面沿 X 拉伸
}


def _prism(name, pts, axis, w0, w1, col):
    """凸多边形沿 axis 拉伸成封闭网格。
    注意：凹多边形拉伸体当布尔运算对象时，精确求解器会直接返回空网格（实测 Blender 5.0），
    所以凹的形状都拆成几块互相重叠的凸块。"""
    f = _MAP[axis]
    bm = bmesh.new()
    a = [bm.verts.new(f(u, v, w0)) for u, v in pts]
    b = [bm.verts.new(f(u, v, w1)) for u, v in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    caps = [bm.faces.new(list(reversed(a))), bm.faces.new(b)]
    bmesh.ops.triangulate(bm, faces=caps)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return lib._mesh_obj(name, bm, col)


def _bool_each(target, objs, op="DIFFERENCE"):
    """逐个做布尔（切割体互相共用边或面时，一起做容易留下非流形边）。"""
    for o in objs:
        lib.boolean(target, [o], op=op)
    return target


def _loft(name, loops, col):
    """点数相同的闭合截面依次连起来（首尾封面并三角化，截面可以是凹的）。"""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in loop] for loop in loops]
    n = len(loops[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    caps = [bm.faces.new(list(reversed(rings[0]))), bm.faces.new(rings[-1])]
    bmesh.ops.triangulate(bm, faces=caps)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return lib._mesh_obj(name, bm, col)


def _rrect(cu, cv, hu, hv, r, segs=8):
    """圆角矩形轮廓（逆时针），中心 (cu, cv)，半宽 hu、半高 hv。"""
    r = max(0.0, min(r, hu - 0.01, hv - 0.01))
    if r < 1e-6:
        return [(cu - hu, cv - hv), (cu + hu, cv - hv), (cu + hu, cv + hv), (cu - hu, cv + hv)]
    pts = []
    for ccu, ccv, a0 in ((cu + hu - r, cv - hv + r, -90), (cu + hu - r, cv + hv - r, 0),
                         (cu - hu + r, cv + hv - r, 90), (cu - hu + r, cv - hv + r, 180)):
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((ccu + r * math.cos(a), ccv + r * math.sin(a)))
    return pts


def _circle(cu, cv, r, a0, a1, segs):
    return [(cu + r * math.cos(math.radians(a0 + (a1 - a0) * i / segs)),
             cv + r * math.sin(math.radians(a0 + (a1 - a0) * i / segs))) for i in range(segs + 1)]


def _hull(pts):
    """2D 凸包（逆时针）。"""
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _isect(p, u, q, v):
    """两条直线 p + t·u 和 q + s·v 的交点（2D）。"""
    den = u[0] * v[1] - u[1] * v[0]
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
    return (p[0] + t * u[0], p[1] + t * u[1])


def _bubble_parts(d=0.0, segs=8, tail_up=1.5):
    """对话气泡轮廓 (x, z)，拆成两块凸多边形：圆角矩形 + 尾巴三角形（三角形往上伸进矩形 tail_up，
    两块重叠，不共边）。整体向外偏移 d。尾巴在左下（-X），尖朝下。"""
    rect = _rrect(0.0, BUBBLE_ZC, BUBBLE_W / 2 + d, BUBBLE_H / 2 + d, BUBBLE_R + d, segs)
    zb0 = BUBBLE_ZC - BUBBLE_H / 2                 # 偏移前的下边
    A = (TAIL_A_X, zb0)
    B = (TAIL_TIP[0], zb0 + TAIL_TIP[1])
    C = (TAIL_C_X, zb0)

    def off(p, q):                                  # 边 p→q 向外（右手侧）偏移 d
        dx, dz = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dz)
        n = (dz / L, -dx / L)
        return (p[0] + n[0] * d, p[1] + n[1] * d), (dx, dz)
    p1, u1 = off(A, B)
    p2, u2 = off(B, C)
    zt = zb0 - d + tail_up
    A2 = _isect(p1, u1, (0.0, zt), (1.0, 0.0))
    B2 = _isect(p1, u1, p2, u2)
    C2 = _isect(p2, u2, (0.0, zt), (1.0, 0.0))
    return rect, [A2, B2, C2]


def _head_solid(name, col):
    """头壳外形：正视 52×46 圆角 R7，沿 Y 深 40，前后周边倒圆 HEAD_EDGE_R。"""
    ob = lib.rounded_rect_prism(name, (P.HEAD_W, P.HEAD_H, P.HEAD_D), (0, 0, 0), r_xy=P.HEAD_CORNER_R,
                                r_edge=HEAD_EDGE_R, segs=8, col=col)
    ob.data.transform(Matrix.Translation((0.0, HEAD_YC, HEAD_ZC)) @ Matrix.Rotation(math.radians(90), 4, "X"))
    return ob


def _inner_section(d=0.0):
    """头壳内腔正视轮廓 (x, z)，向内缩 d。"""
    return _rrect(0.0, IN_ZC, IN_X - d, IN_HZ - d, IN_R - d)


def nonmanifold(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


def _s6_matrix():
    return lib.servo_matrix(TILT_SERVO["origin"], TILT_SERVO["z_axis"], TILT_SERVO["x_axis"])


def _s5_matrix():
    c = P.SERVOS["S5_头部左右"]
    return lib.servo_matrix(c["origin"], c["z_axis"], c["x_axis"])


# ------------------------------------------------------------------ 脖子支架
def _upright_profile():
    """立柱 (y, z) 轮廓：下面是矩形，上面是以点头轴为圆心的半圆。"""
    pts = [(TILT_Y - UP_R, NECK_Z0), (TILT_Y + UP_R, NECK_Z0)]
    pts += _circle(TILT_Y, TILT_Z, UP_R, 0, 180, 16)
    return pts


def _stadium(c0, r0, c1, r1, segs=16):
    """两个圆（圆心 c0、c1 在同一条竖线 x 上）的凸包轮廓 (x, y)。c0 在 -Y 端。"""
    x = c0[0]
    pts = _circle(x, c0[1], r0, 180, 360, segs)          # 前端半圆
    pts += _circle(x, c1[1], r1, 0, 180, segs)           # 后端半圆
    return pts


def _neck_bracket(col):
    m5 = _s5_matrix()
    hub = m5 @ Vector((0, 0, 0))
    ax, ay = hub.x, hub.y                                # S5 轴 (0, -48)
    L = S["horn_arm_len"]
    arm_dir = (m5.to_3x3() @ Vector((1, 0, 0))).normalized()   # 舵盘臂方向（+Y）
    tip = (ax + arm_dir.x * L, ay + arm_dir.y * L)
    c = HORN_CLEAR
    r_hub = S["horn_hub_d"] / 2 + c + NECK_WALL           # 5.7
    r_tip = S["horn_arm_w1"] / 2 + c + NECK_WALL          # 4.2
    base = _prism("PRINT_头_脖子支架", _stadium((ax, ay), r_hub, tip, r_tip), "Z", NECK_Z0, NECK_ARM_TOP, col)
    # S5 螺丝沉孔周围的加厚处 + 伸到立柱的横梁：两者的凸包拉伸（比底座外形略缩，避免面重合）
    bw = UP_R - 0.8
    thick = _hull(_circle(ax, ay, NECK_BOSS_R, 0, 360, 32)[:-1] +
                  [(UP_X1 - 0.5, TILT_Y - bw), (UP_X1 - 0.5, TILT_Y + bw)])
    adds = [
        _prism("_c", thick, "Z", NECK_Z0 + 0.2, NECK_Z1, col),
        _prism("_c", _upright_profile(), "X", UP_X0, UP_X1, col),                           # 立柱
    ]
    lib.union(base, adds)

    cuts = []
    # S5 舵盘沉槽（底面朝下）：轴套 + 臂 + 臂尖
    z_top = P.PAN_HORN_TOP_Z
    cuts.append(_cyl(col, S["horn_hub_d"] + 2 * c, NECK_Z0 - 1.0, z_top, (ax, ay), "Z", 32))
    w0, w1 = S["horn_arm_w0"] / 2 + c, S["horn_arm_w1"] / 2 + c
    trap = [(ax - w0, ay), (ax + w0, ay), (ax + w1, tip[1]), (ax - w1, tip[1])]
    cuts.append(_prism("_c", trap, "Z", NECK_Z0 - 1.0, z_top, col))
    cuts.append(_cyl(col, S["horn_arm_w1"] + 2 * c, NECK_Z0 - 1.0, z_top, tip, "Z", 24))
    # S5 中心螺丝过孔 + 顶面沉孔
    cuts.append(_cyl(col, P.SCREW_M2_CLEAR, z_top - 0.6, NECK_Z1 + 1.0, (ax, ay), "Z", 20))
    cuts.append(_cyl(col, SCREW_CB_D, NECK_Z1 - SCREW_CB_DEPTH, NECK_Z1 + 1.0, (ax, ay), "Z", 24))

    # S6 舵盘沉槽（立柱内侧面，臂朝下）
    yc, zc = TILT_Y, TILT_Z
    x_in = UP_X0 - 1.0
    cuts.append(_cyl(col, S["horn_hub_d"] + 2 * c, x_in, HORN_FACE_X, (yc, zc), "X", 32))
    trap = [(yc - w0, zc), (yc + w0, zc), (yc + w1, zc - L), (yc - w1, zc - L)]
    cuts.append(_prism("_c", trap, "X", x_in, HORN_FACE_X, col))
    cuts.append(_cyl(col, S["horn_arm_w1"] + 2 * c, x_in, HORN_FACE_X, (yc, zc - L), "X", 24))
    cuts.append(_cyl(col, P.SCREW_M2_CLEAR, HORN_FACE_X - 0.6, UP_X1 + 1.0, (yc, zc), "X", 20))
    cuts.append(_cyl(col, SCREW_CB_D, UP_X1 - SCREW_CB_DEPTH, UP_X1 + 1.0, (yc, zc), "X", 24))
    for rr in PILOT_R:
        cuts.append(_cyl(col, PILOT_D, HORN_FACE_X - 0.6, HORN_FACE_X + PILOT_DEPTH, (yc, zc - rr), "X", 12))
    lib.boolean(base, cuts)
    return base


# ------------------------------------------------------------------ 底面开槽（按立柱扫掠算）
def slot_y_range(zlo=None, zhi=None, steps=51):
    """点头 ±HEAD_TILT_RANGE_DEG 时，立柱在头壳底板高度范围内扫过的 Y 范围（头壳坐标）。"""
    zlo = HEAD_Z0 - 0.5 if zlo is None else zlo
    zhi = IN_Z0 + 3.0 if zhi is None else zhi
    prof = _upright_profile()
    # 把轮廓边加密
    dense = []
    for i in range(len(prof)):
        p, q = prof[i], prof[(i + 1) % len(prof)]
        n = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 0.2))
        for k in range(n):
            t = k / n
            dense.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    tr = P.HEAD_TILT_RANGE_DEG
    ymin, ymax = 1e9, -1e9
    for i in range(steps):
        th = math.radians(-tr + 2 * tr * i / (steps - 1))
        c, s = math.cos(th), math.sin(th)
        for y, z in dense:
            dy, dz = y - TILT_Y, z - TILT_Z
            yy = TILT_Y + dy * c - dz * s
            zz = TILT_Z + dy * s + dz * c
            if zlo <= zz <= zhi:
                ymin, ymax = min(ymin, yy), max(ymax, yy)
    return ymin, ymax


# ------------------------------------------------------------------ 外壳（白）
def _mic_rails(col):
    out = []
    z_lip_top = MIC_TOP_Z - MIC_PCB_T - 0.2
    z_lip_bot = z_lip_top - RAIL_LIP
    y0, y1 = IN_Y0 - FUSE, MIC_Y0 + MIC_W
    xa = MIC_W / 2 - 1.0                          # 托边内沿（托住板边 1mm）
    xb = MIC_W / 2 + RAIL_CLEAR                   # 竖壁内侧
    xc = xb + RAIL_T                              # 竖壁外侧
    for s in (-1, 1):
        # L 形滑轨 = 竖壁 + 托边两块方块（互相重叠，不共面）
        out.append(_bx(col, s * xb, s * xc, y0, y1 + 0.3, z_lip_bot - 0.2, IN_Z1 + FUSE))
        out.append(_bx(col, s * xa, s * (xb + 0.6), y0 + 0.1, y1, z_lip_bot, z_lip_top))
    return out


def _sleeve(col):
    sh = _head_solid("PRINT_头_外壳", col)
    cav = _prism("_c", _inner_section(), "Y", IN_Y0, HEAD_Y1 + 5.0, col)
    lib.boolean(sh, [_bx(col, -40, 40, SPLIT_Y, HEAD_Y1 + 10, HEAD_Z0 - 10, HEAD_Z1 + 10), cav])
    lib.union(sh, _mic_rails(col))
    # 气泡窗口：矩形和尾巴各一个三圈放样体（前沿 45° 倒角 + 直通段），分开切
    ch = BUBBLE_CHAMFER
    for k in range(2):
        rings = [(HEAD_Y0 - 0.01, ch + 0.01), (HEAD_Y0 + ch, 0.0), (IN_Y0 + 1.0, 0.0)]
        loops = [[(x, y, z) for x, z in _bubble_parts(d)[k]] for y, d in rings]
        _bool_each(sh, [_loft("_c", loops, col)])
    cuts = []
    # 立柱开槽：一直开到后沿
    y0, _y1 = slot_y_range()
    cuts.append(_bx(col, UP_X0 - SLOT_CLEAR, UP_X1 + SLOT_CLEAR, y0 - SLOT_CLEAR, SPLIT_Y + 1.0,
                    HEAD_Z0 - 1.0, IN_Z0 + 2.5))
    # 麦克风孔
    cuts.append(_cyl(col, MIC_HOLE_D, IN_Z1 - 0.5, HEAD_Z1 + 1.0, (0.0, MIC_YC), "Z", 16))
    lib.boolean(sh, cuts)
    return sh


# ------------------------------------------------------------------ 面板（黑）
def _panel(col):
    pl = _prism("PRINT_头_面板", _inner_section(P.CLEAR), "Y", PANEL_Y0, PANEL_Y1, col)
    adds = []
    for x, z in OLED_HOLES:
        adds.append(_cyl(col, STANDOFF_D, PANEL_Y1 - FUSE, PANEL_Y1 + OLED_GLASS_T, (x, z), "Y", 24))
    for x, z in POSTS:
        adds.append(_cyl(col, POST_D, PANEL_Y1 - FUSE, SPLIT_Y - 0.2, (x, z), "Y", 24))
    # S6 前挡块：在 OLED 下面贴着底板往后伸，后段抬高顶住 S6 下耳前沿
    tab_x0 = S6_X0 + S["tab_z0"]
    tab_x1 = S6_X0 + S["tab_z1"]
    y_stop = TILT_Y - S["body_w"] / 2 - 0.2
    z_lo = IN_Z0 + P.CLEAR
    z_low_top = OLED_TOP_Z - P.OLED["pcb"][1] - 0.3
    z_hi = TILT_Z + S["body_x0"] - 0.6
    y_rise = PANEL_Y1 + OLED_GLASS_T + OLED_PCB_T + 1.2           # OLED 背面后 1.2 才开始抬高
    # 低的一条（方块）+ 抬高的一段（带 45° 斜面的凸五边形），两块重叠不共面
    adds.append(_bx(col, tab_x0 - 1.5, tab_x1 + 1.5, PANEL_Y1 - FUSE, y_stop - 0.3, z_lo, z_low_top))
    prof = [(y_rise, z_low_top - 0.5), (y_stop, z_low_top - 0.5), (y_stop, z_hi),
            (y_rise + (z_hi - z_low_top), z_hi), (y_rise, z_low_top)]
    adds.append(_prism("_c", prof, "X", tab_x0 - 1.3, tab_x1 + 1.3, col))
    lib.union(pl, adds)

    cuts = []
    # 显示窗 + 正面倒角
    wx = ACTIVE_W / 2 + WINDOW_MARGIN
    wz = ACTIVE_H / 2 + WINDOW_MARGIN
    ch = WINDOW_CHAMFER
    rings = [(PANEL_Y0 - 0.01, ch + 0.01), (PANEL_Y0 + ch, 0.0), (PANEL_Y1 + 0.5, 0.0)]
    cuts.append(_loft("_c", [[(x, y, z) for x, z in _rrect(0.0, ACTIVE_ZC, wx + d, wz + d, 0.0)]
                             for y, d in rings], col))
    # 顶部中间缺口：让开麦克风滑轨（面板从外壳后口推进去时要经过滑轨）
    nx = MIC_W / 2 + RAIL_CLEAR + RAIL_T + P.CLEAR
    nz = MIC_TOP_Z - MIC_T - P.CLEAR
    cuts.append(_bx(col, -nx, nx, PANEL_Y0 - 1.0, PANEL_Y1 + 1.0, nz, IN_Z1 + 1.0))
    # OLED 矮柱、长柱的螺丝底孔
    for x, z in OLED_HOLES:
        cuts.append(_cyl(col, P.SCREW_M2_HOLE, PANEL_Y0 + 1.0, PANEL_Y1 + OLED_GLASS_T + 0.5, (x, z), "Y", 16))
    for x, z in POSTS:
        cuts.append(_cyl(col, P.SCREW_M2_HOLE, SPLIT_Y - 0.2 - POST_PILOT_DEPTH, SPLIT_Y + 1.0, (x, z), "Y", 16))
    lib.boolean(pl, cuts)
    return pl


# ------------------------------------------------------------------ 后盖（白）
def _cradle_arm(col, lower):
    """后盖上伸出来的托臂（带卡 S6 安装耳的槽）。返回 (臂, 槽)。"""
    c = CR_C
    gx0 = S6_X0 + S["tab_z0"] - c
    gx1 = S6_X0 + S["tab_z1"] + c
    y_front = TILT_Y - S["body_w"] / 2
    y_groove_end = TILT_Y + S["body_w"] / 2 + c
    if lower:
        g0 = TILT_Z + S["tab_x0"] - c                     # 槽底
        a0, a1 = g0 - 1.2, TILT_Z + S["body_x0"] - P.CLEAR
        gz0, gz1 = g0, a1 + 1.0
    else:
        g1 = TILT_Z + S["tab_x1"] + c                     # 槽顶
        a0, a1 = TILT_Z + S["body_x1"] + P.CLEAR, g1 + 1.2
        gz0, gz1 = a0 - 1.0, g1
    arm = _bx(col, gx0 - CR_WALL, gx1 + CR_WALL, y_front, SPLIT_Y + FUSE, a0, a1)
    groove = _bx(col, gx0, gx1, y_front - 1.0, y_groove_end, gz0, gz1)
    return arm, groove


def _back_cover(col):
    cv = _head_solid("PRINT_头_后盖", col)
    lib.boolean(cv, _bx(col, -40, 40, HEAD_Y0 - 10, SPLIT_Y, HEAD_Z0 - 10, HEAD_Z1 + 10))
    lip = _prism("_c", _inner_section(P.CLEAR / 2), "Y", SPLIT_Y - LIP_D, SPLIT_Y + FUSE, col)
    lip_in = _prism("_c", _inner_section(P.CLEAR / 2 + LIP_T), "Y", SPLIT_Y - LIP_D - 1.0, SPLIT_Y + 1.0, col)
    lib.boolean(lip, lip_in)
    adds = [lip]
    grooves = []
    for lower in (True, False):
        a, g = _cradle_arm(col, lower)
        adds.append(a)
        grooves.append(g)
    lib.union(cv, adds)
    cuts = grooves
    for x, z in POSTS:
        cuts.append(_cyl(col, POST_D + 1.0, SPLIT_Y - LIP_D - 1.0, SPLIT_Y - 0.01, (x, z), "Y", 24))  # 唇边让开长柱
        cuts.append(_cyl(col, P.SCREW_M2_CLEAR, SPLIT_Y - 1.0, HEAD_Y1 + 1.0, (x, z), "Y", 16))
        cuts.append(_cyl(col, CB_LID_D, HEAD_Y1 - CB_LID_DEPTH, HEAD_Y1 + 1.0, (x, z), "Y", 24))
    x0, x1, h = CABLE_NOTCH
    cuts.append(_bx(col, x0, x1, SPLIT_Y - LIP_D - 1.0, HEAD_Y1 + 1.0, HEAD_Z0 - 1.0, HEAD_Z0 + h))
    # 唇边在立柱开槽处断开
    cuts.append(_bx(col, UP_X0 - SLOT_CLEAR, UP_X1 + SLOT_CLEAR, SPLIT_Y - LIP_D - 1.0, SPLIT_Y - 0.01,
                    HEAD_Z0 - 1.0, IN_Z0 + 2.5))
    lib.boolean(cv, cuts)
    return cv


# ------------------------------------------------------------------ 元器件占位
class _Asm:
    """把若干小零件拼成一个物体，每个零件按颜色分材质槽（同 electronics.py）。"""

    def __init__(self, col):
        self.col = col
        self.items = []

    def add(self, ob, color):
        self.items.append((ob, color))
        return ob

    def box(self, color, mn, mx):
        return self.add(_bx(self.col, mn[0], mx[0], mn[1], mx[1], mn[2], mx[2], "_e"), color)

    def finish(self, name):
        keys = []
        for ob, key in self.items:
            if key not in keys:
                keys.append(key)
            idx = keys.index(key)
            for p in ob.data.polygons:
                p.material_index = idx
        ob = lib.join([o for o, _ in self.items], name)
        mi = [p.material_index for p in ob.data.polygons]
        lib.paint(ob, keys[0])
        for k in keys[1:]:
            ob.data.materials.append(lib.material(k) if k in P.COLORS else lib.material(k, _EXTRA_COLORS[k]))
        for p, i in zip(ob.data.polygons, mi):
            p.material_index = i
        lib.smooth(ob, 35)
        return ob


_EXTRA_COLORS = {"eye": (0.95, 0.97, 1.0, 1.0)}


def _oled(col):
    """1.3 寸 128×64 OLED 模块：玻璃正面贴面板背面（y=PANEL_Y1），PCB 在后，4 针焊孔在上边，线直接焊。"""
    pw, ph = P.OLED["pcb"]
    yg0 = PANEL_Y1
    yg1 = yg0 + OLED_GLASS_T
    yp1 = yg1 + OLED_PCB_T
    zt = OLED_TOP_Z
    a = _Asm(col)
    pcb = _bx(col, -pw / 2, pw / 2, yg1, yp1, zt - ph, zt, "_e")
    holes = [_cyl(col, P.OLED["hole_d"], yg1 - 1, yp1 + 1, (x, z), "Y", 16, "_e") for x, z in OLED_HOLES]
    lib.boolean(pcb, holes)
    a.add(pcb, "pcb_blue")
    gw, gh = OLED_GLASS
    a.box("screen", (-gw / 2, yg0, zt - OLED_GLASS_TOP - gh), (gw / 2, yg1, zt - OLED_GLASS_TOP))
    # 两只眼睛（只为了渲染时看得出是脸，0.05 厚贴在玻璃正面有效区里）
    for sx in (-1, 1):
        a.add(_cyl(col, 6.0, yg0 - 0.05, yg0, (sx * 6.0, ACTIVE_ZC), "Y", 32, "_e"), "eye")
    # FPC 软排线（玻璃下边绕到 PCB 正面）
    a.box("battery", (-7.0, yg0 + 0.3, zt - OLED_GLASS_TOP - gh - 2.5), (7.0, yg1, zt - OLED_GLASS_TOP - gh))
    # 背面元件
    a.box("face", (-6.0, yp1, zt - 22.0), (6.0, yp1 + 1.2, zt - 16.0))
    a.box("speaker", (8.0, yp1, zt - 12.0), (11.0, yp1 + 1.0, zt - 9.0))
    # 4 个焊孔上剪短的针 + 焊点（线从这里往后走）
    zp = zt - OLED_PIN_TOP
    for i in range(4):
        x = -pw / 2 + OLED_PIN_X0 + i * OLED_PIN_PITCH
        a.box("metal", (x - 0.4, yp1, zp - 0.4), (x + 0.4, yp1 + 2.5, zp + 0.4))
    return a.finish("ELEC_OLED")


def _mic(col):
    """INMP441 小板：声孔面（背面）朝上贴顶面，麦克风壳和焊盘朝下。声孔在板中心。"""
    hw = MIC_W / 2
    z1 = MIC_TOP_Z
    z0 = z1 - MIC_PCB_T
    a = _Asm(col)
    pcb = _bx(col, -hw, hw, MIC_Y0, MIC_Y0 + MIC_W, z0, z1, "_e")
    lib.boolean(pcb, _cyl(col, P.MIC["port_d"], z0 - 1, z1 + 1, (0.0, MIC_YC), "Z", 16, "_e"))
    a.add(pcb, "pcb_blue")
    a.box("metal", (-2.4, MIC_YC - 1.9, z0 - 1.1), (2.4, MIC_YC + 1.9, z0))        # MEMS 麦克风壳
    a.box("speaker", (3.0, MIC_YC - 1.0, z0 - 0.6), (4.6, MIC_YC + 1.0, z0))       # 阻容
    # 6 针焊孔在后沿，线从下面焊上往后走
    yp = MIC_Y0 + MIC_W - 1.3
    for i in range(6):
        x = (i - 2.5) * 2.0
        a.box("metal", (x - 0.4, yp - 0.4, z1 - MIC_T), (x + 0.4, yp + 0.4, z0))
    return a.finish("ELEC_麦克风")


def _s6(col):
    servo, horn = lib.mg90s("ELEC_S6_头部上下", _s6_matrix(), col=col, horn=True, horn_angle_deg=S6_HORN_ANGLE)
    return servo, horn


# ------------------------------------------------------------------ 关节
def _empty(name, loc, lock, col, parent=None):
    emp = bpy.data.objects.new(name, None)
    ids = lib._enum_ids(bpy.types.Object, "empty_display_type")
    emp.empty_display_type = lib._pick(ids, "ARROWS", "PLAIN_AXES")
    emp.empty_display_size = 12.0
    emp.rotation_mode = "XYZ"
    emp.lock_rotation = lock
    col.objects.link(emp)
    if parent is not None:
        emp.parent = parent
        emp.matrix_parent_inverse = Matrix.Identity(4)
        emp.location = Vector(loc) - parent.matrix_world.translation
    else:
        emp.location = loc
    bpy.context.view_layer.update()
    return emp


def _parent_keep(ob, emp):
    """挂到关节下并保持世界位置：网格烘进世界坐标、再挪到以关节为原点，本地变换为单位阵。"""
    ob.data.transform(ob.matrix_world)
    ob.data.transform(Matrix.Translation(-emp.matrix_world.translation))
    ob.parent = emp
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = Matrix.Identity(4)


# ------------------------------------------------------------------ 主函数
def build(check=True):
    lib.setup_scene()
    col = lib.collection(COL_NAME, clear=True)
    pan = _empty("NECK_PAN", (P.PAN_AXIS_XY[0], P.PAN_AXIS_XY[1], P.PAN_HORN_TOP_Z), (True, True, False), col)
    tilt = _empty("HEAD_TILT", (0.0, TILT_Y, TILT_Z), (False, True, True), col, parent=pan)

    neck = _neck_bracket(col)
    sleeve = _sleeve(col)
    panel = _panel(col)
    cover = _back_cover(col)
    for ob in (neck, sleeve, cover):
        lib.paint(ob, "shell")
    lib.paint(panel, "face")
    for ob in (neck, sleeve, panel, cover):
        lib.smooth(ob, 35)
    oled = _oled(col)
    mic = _mic(col)
    servo, horn = _s6(col)
    for ob in list(col.objects):
        if ob.name.startswith("_"):
            lib.delete(ob)

    for ob in (neck, horn):
        _parent_keep(ob, pan)
    for ob in (sleeve, panel, cover, servo, oled, mic):
        _parent_keep(ob, tilt)
    bpy.context.view_layer.update()
    out = [neck, sleeve, panel, cover, servo, horn, oled, mic]
    if check:
        print(run_checks(col))
    return out


# ------------------------------------------------------------------ 检查
def _world_bm(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    return bm


def isect_volume(a, b, col):
    """精确布尔 INTERSECT 求相交体积（mm³），在世界坐标副本上做。"""
    objs = []
    for src in (a, b):
        me = src.data.copy()
        me.transform(src.matrix_world)
        o = bpy.data.objects.new("_TMP_isect", me)
        col.objects.link(o)
        objs.append(o)
    mod = objs[0].modifiers.new("isect", "BOOLEAN")
    mod.solver = lib._pick(lib._enum_ids(bpy.types.BooleanModifier, "solver"), "EXACT")
    mod.operation = "INTERSECT"
    mod.object = objs[1]
    for attr in ("use_self", "use_hole_tolerant"):
        if hasattr(mod, attr):
            setattr(mod, attr, True)
    lib.apply_modifiers(objs[0])
    bm = bmesh.new()
    bm.from_mesh(objs[0].data)
    v = abs(bm.calc_volume()) if bm.faces else 0.0
    bm.free()
    for o in objs:
        lib.delete(o)
    return v


def _min_gap(a, b, limit=10.0):
    """两物体最小间隙（顶点到对方表面，两个方向都查）。"""
    from mathutils.bvhtree import BVHTree
    bma, bmb = _world_bm(a), _world_bm(b)
    ta, tb = BVHTree.FromBMesh(bma), BVHTree.FromBMesh(bmb)
    best = None
    for src, dst in ((bma, tb), (bmb, ta)):
        for v in src.verts:
            loc, _n, _i, d = dst.find_nearest(v.co, limit)
            if loc is not None and (best is None or d < best):
                best = d
    hit = bool(ta.overlap(tb))
    bma.free()
    bmb.free()
    return best, hit


def _slide(ob, target, direction, back=0.05, push=0.1):
    """贴合测试：沿 direction 反向退 back 应该不碰，沿 direction 推 push 应该碰上。"""
    base = ob.matrix_world.copy()
    dv = Vector(direction).normalized()
    ob.matrix_world = Matrix.Translation(-dv * back) @ base
    bpy.context.view_layer.update()
    b = lib.overlaps(ob, target)
    ob.matrix_world = Matrix.Translation(dv * push) @ base
    bpy.context.view_layer.update()
    p = lib.overlaps(ob, target)
    ob.matrix_world = base
    bpy.context.view_layer.update()
    return (not b) and p


def run_checks(col=None, vol_tol=0.5):
    col = col or bpy.data.collections[COL_NAME]
    ob = bpy.data.objects.get
    pan, tilt = ob("NECK_PAN"), ob("HEAD_TILT")
    lines = ["[头部] 自检"]
    meshes = [o for o in col.objects if o.type == "MESH" and not o.name.startswith("_")]
    for o in meshes:
        if o.name.startswith("PRINT_"):
            mn, mx = lib.bbox_world(o)
            d = mx - mn
            bm = bmesh.new()
            bm.from_mesh(o.data)
            vol = bm.calc_volume(signed=True)
            bm.free()
            lines.append(f"  {o.name}: 尺寸 {d.x:.1f}×{d.y:.1f}×{d.z:.1f}  体积 {vol / 1000:.2f} cm³  "
                         f"非流形边 {nonmanifold(o)}")

    # 1) 头部内部静态干涉（同一个舵机的壳体和舵盘不算）
    bad, touch = [], 0
    for i, a in enumerate(meshes):
        for b in meshes[i + 1:]:
            if {a.name, b.name} == {"ELEC_S6_头部上下", "ELEC_S6_头部上下_horn"}:
                continue
            if not lib.overlaps(a, b):
                continue
            v = isect_volume(a, b, col)
            if v > vol_tol:
                bad.append(f"{a.name} × {b.name} {v:.1f} mm³")
            else:
                touch += 1
    lines.append(f"  静态：贴合 {touch} 对；干涉 {bad or '无'}")

    # 2) 舵盘贴合：S6 舵盘贴立柱沉槽底（沿 S6 输出轴），S5 舵盘贴底座沉槽底（沿 +Z）
    neck, horn6 = ob("PRINT_头_脖子支架"), ob("ELEC_S6_头部上下_horn")
    lines.append(f"  S6 舵盘贴立柱沉槽底：{_slide(horn6, neck, TILT_SERVO['z_axis'])}")
    tmp = lib.mg90s("_TMP_S5", _s5_matrix(), col=col, horn=True)
    bpy.context.view_layer.update()
    lines.append(f"  S5 舵盘贴底座沉槽底：{_slide(tmp[1], neck, (0, 0, 1))}；"
                 f"底座碰 S5 壳体/凸台={lib.overlaps(tmp[0], neck)}")
    for t in tmp:
        lib.delete(t)

    # 3) 点头扫掠：点头部分 vs 脖子支架 + S6 舵盘（check.py 会把 S6 舵盘排除，这里补查）
    tilt_part = [o for o in tilt.children_recursive if o.type == "MESH"]
    pan_part = [o for o in pan.children if o.type == "MESH"]
    tr = P.HEAD_TILT_RANGE_DEG
    worst, hits, zmin = None, [], (1e9, None)
    for ang in (-tr, -tr / 2, 0.0, tr / 2, tr):
        tilt.rotation_euler.x = math.radians(ang)
        bpy.context.view_layer.update()
        for a in tilt_part:
            for b in pan_part:
                if {a.name, b.name} == {"ELEC_S6_头部上下", "ELEC_S6_头部上下_horn"}:
                    continue
                g, hit = _min_gap(a, b)
                if hit:
                    v = isect_volume(a, b, col)
                    if v > vol_tol:
                        hits.append(f"{a.name} × {b.name} @ {ang:+.1f}° {v:.1f} mm³")
                        continue
                    g = 0.0
                if g is not None and (worst is None or g < worst[0]):
                    worst = (g, a.name, b.name, ang)
            if a.name.startswith("PRINT_"):
                z = min((a.matrix_world @ v.co).z for v in a.data.vertices)
                if z < zmin[0]:
                    zmin = (z, f"{a.name} @ {ang:+.1f}°")
    tilt.rotation_euler.x = 0.0
    bpy.context.view_layer.update()
    lines.append(f"  点头 ±{tr}°：干涉 {hits or '无'}；点头部分离脖子支架/S6 舵盘最小 "
                 + (f"{worst[0]:.2f} mm（{worst[1]} ↔ {worst[2]}，{worst[3]:+.1f}°）" if worst else ">10 mm"))
    lines.append(f"  头壳最低点 z={zmin[0]:.1f}（{zmin[1]}），离机身顶面 {zmin[0] - P.BODY_TOP_Z:.1f} mm；"
                 f"脖子支架底面离机身顶面 {NECK_Z0 - P.BODY_TOP_Z:.1f} mm")
    return "\n".join(lines)
