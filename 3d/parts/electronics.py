"""xiaozhi 机器狗 · 元器件占位模型（集合 "ELEC_元器件"）

在 Blender 里运行：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import params, lib; importlib.reload(params); importlib.reload(lib)
    from parts import electronics; importlib.reload(electronics)
    electronics.build()

约定：
- 尺寸和位置全部取自 params.py。每个元器件都落在 params.LAYOUT 给的包络里，
  只有开关的外框和翘板帽按设计露在后壁（外表面 y = BODY_L/2 = 62）外面。
- 电源链路：电池盒（2S，开口朝下，底板仓门取放电芯）→ 保护板（竖贴后壁）→ 船型开关 →
  6V UBEC（舵机，接分电板 J1）和 5V 降压（ESP32）。不再有充电模块，电芯拆下来在外面充。
- 舵机 S1–S5 按 params.SERVOS 摆放（lib.mg90s，带舵盘）；S6 归头部模块，这里不建。
- 物体名都以 "ELEC_" 开头；一个元器件 = 一个物体，各小零件用不同材质槽上色，颜色取 params.COLORS。
- 只在自己的集合里建、删东西，可以重复运行。
"""
import math
import os
import re
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import lib  # noqa: E402
import params as P  # noqa: E402

COLLECTION = "ELEC_元器件"
_TMP = "_elec_tmp"


# ------------------------------------------------------------------ 拼装工具
class _Asm:
    """把若干小零件拼成一个物体，每个零件保留自己的颜色（按颜色分材质槽）。"""

    def __init__(self, col):
        self.col = col
        self.items = []

    def add(self, ob, color):
        self.items.append((ob, color))
        return ob

    def box(self, color, mn, mx):
        return self.add(lib.box_minmax(_TMP, mn, mx, self.col), color)

    def boxc(self, color, size, center):
        return self.add(lib.box(_TMP, size, center, self.col), color)

    def cyl(self, color, d, h, center, axis="Z", segs=32):
        return self.add(lib.cyl(_TMP, d, h, center, axis, segs, self.col), color)

    def finish(self, name):
        keys = []
        for ob, key in self.items:
            if key not in keys:
                keys.append(key)
            idx = keys.index(key)
            for p in ob.data.polygons:
                p.material_index = idx
        ob = lib.join([o for o, _ in self.items], name)
        _paint_multi(ob, keys)
        return ob


def _paint_multi(ob, keys):
    """材质槽 0 用 lib.paint，其余槽按顺序追加（面上的 material_index 已经设好）。
    lib.paint 里的 materials.clear() 会把所有面的 material_index 清零，所以先记下来，上完色再恢复。"""
    idx = [p.material_index for p in ob.data.polygons]
    lib.paint(ob, keys[0])
    for k in keys[1:]:
        ob.data.materials.append(lib.material(k))
    for p, i in zip(ob.data.polygons, idx):
        p.material_index = i
    lib.smooth(ob, 35)
    return ob


def _usb_c(asm, center, facing, size=None, color="metal"):
    """USB-C 母座：跑道形截面，开口朝 facing（'-X' 或 '+Y'）。size = (宽, 插入深度, 高)。"""
    w, l, h = size or P.ESP32["usb_c"]
    ob = lib.rounded_rect_prism(_TMP, (w, h, l), (0, 0, 0), r_xy=h / 2, segs=6, col=asm.col)
    cols = {"-X": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),     # 本地 X(宽)→Y，Y(高)→Z，Z(深)→X
            "+Y": ((1, 0, 0), (0, 0, -1), (0, 1, 0))}[facing]
    rot = Matrix(cols).transposed().to_4x4()
    ob.data.transform(rot)
    ob.data.transform(Matrix.Translation(Vector(center)))
    return asm.add(ob, color)


def _env(key):
    L = P.LAYOUT[key]
    return Vector(L["min"]), Vector(L["max"])


