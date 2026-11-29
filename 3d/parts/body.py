"""xiaozhi 机器狗 · 机身（集合 PART_机身）

五个 3D 打印件（外观件白色，内部支架浅灰）：
- PRINT_机身下壳：底板 + 四壁（z 22 → 73.6）。腿部舵机的固定筋、上盖角柱、隔板、各元器件的
  限位筋/挡块/立柱、电池仓口和仓门卡块全部和下壳一体打印。
- PRINT_机身上盖：2.4 厚顶板（73.6 → 76）+ 向下的定位唇边（插进下壳内壁，单边间隙 CLEAR）
  + 头部左右舵机 S5 的两根吊装柱 + 两根压住 ESP32 的压指。
- PRINT_机身_电池仓门：底板上电池仓口的盖子，关上后和底板外表面齐平；前面两片舌片搭在底板斜台上，
  后面一个悬臂卡钩卡在电池盒后面的卡块上，不用工具就能开。
- PRINT_机身_分电板托架：盖在喇叭上面的托板（顶面 z=45 = 分电板底面）。
- PRINT_机身_ESP32托架：盖在电池盒上面的“鞍座”，托住 ESP32（PCB 底面 z=58），同时给电池盒限高。

电源链路：电池盒（2 节 18650 串联，开口朝下）→ 保护板（竖贴后壁）→ 船型开关（后壁上部）→
6V UBEC（舵机，接分电板 J1）和 5V 降压（ESP32）。没有充电模块，电芯从仓门取出来在外面充。

电池仓：
- 电池盒（75.8×41.1×19.6，推算尺寸）长边沿 X、开口朝下放在底板上，两端端壁压在底板仓口两端
  各 3.9 宽的边上，所以仓门打开时盒子掉不出去；前后侧壁悬在仓口上，关门时由仓门托着。
- 仓口 x ±34、y -4..37.6（前两角 R4、后两角 R2），比两节电芯的投影（x ±32.5、y -1..37.1）每边都大，
  电芯可以从下面直接取放。仓口后面有一个 12 宽的缺口给仓门卡钩，缺口后沿就是卡块前表面。
- 电池盒限位：两侧是侧壁（0.7）、前面是 ESP32 托架前立柱（0.4）、后面是 5V 降压（0.4）和后腿舵机
  下柱（1.3），上面被 ESP32 托架（底面 z=45，离盒顶 1.0）和分电板（1.0）挡住，盒顶贴 1mm 泡棉。
  机器狗翻过来开仓门时，盒子最多往上窜 1mm 就顶住托架，不会晃也不会掉。
- 仓门（2.4 厚平板，关上后上表面就是电芯底面）：
  前端两片舌片（|x| 13–23）从仓口前沿伸进机身、搭在底板的 45° 斜台上（竖直间隙 0.1）；
  后端一根悬臂卡钩（宽 6、厚 1.0、高约 7）从缺口伸进机身，钩唇搭在卡块的 45° 倒角上（搭接 0.5，竖直间隙 0.1）。
  关门：先把舌片斜着插到斜台上，再按下后端，卡钩被缺口后沿推弯 0.55 后“咔”一声扣上。
  开门：机器狗翻过来，指甲伸进仓门后端的抠手位（卡块下面底板外表面的斜坡凹槽）往外扳，
  45° 退出面把卡钩推弯脱开（拉开力估计 10 N 左右），再把仓门往后一抽、舌片从斜台上滑下来就取下来了。

固定方式（全部用自攻螺丝；M2 底孔 1.8、过孔 2.4，M3 底孔 2.7）：
- 腿部舵机 S1–S4：凸台从侧壁圆孔伸出（孔 Ø12.6，泪滴形平顶），凸台顶面和外壁 |x|=41 齐平。
  安装耳贴在侧壁伸进来的两块筋上：上筋 z 68.9–73.6（下面有两片 45° 加强片，筋底面是 13mm 搭桥），
  下柱从底板一直立到 z 45.3。每个舵机 2 颗 M2 自攻（舵机自带，约 M2×8），从机身内侧往外拧。
- 头部左右舵机 S5：倒挂在上盖下面，凸台穿过上盖 Ø12.6 圆孔、顶面和上盖外表面 z=76 齐平；
  安装耳贴在上盖伸下来的两根吊装柱上，2 颗 M2 自攻（舵机自带）从下往上拧。
- 上盖：四角 4 颗 M2×8 自攻，从上往下拧进下壳角柱（上盖有 Ø4.2 沉孔，螺丝头不露出顶面）。
  走线孔 Ø12 靠 S5 后吊装柱的一侧切平（不切到吊装柱）。
- 分电板托架：前舌 2 颗 M2×8 拧进底板上的两根立柱（功放两侧；前舌中间开口给功放焊线往上走）；
  其余边搭在隔板和侧筋上，两个后角被 ESP32 托架两端前伸的压脚压住。分电板前面两个孔 2 颗 M3×6 自攻
  拧进托架；后面两个孔在电池盒正上方（PCB 底下只有 1mm），不上螺丝。
- ESP32 托架：两端 2 颗 M2×8 拧进电池盒前面、侧壁上的两根立柱。ESP32 开发板没有安装孔：
  托台夹在两排排针之间定 Y，右端挡块定 X（插 USB 时往 +X 推），上盖两根压指（压 USB-C 座和
  模组屏蔽罩，各留 0.4）防止板子翘起。
- 喇叭：后面隔板、两侧侧筋、前面腿部舵机下柱，上面托架压住（贴泡棉）。功放：两侧限位条 + 双面胶。
- 5V 降压：竖立在电池盒后面（x 8–30），两端挡块，前面电池盒、后面 UBEC 托槽。
- 6V UBEC：侧立在两端 U 形托槽里（后面有挡边）。
- 保护板：竖贴后壁，两端插进 L 形卡槽（前面挡边压住板端 0.6，侧面挡住）。
- 船型开关 KCD1-106：从外面压进后壁 19.2×13 开孔，开孔周围内侧减薄到 1.5，卡扣才卡得住。
- 螺丝合计：M2 自攻 ×10 舵机自带（S1–S5），另备 M2×8 自攻 ×8（上盖 4、两个托架各 2），M3×6 自攻 ×2。

打印方向：
- 下壳：底面朝下。侧壁圆孔是泪滴形平顶（顶部 4mm 搭桥），USB / 开关开口顶边是短搭桥，
  腿部舵机上筋下面是 45° 加强片 + 13mm 搭桥，仓门斜台和卡块倒角都是朝上的 45° 斜面，
  其余都从底板或侧壁立起来，不用加支撑。底边 R4 圆角贴床的第一两层会略微下垂（可以接受）。
- 上盖：顶面朝下，唇边、吊装柱、压指都朝上长，不用支撑；沉孔在贴床面。
- 电池仓门：外表面朝下。舌片和钩唇下面都是 45° 斜面，不用支撑；卡钩要反复弯，建议 PETG。
- 分电板托架：顶面（z=45 那面）朝下，平板，不用支撑。
- ESP32 托架：底面朝下，不用支撑。

装配顺序：
1. 下壳空着时装 4 个腿部舵机：舵机往中间偏约 5mm 放下去，再往外推，让凸台穿出侧壁圆孔，
   耳朵贴住筋，从内侧拧 2 颗 M2。螺丝刀从对侧伸过来（先装一侧再装对侧，用短柄或 L 形螺丝刀）。
2. 底层元器件：功放、喇叭（朝下放在格栅上）、电池盒（开口朝下放在仓口上，盒顶贴 1mm 泡棉）、
   5V 降压、UBEC、保护板（插进后壁卡槽）、船型开关（从外面压进后壁开孔）。焊好/接好线。
   保护板是均衡版，要从电池盒两节电芯之间的串联片引一根中点线（B1）。
3. 喇叭顶面贴泡棉，放上分电板托架，前舌 2 颗 M2×8；放上分电板，前两孔 2 颗 M3×6。
4. 放上 ESP32 托架（两端压脚压在分电板托架后角上），两端 2 颗 M2×8。
   ESP32 焊好线后平放在托架上，USB-C 朝 -X 对准侧壁（机器狗右侧）开槽。
5. S5 从下面装进上盖，2 颗 M2 从下往上拧；头部的线从走线孔穿进来；盖上上盖，四角 4 颗 M2×8。
6. 腿装在外面（parts/legs.py），头部装在 S5 舵盘上（parts/head.py）。
7. 翻过来装电芯：两节 18650 放进电池盒（注意正负极），装上仓门。

运行：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import params, lib; importlib.reload(params); importlib.reload(lib)
    import parts.body as m; importlib.reload(m); print(lib.report(m.build()))
干涉检查需要先跑 parts.electronics.build()（和 parts.legs.build()），否则只检查非流形和尺寸。
"""
import math