def _bbox(ob):
    mw = ob.matrix_world
    pts = [mw @ v.co for v in ob.data.vertices]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


# ------------------------------------------------------------------ 舵机
def _servos(col):
    out = []
    for key, s in P.SERVOS.items():
        if key.startswith("S6"):
            continue  # 头部上下舵机归 parts/head.py
        m = lib.servo_matrix(origin=s["origin"], z_axis=s["z_axis"], x_axis=s["x_axis"])
        out += lib.mg90s("ELEC_" + key, m, col, horn=True)
    return out


# ------------------------------------------------------------------ ESP32-S3 开发板
def _esp32(col):
    """板子平放，元件面朝上；USB-C 在 -X 端；天线伸出在 +X 端；排针朝下插杜邦线。"""
    E = P.ESP32
    mn, mx = _env("ESP32")
    pcb_l, pcb_w, pcb_t = E["pcb"]
    x0 = mn.x                                  # PCB 的 -X 边（USB 端）
    x_pcb1 = x0 + pcb_l                        # PCB 的 +X 边
    x_end = x0 + E["total_len"]                # 天线伸出后的最远端
    yc = (mn.y + mx.y) / 2
    z0 = mn.z + E["dupont_below"]              # PCB 底面（58.0）
    z1 = z0 + pcb_t                            # PCB 顶面（59.6）
    a = _Asm(col)

    # PCB（实物是黑色板）
    a.box("face", (x0, yc - pcb_w / 2, z0), (x_pcb1, yc + pcb_w / 2, z1))

    # ESP32-S3-WROOM-1 模组 25.5×18：天线那头伸出板边
    mod_l, mod_w, mod_t = 25.5, 18.0, 0.8
    mx0 = x_end - mod_l
    a.box("face", (mx0, yc - mod_w / 2, z1), (x_end, yc + mod_w / 2, z1 + mod_t))
    can_l, can_w = 17.6, 16.6                  # 屏蔽罩（模组靠排针的一端，天线区不罩）
    a.box("metal", (mx0 + 0.6, yc - can_w / 2, z1 + mod_t), (mx0 + 0.6 + can_l, yc + can_w / 2, z1 + E["module_h"]))

    # 两个 USB-C（元件面，-X 端，口朝 -X），位置取 ESP32_USB_PORTS 的 y、z
    uw, ul, uh = E["usb_c"]
    for _px, py, pz in P.ESP32_USB_PORTS:
        zc = z1 + uh / 2
        if abs(zc - pz) > 0.05:
            print(f"[electronics] 注意：USB-C 中心 z {zc:.2f} 和 ESP32_USB_PORTS 的 {pz:.2f} 不一致")
        _usb_c(a, (x0 + ul / 2, py, zc), "-X")

    # RST / BOOT 按键、RGB 灯、LDO（只为了看得出正反面）
    a.box("speaker", (0.0, yc - 9.6, z1), (3.4, yc - 6.0, z1 + 1.5))
    a.box("speaker", (-5.0, yc - 9.6, z1), (-1.6, yc - 6.0, z1 + 1.5))
    a.boxc("shell", (5.0, 5.0, 1.6), (-14.0, yc + 4.0, z1 + 0.8))
    a.boxc("speaker", (6.5, 3.5, 1.6), (-7.0, yc + 6.5, z1 + 0.8))

    # 2×22 排针：2.54 间距，两排相距 25.4，针朝下；塑料座贴板底。
    # 机身里不插杜邦线：针剪短到塑料座下 pin_stub_below，线直接焊在针上、沿 ±Y 弯出去（板下空间留给线）
    n, pitch = 22, 2.54
    xc = x0 + pcb_l / 2
    plastic = 2.5
    stub = E["pin_stub_below"]
    for sgn in (-1, 1):
        yr = yc + sgn * E["header_pitch_rows"] / 2
        a.box("speaker", (xc - n * pitch / 2, yr - 1.25, z0 - plastic), (xc + n * pitch / 2, yr + 1.25, z0))
        for i in range(n):
            px = xc + (i - (n - 1) / 2) * pitch
            # 剪短的针脚 + 焊点
            a.box("metal", (px - 0.32, yr - 0.32, z0 - plastic - stub), (px + 0.32, yr + 0.32, z0 - plastic))
            # 针在元件面露出的焊点
            a.box("metal", (px - 0.32, yr - 0.32, z1), (px + 0.32, yr + 0.32, z1 + 1.5))
    return a.finish("ELEC_ESP32")


# ------------------------------------------------------------------ 分电板 V2
def _board_color(name):
    if name.startswith("J1"):
        return "pcb_blue"      # KF301 接线端子
    if name.startswith("LED"):
        return "battery"
    return {"C": "speaker", "D": "face", "F": "battery", "R": "shell", "J": "face"}.get(name[0], "speaker")


def _power_board(col):
    ox, oy, oz = P.POWER_BOARD_ORIGIN
    sx, sy, t = P.POWER_BOARD["size"]
    pcb = lib.box_minmax(_TMP, (ox, oy, oz), (ox + sx, oy + sy, oz + t), col)
    hole_d = 3.2   # 安装孔（假设 M3，按 Gerber 复核）
    holes = [lib.cyl(_TMP, hole_d, t + 2, (ox + hx, oy + hy, oz + t / 2), "Z", 24, col)
             for hx, hy in P.POWER_BOARD["holes"]]
    lib.boolean(pcb, holes)
    a = _Asm(col)
    a.add(pcb, "pcb")
    ztop = oz + t
    for name, (cx, cy, dx, dy, h) in P.POWER_BOARD_PARTS.items():
        wx, wy = ox + cx, oy + cy            # 板 x → 世界 x，板 y → 世界 y
        color = _board_color(name)
        m = re.match(r"C(\d+)(?:_C(\d+))?", name)
        if m:                                # 电容画成圆柱；C3_C6 这种是一排 4 个
            cnt = int(m.group(2)) - int(m.group(1)) + 1 if m.group(2) else 1
            along_y = dy >= dx
            length = dy if along_y else dx
            d = min(dx, dy, length / cnt)
            for i in range(cnt):
                off = -length / 2 + (i + 0.5) * length / cnt
                c = (wx, wy + off, ztop + h / 2) if along_y else (wx + off, wy, ztop + h / 2)
                a.cyl(color, d, h, c)
        else:
            a.box(color, (wx - dx / 2, wy - dy / 2, ztop), (wx + dx / 2, wy + dy / 2, ztop + h))
    return a.finish("ELEC_分电板")


# ------------------------------------------------------------------ 喇叭
def _speaker(col):
    """70×30×15 腔体喇叭，振膜（锥面）朝下。"""
    mn, mx = _env("喇叭")
    c, size = (mn + mx) / 2, mx - mn
    body = lib.rounded_rect_prism(_TMP, tuple(size), tuple(c), r_xy=3.0, col=col)
    body.data.materials.append(lib.material("speaker"))
    body.data.materials.append(lib.material("face"))
    # 底面挖一个椭圆锥面：底边 ~55×22，深 4
    depth, d0 = 4.0, size.y - 5.0
    cut = lib.cone(_TMP, d0, d0 * 0.45, depth + 1.0, (0, 0, (depth + 1.0) / 2 - 1.0), "Z", 48, col)
    k = (size.x - 8.0) / d0
    cut.data.transform(Matrix.Translation(Vector((c.x, c.y, mn.z))) @ Matrix.Diagonal((k, 1.0, 1.0, 1.0)))
    for p in cut.data.polygons:
        p.material_index = 1
    lib.boolean(body, cut)
    # 防尘帽
    cap = lib.cyl(_TMP, 10.0, 1.4, (c.x, c.y, mn.z + depth - 0.5), "Z", 32, col)
    for p in cap.data.polygons:
        p.material_index = 1
    ob = lib.join([body, cap], "ELEC_喇叭")
    return _paint_multi(ob, ["speaker", "face"])