import bpy
import bmesh
from mathutils import Matrix, Vector

import params as P
import lib

COL_NAME = "PART_机身"

# ------------------------------------------------------------------ 本模块新增常数（待总装合并进 params）
FUSE = 0.4                                  # 内部筋伸进墙/底板的重叠量（避免共面布尔）
INNER_R = P.BODY_CORNER_R - P.WALL          # 5.6 内腔俯视圆角
INNER_EDGE_R = 0.6                          # 内底边小圆角（再大就会顶到贴墙放的电池盒、保护板）
CUT_TOP = 90.0                              # 切割体顶面（随便取一个比机身高的值）

# 上盖
LIP_T, LIP_H = 1.6, 4.0                     # 定位唇边厚、高
LIP_CUT_X, LIP_CUT_Y = 30.0, 37.4           # |x|>30 且 |y|>37.4 的四个角不做唇边（让开腿部舵机上筋和角柱）
LID_SCREW_XY = (35.2, 56.2)                 # 上盖四角螺丝位置（下壳角柱中心）
CORNER_POST_D = 6.0
M2_CB_D = 4.2                               # M2 盘头沉孔直径
LID_CB_DEPTH = 1.4                          # 上盖沉孔深
CORNER_PILOT_DEPTH = 10.0

# 腿部舵机 S1–S4
SERVO_HOLE_D = P.SERVO["boss_d"] + 2 * P.CLEAR   # 12.6
TEARDROP_TOP = 0.6                          # 泪滴孔平顶比圆顶高 0.6（平顶宽约 4mm）
UPPER_RIB_HALF_Y = 8.0                      # 上耳固定筋 Y 方向半宽（含两侧加强片）
GUSSET_Y = (6.5, 8.0)                       # 45° 加强片离舵机中心线的 Y 距离（让开舵机壳体 ±6.1）
SERVO_PILOT_LEN = 5.6                       # 耳朵螺丝底孔深

# 头部左右舵机 S5
PAN_POST_HALF_X = 5.0                       # 吊装柱 X 方向半宽

# 开孔
USB_SLOT = (12.0, 7.0)                      # USB-C 插头外壳开槽（宽 × 高）
USB_SLOT_R = 2.0
SWITCH_PANEL_T = 1.5                        # 船型开关处后壁内侧减薄到 1.5（KCD1-106 面板厚 1.2–2 对应开孔 19.2×13）
SWITCH_POCKET = (24.0, 17.0)                # 减薄区（宽 × 高），比外框 21.2×15 每边大约 1.4
GRILLE_SIZE = (55.0, 22.0)                  # 喇叭格栅区域（跑道形）
GRILLE_HOLE_D = 2.5
GRILLE_PITCH = 4.0                          # 六角排列孔距

# 内部支架：高度
_L = P.LAYOUT
SPK_TOP = _L["喇叭"]["max"][2]                     # 39.4
PB_Z = P.POWER_BOARD_ORIGIN[2]                     # 45.0 分电板 PCB 底面
TRAY_Z0 = SPK_TOP + P.CLEAR                        # 39.8 分电板托架底面（喇叭上方）
WALL_GAP_X = P.INNER_X - P.CLEAR                   # 38.2 活动件到侧壁内表面留 0.4

# 分电板托架（PRINT_机身_分电板托架）
TRAY_Y0 = _L["喇叭"]["min"][1]                     # -39.4 前缘
TRAY_Y_STEP = _L["喇叭"]["max"][1] + 2.0           # -7.4 后缘（搭在隔板上）
TRAY_Y1 = P.POWER_BOARD_ORIGIN[1] + P.POWER_BOARD["size"][1]   # 4.0 = 分电板后缘
TRAY_TONGUE_X, TRAY_TONGUE_Y = 13.9, -46.6         # 前舌（|x| ≤ 13.9，伸到 y=-46.6；两侧是前腿舵机壳体）
TRAY_POSTS = ((-11.5, -44.0), (11.5, -44.0))       # 前舌螺丝立柱（夹在功放和前腿舵机之间）
TRAY_POST_D = 4.6
TRAY_WIRE_NOTCH_X = 5.0                            # 前舌中间开口 |x| ≤ 5：功放 +Y 边的焊线从这里往上走
M3_PILOT_DEPTH = 4.4                               # M3×6：分电板 1.6 + 4.4

# 电池盒（params.LAYOUT["电池"]）和底板电池仓
_BAT = _L["电池"]
BOX_X1 = _BAT["max"][0]                            # 37.9
BOX_Y0, BOX_Y1 = _BAT["min"][1], _BAT["max"][1]    # -2.5 / 38.6
BOX_TOP = _BAT["max"][2]                           # 44.0
BAY_X = 34.0                                       # 仓口 |x| ≤ 34：电芯 ±32.5 再留 1.5；两端各 3.9 托住电池盒端壁
BAY_Y0, BAY_Y1 = -4.0, 37.6                        # 仓口前缘（电池盒前面 1.5，舌片从这里搭上底板）/ 后缘
BAY_R_FRONT, BAY_R_REAR = 4.0, 2.0                 # 仓口俯视圆角（前角大，让开 ESP32 托架前立柱）
LATCH_HALF_X = 6.0                                 # 卡钩缺口半宽
LATCH_Y = 41.0                                     # 卡钩缺口后缘 = 卡块前表面
DOOR_GAP = 0.2                                     # 仓门四周缝隙
TONGUE_X = (13.0, 23.0)                            # 前舌片 |x| 范围
TONGUE_RUN = 2.4                                   # 舌片/斜台 45° 斜面的水平长度
TONGUE_TOP = 28.2                                  # 舌片顶面
TONGUE_GAP = 0.1                                   # 舌片斜面和底板斜台的竖直间隙（= 仓门受力后最多下沉量）
TONGUE_ROOT_Y1 = BOX_Y0 - P.CLEAR                  # -2.9 舌片根部后表面（离电池盒 0.4）
ARM_HALF_X, ARM_T = 3.0, 1.0                       # 卡钩悬臂半宽、厚（宽 6）
ARM_Y1 = LATCH_Y - 0.4                             # 40.6 悬臂后表面
LIP_TIP = LATCH_Y + 0.5                            # 41.5 钩唇伸过卡块前沿 0.5
LATCH_GAP = 0.1                                    # 钩唇和卡块倒角的竖直间隙
CATCH_TOP, CATCH_CHAMFER = 32.4, 0.6               # 卡块顶面、前上角 45° 倒角
CATCH_Y1, CATCH_HALF_X = 44.4, 5.0
SCOOP = (6.0, 4.4, 1.2)                            # 抠手位：半宽、长、最深（卡块下面底板外表面的斜坡凹槽）