# ------------------------------------------------------------------ 电池盒（2S 18650，开口朝下）
def _battery_cells_y():
    """两节电芯中心的 Y（盒子侧壁 + 电芯 + 隔板 + 电芯 + 侧壁 = 盒宽）。"""
    B = P.BATTERY
    mn, mx = _env("电池")
    r = B["cell_d"] / 2
    return (mn.y + B["wall"] + r, mx.y - B["wall"] - r)


def _battery_box(col):
    """塑料电池盒，开口朝下坐在底板上：盒底（1.2 厚）在上面，两节电芯之间一道隔板，两端是弹簧和触点。"""
    B = P.BATTERY
    mn, mx = _env("电池")
    t, e, top, div = B["wall"], B["end_wall"], B["top"], B["divider"]
    box = lib.box_minmax(_TMP, mn, mx, col)
    cav = lib.box_minmax(_TMP, (mn.x + e, mn.y + t, mn.z - 1.0), (mx.x - e, mx.y - t, mx.z - top), col)
    lib.boolean(box, cav)
    a = _Asm(col)
    a.add(box, "face")
    yc = (mn.y + mx.y) / 2
    a.box("face", (mn.x + e - 0.2, yc - div / 2, mn.z + 9.0), (mx.x - e + 0.2, yc + div / 2, mx.z - top + 0.2))  # 隔板
    # 两端的弹簧（Ø7）和平头触点（Ø5）：两节串联，弹簧一节在 -X、一节在 +X
    half = B["cell_len"] / 2
    zc = mn.z + B["cell_d"] / 2
    for i, y in enumerate(_battery_cells_y()):
        for sx in (-1, 1):
            spring = (sx < 0) == (i == 0)
            x0, x1 = sx * half, sx * (mx.x - e + 0.2)
            if not spring:
                x0 = sx * (mx.x - e - 0.8)
            a.cyl("metal", 7.0 if spring else 5.0, abs(x1 - x0), ((x0 + x1) / 2, y, zc), "X", 16)
    return a.finish("ELEC_电池盒")


def _cells(col):
    """两节 18650（Ø18.4×65），轴线沿 X，底面落在盒子开口平面（= 底板内表面，关上仓门时压在仓门上）。"""
    B = P.BATTERY
    mn, _mx = _env("电池")
    d, length = B["cell_d"], B["cell_len"]
    zc = mn.z + d / 2
    a = _Asm(col)
    for i, y in enumerate(_battery_cells_y()):
        a.cyl("battery", d, length - 1.0, (0.0, y, zc), "X", 48)
        sx = 1 if i == 0 else -1                      # 正极凸台
        a.cyl("metal", 7.0, 1.0, (sx * (length / 2 - 0.5), y, zc), "X", 16)
        a.cyl("metal", d - 1.0, 0.5, (-sx * (length / 2 - 0.75), y, zc), "X", 32)
    return a.finish("ELEC_电芯")