# ESP32 托架（PRINT_机身_ESP32托架）
_E = P.ESP32
ESP_X0 = _L["ESP32"]["min"][0]                     # -31.7 PCB 的 USB 端
ESP_X1 = ESP_X0 + _E["pcb"][0]                     # 25.45
ESP_YC = (_L["ESP32"]["min"][1] + _L["ESP32"]["max"][1]) / 2   # 18.5
ESP_PCB_Z = _L["ESP32"]["min"][2] + _E["dupont_below"]         # 58.0
ROW_HALF_W = 1.25                                  # 排针塑料座半宽
ROW_Y = (ESP_YC - _E["header_pitch_rows"] / 2, ESP_YC + _E["header_pitch_rows"] / 2)   # 5.8 / 31.2
SEAT_Y0 = ROW_Y[0] + ROW_HALF_W + P.CLEAR          # 7.45 托台夹在两排排针之间
SEAT_Y1 = ROW_Y[1] - ROW_HALF_W - P.CLEAR          # 29.55
SADDLE_Z0 = PB_Z                                   # 45.0 底面（离电池盒顶 1.0，贴 1mm 泡棉）
SADDLE_BASE_T = 3.0
SADDLE_Y0 = TRAY_Y1 + P.CLEAR                      # 4.4 底板前缘（分电板后面）
SADDLE_Y1 = BOX_Y1 - P.CLEAR                       # 38.2 底板后缘
SADDLE_END_X = 31.5                                # |x| ≥ 31.5 是两端（让开分电板 |x| ≤ 30）
SADDLE_END_Y0 = TRAY_Y_STEP - 1.6                  # -9.0 两端前伸压脚压住分电板托架后角
SADDLE_POST_X0 = 33.0                              # 前立柱 |x| ≥ 33（让开仓口前角）
SADDLE_POST_Y = (-7.3, BOX_Y0 - P.CLEAR)           # 前立柱 y：贴着隔板 → 电池盒前面 0.4
SADDLE_POSTS = tuple((s * (SADDLE_POST_X0 + P.INNER_X) / 2, sum(SADDLE_POST_Y) / 2) for s in (-1, 1))
ESP_STOP_W = 1.8                                   # 右端挡块厚（X）
MODULE_BOTTOM_Z = ESP_PCB_Z + _E["pcb"][2]         # 59.6 模组悬出部分底面
USB_TOP_Z = MODULE_BOTTOM_Z + _E["usb_c"][2]       # 62.8 USB-C 座顶面
CAN_TOP_Z = MODULE_BOTTOM_Z + _E["module_h"]       # 62.9 屏蔽罩顶面
CAN_CENTER = (ESP_X0 + _E["total_len"] - 25.5 + 0.6 + 17.6 / 2, ESP_YC)   # 屏蔽罩中心（和 electronics 一致）

# 后部电源模块限位
AMP_X = _L["功放"]["max"][0]                       # 9.0
_BK, _UB, _BM = _L["5V降压"], _L["6V UBEC"], _L["保护板"]
STOP_H = P.INNER_Z0 + 9.6                          # 34.0 低挡块顶面
GUIDE_H = P.INNER_Z0 + 11.6                        # 36.0 保护板卡槽顶面


# ------------------------------------------------------------------ 小工具
def _bx(col, x0, x1, y0, y1, z0, z1):
    return lib.box_minmax("_c", (min(x0, x1), min(y0, y1), min(z0, z1)),
                          (max(x0, x1), max(y0, y1), max(z0, z1)), col)


def _zcyl(col, d, x, y, z0, z1, segs=24):
    return lib.cyl("_c", d, z1 - z0, (x, y, (z0 + z1) / 2), "Z", segs, col)


def _xcyl(col, d, x0, x1, y, z, segs=16):
    return lib.cyl("_c", d, abs(x1 - x0), ((x0 + x1) / 2, y, z), "X", segs, col)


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


def _yz_prism(col, pts_yz, x0, x1, name="_c"):
    """(y, z) 凸截面沿 X 拉伸成棱柱。"""
    return _skin(name, [[(x, y, z) for y, z in pts_yz] for x in (min(x0, x1), max(x0, x1))], col)


def _rrect_pts(x0, x1, y0, y1, r_front, r_rear, segs=8):
    """俯视圆角矩形 (x, y) 轮廓（逆时针），前（-Y）两角半径 r_front、后（+Y）两角 r_rear。"""
    pts = []
    for (cx, cy), r, a0 in (((x1 - r_front, y0 + r_front), r_front, -90), ((x1 - r_rear, y1 - r_rear), r_rear, 0),
                            ((x0 + r_rear, y1 - r_rear), r_rear, 90), ((x0 + r_front, y0 + r_front), r_front, 180)):
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _z_prism(col, pts_xy, z0, z1, name="_c"):
    return _skin(name, [[(x, y, z) for x, y in pts_xy] for z in (z0, z1)], col)


def _slot(col, w, h, depth, center, axis, r):
    """圆角矩形通孔：axis='X' 时宽沿 Y、高沿 Z；axis='Y' 时宽沿 X、高沿 Z。"""
    ob = lib.rounded_rect_prism("_c", (w, h, depth), (0, 0, 0), r_xy=r, segs=6, col=col)
    cols = ((0, 1, 0), (0, 0, 1), (1, 0, 0)) if axis == "X" else ((1, 0, 0), (0, 0, -1), (0, 1, 0))
    ob.data.transform(Matrix(cols).transposed().to_4x4())
    ob.data.transform(Matrix.Translation(Vector(center)))
    return ob


def _teardrop_pts(r, top, n=28):
    """(y, z) 截面：下面是圆，上面 45° 收成平顶（平顶高 top，相对圆心）。"""
    a0 = math.radians(135)
    pts = []
    for i in range(n + 1):
        a = a0 + math.radians(270) * i / n           # 135° → 405°，经过下方
        pts.append((r * math.cos(a), r * math.sin(a)))
    half = r * math.sqrt(2) - top
    pts += [(half, top), (-half, top)]
    return pts


def _servo_frame(key):
    cfg = P.SERVOS[key]
    return lib.servo_matrix(cfg["origin"], cfg["z_axis"], cfg["x_axis"])


def _leg_servo_geom(key):
    """腿部舵机（输出轴沿 ±X、本地 X 朝下）在世界里的关键尺寸。"""
    S = P.SERVO
    cfg = P.SERVOS[key]
    assert tuple(cfg["x_axis"]) == (0, 0, -1), "腿部舵机约定本地 X 朝下"
    ox, oy, oz = cfg["origin"]
    s = 1 if ox > 0 else -1
    return dict(
        s=s, y0=oy, hz=oz,
        tab_face=abs(ox) + S["tab_z1"],                     # 32.7 耳朵外侧面 |x|
        body_top=oz - S["body_x0"], body_bot=oz - S["body_x1"],   # 68.5 / 45.7
        holes_z=[oz - hx for hx in S["tab_hole_x"]],         # 71.0 / 43.2
        half_w=S["body_w"] / 2,
    )