def _bms(col):
    """2S 20A 均衡保护板，竖贴后壁：PCB 背面朝墙，元件面朝机身里（-Y）。
    两端的焊盘（B-、B+、P-、P+、中点 B1）离板端 1 mm 以内没有高元件，留给下壳的端部卡槽。"""
    B = P.BMS
    mn, mx = _env("保护板")
    t = B["pcb_t"]
    yf = mx.y - t                                     # 元件面
    zc = (mn.z + mx.z) / 2
    a = _Asm(col)
    a.box("pcb", (mn.x, yf, mn.z), (mx.x, mx.y, mx.z))
    for dx in (-12.0, -3.0):                          # 4 个 MOS 管
        for dz in (-4.6, 4.6):
            a.box("face", (dx - 3.3, yf - 2.3, zc + dz - 3.0), (dx + 3.3, yf, zc + dz + 3.0))
    for dx in (-17.0, 15.0):                          # 两个 430 均衡电阻（上边）
        a.box("face", (dx - 3.2, yf - 0.8, mx.z - 4.6), (dx + 3.2, yf, mx.z - 1.4))
    for dx, dz in ((6.0, 0.0), (10.0, 5.0), (10.0, -5.0), (-8.0, 8.0), (3.0, 8.0)):   # 保护 IC 和小元件
        a.box("face", (dx - 1.5, yf - 1.2, zc + dz - 1.5), (dx + 1.5, yf, zc + dz + 1.5))
    for x, z in ((mn.x + 2.5, mx.z - 3.5), (mn.x + 2.5, mn.z + 3.5), (mx.x - 2.5, zc + 2.8), (mx.x - 2.5, zc - 3.2),
                 (mx.x - 7.0, mn.z + 5.0)):           # 焊盘
        a.box("metal", (x - 1.8, yf - 0.1, z - 1.8), (x + 1.8, yf, z + 1.8))
    return a.finish("ELEC_保护板")


# ------------------------------------------------------------------ 小模块
def _amp(col):
    """MAX98357A 功放板，平放在底板上。"""
    mn, mx = _env("功放")
    c = (mn + mx) / 2
    zt = mn.z + 1.6
    a = _Asm(col)
    a.box("pcb_blue", mn, (mx.x, mx.y, zt))
    a.boxc("face", (3.0, 3.0, 0.9), (c.x, c.y, zt + 0.45))
    a.box("speaker", (c.x - 8.9, mx.y - 2.8, zt), (c.x + 8.9, mx.y - 0.3, mx.z))       # 7 针焊线位（+Y 边）
    a.box("metal", (c.x - 4.0, mn.y + 0.8, zt), (c.x + 4.0, mn.y + 3.0, zt + 0.6))      # 喇叭输出焊盘
    return a.finish("ELEC_功放")


def _buck(col):
    """给 ESP32 的 5V 降压模块（Mini-560 类），竖立在电池盒后面：PCB 在前（贴近电池盒），元件朝 +Y。"""
    mn, mx = _env("5V降压")
    c = (mn + mx) / 2
    yt = mn.y + 1.6                                   # 元件面
    a = _Asm(col)
    a.box("pcb", mn, (mx.x, yt, mx.z))
    a.box("face", (c.x - 3.0, yt, c.z - 3.0), (c.x + 2.0, mx.y - 0.4, c.z + 2.0))      # 电感
    a.boxc("face", (3.0, 1.0, 3.0), (c.x + 6.0, yt + 0.5, c.z))                         # 芯片
    for dx in (-8.0, 7.5):
        a.boxc("speaker", (3.2, 1.6, 1.6), (c.x + dx, yt + 0.8, c.z + 5.0))             # 贴片电容
    for sz in (-1, 1):
        a.box("metal", (mn.x + 1.0, yt, c.z + sz * 7.0 - 0.5), (mx.x - 1.0, yt + 0.4, c.z + sz * 7.0 + 0.5))  # 焊盘排
    return a.finish("ELEC_5V降压")


def _ubec(col):
    """6V UBEC（热缩管包着的小方块），侧立：36 沿 X，8 沿 Y，18 沿 Z。"""
    mn, mx = _env("6V UBEC")
    c, size = (mn + mx) / 2, mx - mn
    a = _Asm(col)
    a.add(lib.rounded_rect_prism(_TMP, tuple(size), tuple(c), r_xy=2.0, col=col), "pcb_blue")
    return a.finish("ELEC_6V_UBEC")