def nonmanifold(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


def volume(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    v = abs(bm.calc_volume())
    bm.free()
    return v


# ------------------------------------------------------------------ 电池仓几何（下壳和仓门共用）
def _bay_pts(gap=0.0):
    """仓口（gap=0）或仓门（gap=DOOR_GAP）的俯视轮廓。"""
    return _rrect_pts(-(BAY_X - gap), BAY_X - gap, BAY_Y0 + gap, BAY_Y1 - gap,
                      BAY_R_FRONT - gap, BAY_R_REAR - gap)


def _ramp_under(y):
    """底板斜台表面：从仓口前沿 (BAY_Y0, 内底面) 往前 45° 升高。"""
    return P.INNER_Z0 + (BAY_Y0 - y)


def _catch_line(y):
    """卡块前上角 45° 倒角表面。"""
    return CATCH_TOP - CATCH_CHAMFER + (y - LATCH_Y)


def _tongue_quad():
    """仓门舌片的 (y, z) 截面：下面是和斜台平行的 45° 面（竖直间隙 TONGUE_GAP）。"""
    under = lambda y: _ramp_under(y) + TONGUE_GAP    # noqa: E731
    z_root = P.INNER_Z0 - 0.4
    y_root = BAY_Y0 + (P.INNER_Z0 + TONGUE_GAP - z_root)   # 斜面和 z_root 的交点（在门板里面）
    y_tip = BAY_Y0 - TONGUE_RUN
    return [(y_root, z_root), (y_tip, under(y_tip)), (y_tip, TONGUE_TOP), (y_root, TONGUE_TOP)]


def _lip_pts():
    """卡钩钩唇的 (y, z) 截面：下面是和卡块倒角平行的 45° 退出面，上面是 45° 导入面。"""
    under = lambda y: _catch_line(y) + LATCH_GAP     # noqa: E731
    y0 = ARM_Y1 - 0.2
    z_tip = under(LIP_TIP)
    top_tip = z_tip + 0.4
    return [(y0, under(y0)), (LIP_TIP, z_tip), (LIP_TIP, top_tip), (y0, top_tip + (LIP_TIP - y0))]


# ------------------------------------------------------------------ 外形
def _outer(name, col):
    return lib.rounded_rect_prism(name, (P.BODY_W, P.BODY_L, P.BODY_H), (0, 0, P.BODY_Z0 + P.BODY_H / 2),
                                  r_xy=P.BODY_CORNER_R, r_edge=P.BODY_EDGE_R, segs=8, col=col)


# ------------------------------------------------------------------ 下壳
def _leg_servo_features(col):
    adds, cuts = [], []
    xw = P.INNER_X + FUSE                                   # 筋伸进侧壁到 |x| = 39.0
    for key in ("S1_左前腿", "S2_右前腿", "S3_左后腿", "S4_右后腿"):
        g = _leg_servo_geom(key)
        s, y0, tf = g["s"], g["y0"], g["tab_face"]
        z_rib0 = g["body_top"] + P.CLEAR                    # 68.9
        # 上筋：耳朵上端贴着它（z 68.9–73.6）
        adds.append(_bx(col, s * tf, s * xw, y0 - UPPER_RIB_HALF_Y, y0 + UPPER_RIB_HALF_Y, z_rib0, P.BODY_SPLIT_Z))
        # 上筋下面两片 45° 加强片（在舵机壳体两侧），筋底面成了两片之间的搭桥
        zb = z_rib0 + 0.1
        tri = [(s * xw, zb - (xw - tf)), (s * xw, zb), (s * tf, zb)]
        for sy in (-1, 1):
            ya, yb = y0 + sy * GUSSET_Y[0], y0 + sy * GUSSET_Y[1]
            adds.append(_skin("_c", [[(x, y, z) for x, z in tri] for y in (ya, yb)], col))
        # 下柱：耳朵下端贴着它，从底板立到舵机壳体下面 0.4
        adds.append(_bx(col, s * tf, s * xw, y0 - g["half_w"], y0 + g["half_w"],
                        P.INNER_Z0 - FUSE, g["body_bot"] - P.CLEAR))
        # 耳朵两个 M2 自攻底孔（沿 X，从耳朵往侧壁方向）
        for hz in g["holes_z"]:
            cuts.append(_xcyl(col, P.SCREW_M2_HOLE, s * (tf - 0.3), s * (tf + SERVO_PILOT_LEN), y0, hz))
        # 侧壁凸台孔：泪滴形平顶，便于底面朝下打印
        r = SERVO_HOLE_D / 2
        pts = _teardrop_pts(r, r + TEARDROP_TOP)
        xa, xb = s * (P.INNER_X - 0.15), s * (P.BODY_W / 2 + 0.6)
        cuts.append(_skin("_c", [[(x, y0 + py, g["hz"] + pz) for py, pz in pts] for x in (xa, xb)], col))
    return adds, cuts


def _corner_posts(col):
    adds, cuts = [], []
    px, py = LID_SCREW_XY
    for sx in (-1, 1):
        for sy in (-1, 1):
            adds.append(_zcyl(col, CORNER_POST_D, sx * px, sy * py, P.INNER_Z0 - FUSE, P.BODY_SPLIT_Z, 32))
            cuts.append(_zcyl(col, P.SCREW_M2_HOLE, sx * px, sy * py,
                              P.BODY_SPLIT_Z - CORNER_PILOT_DEPTH, P.BODY_SPLIT_Z + 1.0, 16))
    return adds, cuts


def _lower_layer_features(col):
    """隔板、侧筋、立柱、挡块、卡槽。"""
    adds, cuts = [], []
    zf = P.INNER_Z0 - FUSE                      # 24.0：伸进底板
    xw = P.INNER_X + FUSE                       # 39.0：伸进侧壁
    xs = _L["喇叭"]["max"][0] + P.CLEAR         # 35.4：喇叭侧筋内表面（喇叭 |x| ≤ 35）
    c = P.CLEAR

    # 喇叭 / 电池盒之间的隔板（全宽），顶面托住分电板托架
    yb0, yb1 = _L["喇叭"]["max"][1] + 0.2, TRAY_Y_STEP + 0.2                # -9.2 .. -7.2
    adds.append(_bx(col, -xw, xw, yb0, yb1, zf, TRAY_Z0))
    # 喇叭两侧侧筋（也托住分电板托架两边）
    for ya, yb in ((-37.0, -33.0), (-21.0, -17.0)):
        for s in (-1, 1):
            adds.append(_bx(col, s * xs, s * xw, ya, yb, zf, TRAY_Z0))
    # 分电板托架前舌的两根立柱
    for x, y in TRAY_POSTS:
        adds.append(_zcyl(col, TRAY_POST_D, x, y, zf, TRAY_Z0, 24))
        cuts.append(_zcyl(col, P.SCREW_M2_HOLE, x, y, TRAY_Z0 - 8.0, TRAY_Z0 + 1.0, 16))
    # 功放两侧限位条
    for s in (-1, 1):
        adds.append(_bx(col, s * (AMP_X + c), s * (AMP_X + c + 1.2), -57.0, -47.0, zf, P.INNER_Z0 + 2.6))
    # ESP32 托架的两根前立柱（电池盒前面、贴侧壁和隔板），顶面 = 托架底面
    for x, y in SADDLE_POSTS:
        s = 1 if x > 0 else -1
        adds.append(_bx(col, s * SADDLE_POST_X0, s * xw, SADDLE_POST_Y[0], SADDLE_POST_Y[1], zf, SADDLE_Z0))
        cuts.append(_zcyl(col, P.SCREW_M2_HOLE, x, y, SADDLE_Z0 - 8.0, SADDLE_Z0 + 1.0, 16))
    # 仓门舌片的 45° 斜台（仓口前沿往前，后面并进隔板）
    yb = yb1 - 0.4
    ramp = [(BAY_Y0, zf), (BAY_Y0, P.INNER_Z0), (BAY_Y0 - TONGUE_RUN, _ramp_under(BAY_Y0 - TONGUE_RUN)),
            (yb, _ramp_under(BAY_Y0 - TONGUE_RUN)), (yb, zf)]
    for s in (-1, 1):
        adds.append(_yz_prism(col, ramp, s * (TONGUE_X[0] - c), s * (TONGUE_X[1] + c)))
    # 仓门卡钩的卡块（前表面 = 缺口后沿，前上角 45° 倒角）
    catch = [(LATCH_Y, zf), (LATCH_Y, CATCH_TOP - CATCH_CHAMFER), (LATCH_Y + CATCH_CHAMFER, CATCH_TOP),
             (CATCH_Y1, CATCH_TOP), (CATCH_Y1, zf)]
    adds.append(_yz_prism(col, catch, -CATCH_HALF_X, CATCH_HALF_X))
    # 5V 降压（竖立在电池盒后面）两端挡块；外端挡块要低于后腿舵机耳朵（z 40.85）
    bx0, bx1 = _BK["min"][0], _BK["max"][0]
    by0, by1 = _BK["min"][1], _BK["max"][1]
    adds.append(_bx(col, bx0 - c - 1.0, bx0 - c, by0, by1, zf, STOP_H))
    adds.append(_bx(col, bx1 + c, bx1 + c + 1.8, by0, by1, zf, STOP_H))
    # 6V UBEC 两端 U 形托槽：端壁 + 后挡边
    ux, uy0, uy1 = _UB["max"][0], _UB["min"][1], _UB["max"][1]
    for s in (-1, 1):
        adds.append(_bx(col, s * (ux + c), s * (ux + c + 2.0), uy0 - c, uy1 + c + 1.0, zf, STOP_H))
        adds.append(_bx(col, s * (ux - 3.0), s * (ux + c + 0.2), uy1 + c, uy1 + c + 1.0, zf, STOP_H))
    # 保护板（竖贴后壁）两端 L 形卡槽：前挡边压住板端 0.6，侧面挡住板端
    mx, my0 = _BM["max"][0], _BM["min"][1]
    yf = _BM["max"][1] - P.BMS["pcb_t"]          # 元件面（PCB 前表面）
    for s in (-1, 1):
        adds.append(_bx(col, s * (mx - 0.6), s * (mx + 2.2), my0 - c, yf - 0.2, zf, GUIDE_H))
        adds.append(_bx(col, s * (mx + c), s * (mx + 2.2), yf - 0.4, P.INNER_Y + FUSE, zf, GUIDE_H))
    return adds, cuts


def _bay_cuts(col):
    """底板电池仓口 + 卡钩缺口 + 抠手位。"""
    z0, z1 = P.BODY_Z0 - 1.0, P.INNER_Z0 + 0.5
    cuts = [_z_prism(col, _bay_pts(0.0), z0, z1)]
    cuts.append(_bx(col, -LATCH_HALF_X, LATCH_HALF_X, BAY_Y1 - 1.0, LATCH_Y, z0, z1))
    w, ln, dep = SCOOP
    scoop = [(LATCH_Y - 0.2, z0), (LATCH_Y - 0.2, P.BODY_Z0 + dep), (LATCH_Y + ln, P.BODY_Z0), (LATCH_Y + ln, z0)]
    cuts.append(_yz_prism(col, scoop, -w, w))
    return cuts


def _wall_openings(col):
    cuts = []
    xo = P.BODY_W / 2 + 0.6
    yo = P.BODY_L / 2 + 0.6
    # -X 侧壁（机器狗右侧）：ESP32 两个 USB-C
    for _x, y, z in P.ESP32_USB_PORTS:
        x0, x1 = -xo, -(P.INNER_X - 0.6)
        cuts.append(_slot(col, USB_SLOT[0], USB_SLOT[1], x1 - x0, ((x0 + x1) / 2, y, z), "X", USB_SLOT_R))
    # 后壁：船型开关开孔 + 内侧减薄
    y0 = P.INNER_Y - 0.6
    sw = _L["开关"]
    zc = (sw["min"][2] + sw["max"][2]) / 2
    w, h = P.SWITCH["cutout"]
    cuts.append(_bx(col, -w / 2, w / 2, y0, yo, zc - h / 2, zc + h / 2))
    pw, ph = SWITCH_POCKET
    cuts.append(_bx(col, -pw / 2, pw / 2, y0, P.BODY_L / 2 - SWITCH_PANEL_T, zc - ph / 2, zc + ph / 2))
    return cuts


def _in_stadium(x, y, length, height, margin):
    r = height / 2 - margin
    a = length / 2 - height / 2
    dx = max(abs(x) - a, 0.0)
    return dx * dx + y * y <= r * r


def _grille(col):
    cx, cy = P.SPEAKER_GRILLE_CENTER
    d, p = GRILLE_HOLE_D, GRILLE_PITCH
    rh = p * math.sqrt(3) / 2
    gl, gh = GRILLE_SIZE
    cuts = []
    nr, nc = int(gh / 2 / rh) + 1, int(gl / 2 / p) + 1
    for j in range(-nr, nr + 1):
        off = p / 2 if j % 2 else 0.0
        for i in range(-nc - 1, nc + 1):
            x, y = i * p + off, j * rh
            if _in_stadium(x, y, gl, gh, d / 2):
                cuts.append(_zcyl(col, d, cx + x, cy + y, P.BODY_Z0 - 1.0, P.INNER_Z0 + 1.0, 12))
    return cuts


def _lower_shell(col):
    shell = _outer("PRINT_机身下壳", col)
    top = _bx(col, -60, 60, -80, 80, P.BODY_SPLIT_Z, CUT_TOP)
    h = CUT_TOP - P.INNER_Z0
    cavity = lib.rounded_rect_prism("_c", (2 * P.INNER_X, 2 * P.INNER_Y, h), (0, 0, P.INNER_Z0 + h / 2),
                                    r_xy=INNER_R, r_edge=INNER_EDGE_R, segs=8, col=col)
    lib.boolean(shell, [top, cavity])
    adds, cuts = [], []
    for fn in (_leg_servo_features, _corner_posts, _lower_layer_features):
        a, c = fn(col)
        adds += a
        cuts += c
    lib.union(shell, adds)
    cuts += _wall_openings(col)
    cuts += _grille(col)
    cuts += _bay_cuts(col)
    lib.boolean(shell, cuts)
    return shell


# ------------------------------------------------------------------ 电池仓门
def _door(col):
    g = DOOR_GAP
    z0, z1 = P.BODY_Z0, P.INNER_Z0
    door = _z_prism(col, _bay_pts(g), z0, z1, "PRINT_机身_电池仓门")
    adds = [_bx(col, -(LATCH_HALF_X - g), LATCH_HALF_X - g, BAY_Y1 - 1.0, LATCH_Y - g, z0, z1)]   # 后舌（填满卡钩缺口）
    for s in (-1, 1):                                             # 前舌片：根部 + 45° 斜面舌片
        xa, xb = s * TONGUE_X[0], s * TONGUE_X[1]
        adds.append(_bx(col, xa, xb, BAY_Y0 + g, TONGUE_ROOT_Y1, z1 - 0.4, TONGUE_TOP))
        adds.append(_yz_prism(col, _tongue_quad(), xa, xb))
    lip = _lip_pts()
    adds.append(_bx(col, -ARM_HALF_X, ARM_HALF_X, ARM_Y1 - ARM_T, ARM_Y1, z1 - 0.4, lip[3][1]))   # 悬臂
    adds.append(_yz_prism(col, lip, -ARM_HALF_X, ARM_HALF_X))                                   # 钩唇
    lib.union(door, adds)
    return door


# ------------------------------------------------------------------ 上盖
def _lip(col):
    c = P.CLEAR
    z0, z1 = P.BODY_SPLIT_Z - LIP_H, P.BODY_SPLIT_Z + 0.3
    zc, h = (z0 + z1) / 2, z1 - z0
    lip = lib.rounded_rect_prism("_lip", (2 * (P.INNER_X - c), 2 * (P.INNER_Y - c), h), (0, 0, zc),
                                 r_xy=INNER_R - c, segs=8, col=col)
    t = c + LIP_T
    inner = lib.rounded_rect_prism("_c", (2 * (P.INNER_X - t), 2 * (P.INNER_Y - t), h + 2), (0, 0, zc),
                                   r_xy=INNER_R - t, segs=8, col=col)
    cuts = [inner]
    for sx in (-1, 1):
        for sy in (-1, 1):
            cuts.append(_bx(col, sx * LIP_CUT_X, sx * 50, sy * LIP_CUT_Y, sy * 70, z0 - 1, z1 + 1))
    lib.boolean(lip, cuts)
    return lip


def _pan_servo_geom():
    S = P.SERVO
    m = _servo_frame("S5_头部左右")
    assert tuple(P.SERVOS["S5_头部左右"]["z_axis"]) == (0, 0, 1), "S5 约定输出轴朝上"
    w = lambda x, z=0.0: m @ Vector((x, 0.0, z))   # noqa: E731
    by = sorted((w(S["body_x0"]).y, w(S["body_x1"]).y))
    ty = sorted((w(S["tab_x0"]).y, w(S["tab_x1"]).y))
    return dict(m=m, center=w(0.0), tab_top=w(0.0, S["tab_z1"]).z, body_y=by, tab_y=ty,
                holes=[w(hx, S["tab_z1"]) for hx in S["tab_hole_x"]])


def _lid(col):
    lid = _outer("PRINT_机身上盖", col)
    lib.boolean(lid, _bx(col, -60, 60, -80, 80, 0.0, P.BODY_SPLIT_Z))
    adds, cuts = [_lip(col)], []
    zt = P.BODY_TOP_Z
    zs = P.BODY_SPLIT_Z + 0.3

    # S5 吊装柱：前柱贴到前壁唇边，后柱到耳朵末端（后面就是走线孔）
    g = _pan_servo_geom()
    cx = g["center"].x
    hx = PAN_POST_HALF_X
    adds.append(_bx(col, cx - hx, cx + hx, g["tab_y"][0] - 0.25, g["body_y"][0] - P.CLEAR, g["tab_top"], zs))
    adds.append(_bx(col, cx - hx, cx + hx, g["body_y"][1] + P.CLEAR, g["tab_y"][1], g["tab_top"], zs))
    for hp in g["holes"]:
        cuts.append(_zcyl(col, P.SCREW_M2_HOLE, hp.x, hp.y, g["tab_top"] - 0.7, P.BODY_SPLIT_Z + 1.0, 16))
    # S5 凸台孔
    cuts.append(_zcyl(col, SERVO_HOLE_D, cx, g["center"].y, P.BODY_SPLIT_Z - 1.0, zt + 1.0, 48))

    # 压 ESP32 的两根压指：一根横压在两个 USB-C 座上，一根压在模组屏蔽罩上（都留 CLEAR）
    ys = [p[1] for p in P.ESP32_USB_PORTS]
    uw = _E["usb_c"][0]
    adds.append(_bx(col, ESP_X0 + 2.2, ESP_X0 + 6.2, min(ys) - uw / 2 + 2.5, max(ys) + uw / 2 - 2.5,
                    USB_TOP_Z + P.CLEAR, zs))
    adds.append(_zcyl(col, 5.0, CAN_CENTER[0], CAN_CENTER[1], CAN_TOP_Z + P.CLEAR, zs, 24))

    lib.union(lid, adds)

    # 走线孔：靠 S5 后吊装柱那一侧切平，不切到吊装柱
    nc = P.NECK_CABLE_HOLE
    hole = _zcyl(col, nc["d"], nc["center"][0], nc["center"][1], P.BODY_SPLIT_Z - 1.0, zt + 1.0, 32)
    keep = _bx(col, cx - hx - P.CLEAR, cx + hx + P.CLEAR, -100.0, g["tab_y"][1] + P.CLEAR,
               P.BODY_SPLIT_Z - 2.0, zt + 2.0)
    lib.boolean(hole, keep)
    cuts.append(hole)
    # 四角螺丝过孔 + 沉孔
    px, py = LID_SCREW_XY
    for sx in (-1, 1):
        for sy in (-1, 1):
            cuts.append(_zcyl(col, P.SCREW_M2_CLEAR, sx * px, sy * py, P.BODY_SPLIT_Z - 1.0, zt + 1.0, 16))
            cuts.append(_zcyl(col, M2_CB_D, sx * px, sy * py, zt - LID_CB_DEPTH, zt + 1.0, 24))
    lib.boolean(lid, cuts)
    return lid


# ------------------------------------------------------------------ 分电板托架
def _tray(col):
    x = WALL_GAP_X
    tray = _bx(col, -x, x, TRAY_Y0, TRAY_Y_STEP, TRAY_Z0, PB_Z)
    tray.name = "PRINT_机身_分电板托架"
    lib.union(tray, [_bx(col, -TRAY_TONGUE_X, TRAY_TONGUE_X, TRAY_TONGUE_Y, TRAY_Y0 + 0.4, TRAY_Z0, PB_Z)])  # 前舌
    cuts = []
    ox, oy, _oz = P.POWER_BOARD_ORIGIN
    for hx, hy in P.POWER_BOARD["holes"]:
        wx, wy = ox + hx, oy + hy
        if wy < TRAY_Y_STEP:                         # 只有前面两个孔下面有托架（后两个孔在电池盒上方）
            cuts.append(_zcyl(col, P.SCREW_M3_HOLE, wx, wy, PB_Z - M3_PILOT_DEPTH, PB_Z + 1.0, 20))
    for px, py in TRAY_POSTS:
        cuts.append(_zcyl(col, P.SCREW_M2_CLEAR, px, py, TRAY_Z0 - 1.0, PB_Z + 1.0, 16))
        cuts.append(_zcyl(col, M2_CB_D, px, py, PB_Z - 1.6, PB_Z + 1.0, 24))
    # 前舌中间开口（功放焊线往上走），开到厚板前缘为止
    cuts.append(_bx(col, -TRAY_WIRE_NOTCH_X, TRAY_WIRE_NOTCH_X, TRAY_TONGUE_Y - 1.0, TRAY_Y0,
                    TRAY_Z0 - 1.0, PB_Z + 1.0))
    lib.boolean(tray, cuts)
    return tray


# ------------------------------------------------------------------ ESP32 托架
def _saddle(col):
    x = WALL_GAP_X
    z0, z1 = SADDLE_Z0, SADDLE_Z0 + SADDLE_BASE_T
    base = _bx(col, -x, x, SADDLE_Y0, SADDLE_Y1, z0, z1)        # 底板：盖住电池盒顶（限高）
    base.name = "PRINT_机身_ESP32托架"
    adds = []
    for s in (-1, 1):                                            # 两端：往前伸到分电板托架后角 + 前立柱
        adds.append(_bx(col, s * SADDLE_END_X, s * x, SADDLE_END_Y0, SADDLE_Y0 + 0.4, z0, z1))
    c = P.CLEAR
    adds.append(_bx(col, ESP_X0 + c, ESP_X1 - c, SEAT_Y0, SEAT_Y1, z1 - 0.2, ESP_PCB_Z))           # 托台
    adds.append(_bx(col, ESP_X1 + c, ESP_X1 + c + ESP_STOP_W, SEAT_Y0, SEAT_Y1, z1 - 0.2,
                    MODULE_BOTTOM_Z - 0.2))                                                     # 右端挡块
    lib.union(base, adds)
    cuts = []
    for px, py in SADDLE_POSTS:
        cuts.append(_zcyl(col, P.SCREW_M2_CLEAR, px, py, z0 - 1.0, z1 + 1.0, 16))
        cuts.append(_zcyl(col, M2_CB_D, px, py, z1 - 1.0, z1 + 1.0, 24))
    lib.boolean(base, cuts)
    return base


# ------------------------------------------------------------------ 主函数
def build(check=True):
    lib.setup_scene()
    col = lib.collection(COL_NAME, clear=True)
    shell = _lower_shell(col)
    lid = _lid(col)
    door = _door(col)
    tray = _tray(col)
    saddle = _saddle(col)
    for ob in (shell, lid, door):
        lib.paint(ob, "shell")
    for ob in (tray, saddle):
        lib.paint(ob, "body_inner", (0.78, 0.78, 0.74, 1.0))
    out = [shell, lid, door, tray, saddle]
    for ob in out:
        lib.smooth(ob, 35)
    # 清理可能残留的切割体
    for ob in list(col.objects):
        if ob.name.startswith("_"):
            lib.delete(ob)
    bpy.context.view_layer.update()
    if check:
        print(run_checks(col))
    return out


# ------------------------------------------------------------------ 检查
def _world_copy(ob, name, col):
    me = ob.data.copy()
    me.transform(ob.matrix_world)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def isect_volume(a, b, col):
    """精确布尔 INTERSECT 求两物体相交部分的体积（mm³），在副本上做。"""
    ta = _world_copy(a, "_TMP_isect_a", col)
    tb = _world_copy(b, "_TMP_isect_b", col)
    mod = ta.modifiers.new("isect", "BOOLEAN")
    mod.solver = lib._pick(lib._enum_ids(bpy.types.BooleanModifier, "solver"), "EXACT", "MANIFOLD")
    mod.operation = "INTERSECT"
    mod.object = tb
    for attr in ("use_self", "use_hole_tolerant"):
        if hasattr(mod, attr):
            setattr(mod, attr, True)
    lib.apply_modifiers(ta)
    bm = bmesh.new()
    bm.from_mesh(ta.data)
    v = abs(bm.calc_volume())
    bm.free()
    lib.delete(ta)
    lib.delete(tb)
    return v


def _bbox_hit(a, b, tol=0.1):
    amn, amx = lib.bbox_world(a)
    bmn, bmx = lib.bbox_world(b)
    return all(amn[i] <= bmx[i] + tol and bmn[i] <= amx[i] + tol for i in range(3))


def _slide_test(ob, target, direction, d_back=0.05, d_push=0.1):
    """贴合测试：往 direction 反方向退 0.05 应该不碰，往 direction 推 0.1 应该碰上。"""
    base = ob.matrix_world.copy()
    dv = Vector(direction).normalized()
    ob.matrix_world = Matrix.Translation(-dv * d_back) @ base
    back = lib.overlaps(ob, target)
    ob.matrix_world = Matrix.Translation(dv * d_push) @ base
    push = lib.overlaps(ob, target)
    ob.matrix_world = base
    return (not back) and push, back, push


def _moved(ob, vec, fn):
    base = ob.matrix_world.copy()
    ob.matrix_world = Matrix.Translation(Vector(vec)) @ base
    try:
        return fn()
    finally:
        ob.matrix_world = base


def _crop(ob, mn, mx, name, col):
    """物体在包围盒 mn..mx 里的那一块（副本）。"""
    t = _world_copy(ob, name, col)
    lib.boolean(t, lib.box_minmax("_c", mn, mx, col), op="INTERSECT")
    return t


def _poly_margin(poly, pts):
    """凸多边形（逆时针）里，一组点离边界的最小距离（负数 = 在外面）。"""
    best = 1e9
    n = len(poly)
    for px, py in pts:
        for i in range(n):
            (ax, ay), (bx, by) = poly[i], poly[(i + 1) % n]
            ex, ey = bx - ax, by - ay
            ln = math.hypot(ex, ey)
            if ln < 1e-9:
                continue
            best = min(best, (ex * (py - ay) - ey * (px - ax)) / ln)
    return best


def _door_checks(col, lines):
    shell = bpy.data.objects.get("PRINT_机身下壳")
    door = bpy.data.objects.get("PRINT_机身_电池仓门")
    if shell is None or door is None:
        return
    lines.append("  电池仓门：")
    # 齐平：仓门外表面和底板外表面
    dz = min((door.matrix_world @ v.co).z for v in door.data.vertices)
    sz = min((shell.matrix_world @ v.co).z for v in shell.data.vertices)
    lines.append(f"    外表面 z：仓门 {dz:.3f}，底板 {sz:.3f}，高差 {abs(dz - sz):.3f}（受电芯重量最多再下沉 "
                 f"{max(TONGUE_GAP, LATCH_GAP):.2f}，由舌片和卡钩托住）")
    # 有间隙：关闭位置以及左右、前后、往里小位移都不碰底板
    free = {"关闭位置": (0, 0, 0), "左右 ±0.15": (0.15, 0, 0), "左右 -0.15": (-0.15, 0, 0),
            "前后 +0.05": (0, 0.05, 0), "前后 -0.05": (0, -0.05, 0), "往里 +0.1": (0, 0, 0.1)}
    res = {k: _moved(door, v, lambda: lib.overlaps(door, shell)) for k, v in free.items()}
    lines.append("    有间隙（碰底板=False 才对）：" + "，".join(f"{k} {v}" for k, v in res.items()))
    # 能卡住：往外掉 0.05 不碰，掉 0.15 时前舌片和后卡钩都顶到底板
    front = _crop(door, (-40, -10, 20), (40, -2.95, 40), "_TMP_门前", col)
    rear = _crop(door, (-10, 39.0, 24.6), (10, 45, 40), "_TMP_门后", col)
    sink = {}
    for d in (0.05, 0.15):
        sink[d] = [round(_moved(p, (0, 0, -d), lambda p=p: isect_volume(p, shell, col)), 3) for p in (front, rear)]
    lib.delete(front)
    lib.delete(rear)
    ok = sink[0.05] == [0.0, 0.0] and all(v > 0 for v in sink[0.15])
    lines.append(f"    能卡住：往外掉 0.05 → 前舌片/后卡钩和底板相交 {sink[0.05]} mm³；掉 0.15 → {sink[0.15]} mm³ "
                 f"→ {'舌片搭在斜台上、钩唇搭在卡块上' if ok else '有问题!'}")
    # 卡钩：合上时要往前弯多少、前面有多少地方
    bend = LIP_TIP - LATCH_Y + 0.05
    box = bpy.data.objects.get("ELEC_电池盒")
    box_y1 = lib.bbox_world(box)[1].y if box else BOX_Y1
    room = (ARM_Y1 - ARM_T) - box_y1
    arm_len = _lip_pts()[0][1] - P.INNER_Z0
    strain = 1.5 * ARM_T * bend / arm_len ** 2 * 100
    lines.append(f"    卡钩：钩唇搭在卡块倒角上 {LIP_TIP - LATCH_Y:.2f}（45° 退出面），合上/打开时悬臂往前弯约 {bend:.2f}，"
                 f"前面离电池盒 {room:.2f}；悬臂有效长 {arm_len:.1f}、厚 {ARM_T}，弯曲应变约 {strain:.1f}%（PLA ≈2% 上限，建议 PETG）")
    # 电芯能从仓口取出、电池盒掉不出去
    B = P.BATTERY
    r, half = B["cell_d"] / 2, B["cell_len"] / 2
    ys = (BOX_Y0 + B["wall"] + r, BOX_Y1 - B["wall"] - r)
    cell_pts = [(sx * half, y + sy * r) for y in ys for sx in (-1, 1) for sy in (-1, 1)]
    margin = _poly_margin(_bay_pts(0.0), cell_pts)
    lines.append(f"    仓口 {2 * BAY_X:.1f}×{BAY_Y1 - BAY_Y0:.1f}，两节电芯投影 {2 * half:.1f}×{ys[1] - ys[0] + 2 * r:.1f} "
                 f"离仓口边最小 {margin:.2f} → {'电芯能直接取放' if margin >= 0 else '电芯取不出来!'}；"
                 f"电池盒长 {2 * BOX_X1:.1f} > 仓口 {2 * BAY_X:.1f}，两端各压在底板上 {BOX_X1 - BAY_X:.1f}")


# 打印方向：贴床面朝哪边（世界坐标）
PRINT_DOWN = {
    "PRINT_机身下壳": (0, 0, -1),           # 底面朝下
    "PRINT_机身上盖": (0, 0, 1),            # 顶面朝下
    "PRINT_机身_电池仓门": (0, 0, -1),      # 外表面朝下
    "PRINT_机身_分电板托架": (0, 0, 1),     # 顶面朝下
    "PRINT_机身_ESP32托架": (0, 0, -1),     # 底面朝下
}


def overhang_faces(ob, down, bed_tol=0.05, cos_lim=math.cos(math.radians(45)) + 1e-3):
    """按打印方向统计比 45° 还平的朝下面（不含贴床面）：返回总面积和按高度分组的面积。"""
    d = Vector(down).normalized()
    mw = ob.matrix_world
    rot = mw.to_3x3()
    bed = max((mw @ v.co).dot(d) for v in ob.data.vertices)
    total, levels = 0.0, {}
    for f in ob.data.polygons:
        n = (rot @ f.normal).normalized()
        if n.dot(d) > cos_lim:
            c = mw @ f.center
            h = bed - c.dot(d)                    # 离热床的高度
            if h > bed_tol:
                total += f.area
                k = round(h, 1)
                levels[k] = levels.get(k, 0.0) + f.area
    return total, levels


def run_checks(col=None, vol_tol=0.5):
    col = col or bpy.data.collections[COL_NAME]
    prints = [o for o in col.objects if o.name.startswith("PRINT_")]
    lines = ["[机身] 自检"]

    # 1) 尺寸、体积、非流形
    for ob in prints:
        mn, mx = lib.bbox_world(ob)
        d = mx - mn
        lines.append(f"  {ob.name}: 尺寸 {d.x:.1f}×{d.y:.1f}×{d.z:.1f}  z {mn.z:.1f}..{mx.z:.1f}  "
                     f"体积 {volume(ob) / 1000:.1f} cm³  非流形边 {nonmanifold(ob)}")

    # 1b) 可打印性：按打印方向统计悬垂面（>45° 朝下、不在床面上）
    for ob in prints:
        down = PRINT_DOWN.get(ob.name)
        if down is None:
            continue
        total, levels = overhang_faces(ob, down)
        top = sorted(levels.items(), key=lambda kv: -kv[1])[:5]
        lines.append(f"  悬垂 {ob.name}（贴床面朝 {'下' if down[2] < 0 else '上'}）：{total:.0f} mm²；"
                     f"最大几处（离床高度: 面积）" + "，".join(f"{h:.1f}: {a:.0f}" for h, a in top))

    # 2) |x| 最大值（腿板在 |x| 43–49 摆动）
    xmax = max(abs((o.matrix_world @ v.co).x) for o in prints for v in o.data.vertices)
    lines.append(f"  机身 |x| 最大 {xmax:.3f}（要求 ≤ {P.BODY_W / 2:.1f}）{'OK' if xmax <= P.BODY_W / 2 + 1e-3 else '超出!'}")

    # 3) 打印件之间、打印件和元器件之间的真实干涉体积
    elec = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("ELEC_")]
    pairs = [(a, b) for i, a in enumerate(prints) for b in prints[i + 1:]] + [(a, e) for a in prints for e in elec]
    worst, bad = 0.0, []
    touching = 0
    for a, b in pairs:
        if not _bbox_hit(a, b) or not lib.overlaps(a, b):
            continue
        touching += 1
        v = isect_volume(a, b, col)
        worst = max(worst, v)
        if v > vol_tol:
            bad.append(f"{a.name} × {b.name}: {v:.2f} mm³")
    lines.append(f"  干涉：检查 {len(pairs)} 对（{len(elec)} 个 ELEC），贴合/相交 {touching} 对，"
                 f"最大相交体积 {worst:.3f} mm³" + ("" if elec else "（没有 ELEC_ 物体，先跑 electronics.build()）"))
    lines += ["  [干涉] " + s for s in bad] or ["  干涉体积全部 ≤ %.1f mm³" % vol_tol]

    # 4) 舵机安装耳贴合（临时 MG90S，不带舵盘）
    shell = bpy.data.objects.get("PRINT_机身下壳")
    lid = bpy.data.objects.get("PRINT_机身上盖")
    for key in ("S1_左前腿", "S2_右前腿", "S3_左后腿", "S4_右后腿", "S5_头部左右"):
        cfg = P.SERVOS[key]
        m = _servo_frame(key)
        sv = lib.mg90s("_TMP_" + key, m, col=col, horn=False)[0]
        bpy.context.view_layer.update()
        target = lid if key.startswith("S5") else shell
        ok, back, push = _slide_test(sv, target, cfg["z_axis"])
        others = [o for o in prints if o is not target and _bbox_hit(o, sv) and lib.overlaps(o, sv)]
        lines.append(f"  安装耳 {key}: 退 0.05 碰={back}，推 0.1 碰={push} → {'贴合' if ok else '没贴上!'}"
                     + (f"；还碰到 {[o.name for o in others]}" if others else ""))
        lib.delete(sv)

    # 5) 电池仓门
    _door_checks(col, lines)

    # 6) 腿 ±LEG_SWING_DEG 摆动（需要 PART_腿）
    sw = P.LEG_SWING_DEG
    for key in ("左前", "右前", "左后", "右后"):
        emp = bpy.data.objects.get("HIP_" + key)
        if emp is None:
            lines.append("  腿摆动：没有 PART_腿，跳过（先跑 parts.legs.build()）")
            break
        legs = [o for o in (bpy.data.objects.get("PRINT_腿_" + key), bpy.data.objects.get("PRINT_脚垫_" + key)) if o]
        hits = []
        rot0 = emp.rotation_euler.x
        gaps = []
        for ang in (-sw, -sw / 2, 0, sw / 2, sw):
            emp.rotation_euler.x = math.radians(ang)
            bpy.context.view_layer.update()
            for lg in legs:
                gaps.append(min(abs((lg.matrix_world @ v.co).x) for v in lg.data.vertices))
                for b in prints:
                    if _bbox_hit(lg, b, 0.0) and lib.overlaps(lg, b):
                        hits.append((ang, lg.name, b.name))
        emp.rotation_euler.x = rot0
        bpy.context.view_layer.update()
        lines.append(f"  腿摆动 {key}: ±{sw}° 碰机身 {hits or '无'}；腿离中线最小 {min(gaps):.2f}，"
                     f"离机身最外 {min(gaps) - xmax:.2f}")
    return "\n".join(lines)