def _switch(col):
    """KCD1-106 船型开关（开关.jpg）：外框贴在后壁外面，机身穿过后壁开孔往里伸 14.8，两片端子再长 8.5；
    长边沿 X，翘板绕 Z 轴左右翘。"""
    S = P.SWITCH
    mn, mx = _env("开关")
    cz = (mn.z + mx.z) / 2
    bw, bh = S["body"]                         # 机身 18.9×12.8
    fw, fh, ft = S["bezel"]                    # 外框 21.2×15×1.8
    y_out = P.BODY_L / 2                       # 后壁外表面 62 = 外框底面
    y_body = y_out - S["depth"]                # 机身里端
    tw, tt = S["term"]
    a = _Asm(col)
    a.box("face", (-bw / 2, y_body, cz - bh / 2), (bw / 2, y_out, cz + bh / 2))     # 机身
    for x in (-S["term_pitch"] / 2, S["term_pitch"] / 2):                          # 端子 4.8×0.8，长 8.5
        a.box("metal", (x - tt / 2, y_body - S["term_len"], cz - tw / 2), (x + tt / 2, y_body, cz + tw / 2))
    a.box("face", (-fw / 2, y_out, cz - fh / 2), (fw / 2, y_out + ft, cz + fh / 2))  # 外框
    rocker = lib.box(_TMP, (fw - 3.0, 2.4, fh - 3.0), (0, 0, 0), col)               # 翘板，绕 Z 斜 8°
    rocker.data.transform(Matrix.Translation((0.0, y_out + ft + 0.6, cz)) @ Matrix.Rotation(math.radians(8), 4, "Z"))
    a.add(rocker, "speaker")
    return a.finish("ELEC_开关")


# ------------------------------------------------------------------ 主函数
_ENVELOPES = {   # 物体名 → LAYOUT 键
    "ELEC_ESP32": "ESP32", "ELEC_分电板": "分电板", "ELEC_喇叭": "喇叭",
    "ELEC_电池盒": "电池", "ELEC_电芯": "电池", "ELEC_保护板": "保护板",
    "ELEC_功放": "功放", "ELEC_5V降压": "5V降压", "ELEC_6V_UBEC": "6V UBEC", "ELEC_开关": "开关",
}


def _envelope_problems(ob):
    key = _ENVELOPES.get(ob.name)
    if key is None:
        return []
    lo, hi = _env(key)
    if key == "分电板":           # LAYOUT 只给了 PCB 本体，元件向上最高 cap_h
        hi = Vector((hi.x, hi.y, hi.z + P.POWER_BOARD["cap_h"]))
    if key == "开关":             # 翘板帽按设计伸出后壁
        hi = Vector((hi.x, P.BODY_L / 2 + 5.0, hi.z))
    mn, mx = _bbox(ob)
    bad = []
    for i, ax in enumerate("xyz"):
        if mn[i] < lo[i] - 1e-3:
            bad.append(f"{ax}min {mn[i]:.2f} < {lo[i]:.2f}")
        if mx[i] > hi[i] + 1e-3:
            bad.append(f"{ax}max {mx[i]:.2f} > {hi[i]:.2f}")
    return bad


def build(verbose=True):
    """重建集合 ELEC_元器件 里的全部元器件占位，返回 {'objects': [...], 'problems': {...}}。"""
    col = lib.collection(COLLECTION, clear=True)
    objs = _servos(col)
    for fn in (_esp32, _power_board, _speaker, _battery_box, _cells, _bms, _amp, _buck, _ubec, _switch):
        objs.append(fn(col))
    problems = {}
    for ob in objs:
        bad = _envelope_problems(ob)
        if bad:
            problems[ob.name] = bad
    # 清理可能残留的临时物体
    for ob in list(col.objects):
        if ob.name.startswith(_TMP):
            lib.delete(ob)
    if verbose:
        print(f"[electronics] {len(objs)} 个物体建在集合 {COLLECTION}")
        print(lib.report(objs))
        if problems:
            for k, v in problems.items():
                print(f"[electronics] 超出包络 {k}: {'; '.join(v)}")
        else:
            print("[electronics] 全部元器件都在 LAYOUT 包络内")
    return {"objects": [o.name for o in objs], "problems": problems}
