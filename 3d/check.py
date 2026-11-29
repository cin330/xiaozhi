"""xiaozhi 机器狗 · 全局检查（打印件、静态干涉、运动扫掠、装壳、重量重心、舵机扭矩）

用法（Blender 里，先建好模型）：
    import sys, importlib
    sys.path.insert(0, r"C:\\Users\\mytu\\Desktop\\xiaozhi\\3d")
    import build_robot as B; B.build_all()
    import check; importlib.reload(check)
    r = check.check(verbose=True)          # 返回结构化 dict，同时打印报告、写 3d/check_report.txt
后台运行：blender -b --factory-startup --python check.py（场景里没有模型时先 build_all()）

check(verbose=True, sweep=True, write_report=True, report_path=None, extra_whitelist=None)
  - sweep=False 跳过运动扫掠（快速检查）。
  - extra_whitelist=[(正则, 理由), ...] 临时追加干涉白名单。

白名单怎么加：
  - 干涉：在下面 WHITELIST 里加 (正则, 理由)。正则用 re.search 去匹配 "物体A|物体B"，两种顺序都试，
    命中就不算干涉（报告里仍列出交叠体积和理由）。可以用反向引用，例如同一个舵机的壳体和舵盘。
    零件模块也可以在模块顶层定义 CHECK_WHITELIST = [(正则, 理由), ...]，这里会自动合并，
    不用改 check.py。运动扫掠另有 SWEEP_WHITELIST，同样格式（模块里叫 CHECK_SWEEP_WHITELIST）。
  - 装壳：ENCLOSURE_EXCLUDE (正则, 理由) 完全不查；ENCLOSURE_WHITELIST (正则, 最多伸出 mm, 理由)
    允许按设计伸出机身外形一定距离（模块里叫 CHECK_ENCLOSURE_WHITELIST）。

约定（见 params.py / build_robot.py）：
  - 打印件 PRINT_*，元器件 ELEC_*，临时体 _TMP*；参考集合 REF_* 不参与检查。
  - 腿关节 HIP_左前/右前/左后/右后（绕 X），头部 NECK_PAN（绕 Z）和它的子物体 HEAD_TILT（绕 X）。
    运动的零件 = 关节空物体的全部网格后代。检查结束后关节角恢复成 0。
  - 1 BU = 1 mm；重量、扭矩都是估计值，拿到实物要称重复核。
"""
import importlib
import math
import os
import re
import sys
import time

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import params as P  # noqa: E402

# ================================================================== 可调常数
BED = (220.0, 220.0, 250.0)      # 打印平台 X×Y×Z（mm），零件允许任意摆放方向
VOL_TOL = 0.5                    # 交叠体积 > 这个值（mm³）才算干涉；贴合面体积≈0 不算
BBOX_EPS = 0.01                  # 包围盒粗筛容差（mm）
CLEAR_WARN = 1.0                 # 运动件最小间隙低于这个值（mm）标“注意”
CLEAR_SEARCH = 20.0              # 间隙搜索半径（mm），超出只报 “>20”
SAMPLE_VERTS = 2500              # 算间隙时每个物体最多抽样的顶点数
ENCLOSURE_TOL = 0.05             # 元器件伸出机身外形的容差（mm）
AXIS_TOL_MM, AXIS_TOL_DEG = 0.5, 1.0   # 关节空物体和舵机输出轴的对齐容差

PLA_DENSITY = 1.24               # g/cm³
TPU_DENSITY = 1.21               # g/cm³
INFILL_FACTOR = 0.45             # 有效填充系数：壁 + 内部填充折算成实心的比例，经验估计，不是实测
PRINT_MATERIAL_RULES = [         # (正则, 材料, 密度)；第一条匹配生效，其余按 PLA
    (r"脚垫", "TPU", TPU_DENSITY),
]

# 元器件估计质量（g）：(正则, 质量, 来源/说明)；按物体名从上到下取第一条匹配
ELEC_MASS = [
    (r"^ELEC_S\d_.*_horn$", 0.5, "单臂舵盘 + 螺丝（估计）"),
    (r"^ELEC_S\d_", 13.4, "MG90S 数据手册 13.4 g"),
    (r"电池盒", 7.0, "2 节 18650 塑料电池盒约 7 g（按同系列 3 节盒 10.2 g 推算）"),
    (r"电芯", 92.0, "2 节 18650 每节约 46 g（估计）"),
    (r"保护板", 5.65, "2S 20A 均衡版保护板 5.65 g（商品页）"),
    (r"ESP32", 10.0, "ESP32-S3 N16R8 开发板约 10 g（估计）"),
    (r"喇叭", 25.0, "70×30 腔体喇叭约 25 g（估计）"),
    (r"OLED|屏幕|显示", 5.0, "1.3 寸 OLED 模块约 5 g（估计）"),
    (r"分电板", 15.0, "分电板 V2 + 2 个 1000µF 电容 + 端子约 15 g（估计）"),
    (r"UBEC", 12.0, "6V UBEC 约 12 g（估计）"),
    (r"降压", 5.0, "5V 降压模块约 5 g（估计）"),
    (r"功放|MAX98357", 2.0, "MAX98357A 小板约 2 g（估计）"),
    (r"麦克风|INMP441|MIC", 2.0, "INMP441 小板约 2 g（估计）"),
    (r"开关", 4.0, "KCD1-106 船型开关约 4 g（估计）"),
]
ELEC_UNKNOWN_DENSITY = 0.8       # g/cm³：表里没有的元器件按包围盒体积 × 这个密度估（会标注意）
EXTRA_MASS = [                   # (名称, 质量 g, 世界坐标或 None = 机身几何中心, 说明)
    ("线材和杜邦线", 15.0, None, "估计"),
    ("螺丝和热熔螺母", 6.0, None, "估计"),
]
NOT_ON_ROBOT = [r"^ELEC_星火一号", r"底座"]   # 不计入整机重量的物体（外接底座）

STALL_TORQUE = {"4.8V": 1.8, "6V": 2.2}   # MG90S 堵转扭矩（kg·cm），数据手册
SERVO_SUPPLY = "6V"                       # 舵机实际供电（6V UBEC），“注意”按这一档判断
SAFETY_MIN = 2.0                          # 安全系数低于这个值标“注意”，低于 1 算问题
STABILITY_WARN = 10.0                     # 静态稳定裕度低于这个值（mm）标“注意”，≤0 算问题

# 静态和运动干涉白名单：(正则, 理由)，正则匹配 "A|B"（两种顺序都试）
WHITELIST = [
    (r"^ELEC_(S\d)_[^|]*\|ELEC_\1_[^|]*_horn$", "舵盘套在同一个舵机的花键上，本来就重叠"),
    (r"^ELEC_S[1-4]_[^|]*_horn\|PRINT_腿_", "腿部舵盘埋在腿板沉槽里，顶面贴槽底（设计如此）"),
]
SWEEP_WHITELIST = []

# 元器件装壳检查
ENCLOSURE_EXCLUDE = [            # (正则, 理由)：完全不查
    (r"^ELEC_星火一号", "星火一号放在外接底座里"),
    (r"_horn$", "舵盘在机身外面，装在腿或头部支架里"),
]
ENCLOSURE_WHITELIST = [          # (正则, 最多伸出 mm, 理由)
    (r"^ELEC_S[1-5]_[^_]+$", 3.5, "舵机凸台和外壁/上盖外表面齐平，花键按设计伸出 3.3 mm 插进舵盘"),
    (r"^ELEC_开关", 5.0, "船型开关边框和翘板帽按设计露在后壁外面"),
]

COL_BODY, COL_HEAD, COL_LEGS = "PART_机身", "PART_头部", "PART_腿"
COL_DOCK, COL_ELEC = "PART_底座", "ELEC_元器件"
LEG_KEYS = ("左前", "右前", "左后", "右后")
REPORT_PATH = os.path.join(ROOT, "check_report.txt")
TMP_COL = "_TMP_check"
G_DOWN = Vector((0.0, 0.0, -1.0))


# ================================================================== 网格缓存
class _Geo:
    """一个物体在当前姿态下的世界坐标网格、BVH、包围盒和抽样顶点。"""

    def __init__(self, name, bm):
        bm.normal_update()
        self.name = name
        self.bm = bm
        self.verts = [v.co.copy() for v in bm.verts]
        step = max(1, len(self.verts) // SAMPLE_VERTS)
        self.sample = self.verts[::step]
        self.bvh = BVHTree.FromBMesh(bm)
        if self.verts:
            self.mn = Vector((min(p.x for p in self.verts), min(p.y for p in self.verts), min(p.z for p in self.verts)))
            self.mx = Vector((max(p.x for p in self.verts), max(p.y for p in self.verts), max(p.z for p in self.verts)))
        else:
            self.mn = self.mx = Vector()


class _Cache:
    """本地网格（已应用修改器）只取一次；世界网格按 matrix_world 变化重建。"""

    def __init__(self):
        self.dg = bpy.context.evaluated_depsgraph_get()
        self.local = {}
        self.world = {}

    def local_bm(self, ob):
        bm = self.local.get(ob.name)
        if bm is None:
            bm = bmesh.new()
            try:
                bm.from_object(ob, self.dg)
            except Exception:          # 物体不在依赖图里（例如集合被排除），退回原始网格
                bm.free()
                bm = bmesh.new()
                bm.from_mesh(ob.data)
            self.local[ob.name] = bm
        return bm

    def geo(self, ob):
        key = tuple(round(x, 6) for row in ob.matrix_world for x in row)
        hit = self.world.get(ob.name)
        if hit is not None and hit[0] == key:
            return hit[1]
        if hit is not None:
            hit[1].bm.free()
        bm = self.local_bm(ob).copy()
        bm.transform(ob.matrix_world)
        g = _Geo(ob.name, bm)
        self.world[ob.name] = (key, g)
        return g

    def free(self):
        for bm in self.local.values():
            bm.free()
        for _k, g in self.world.values():
            g.bm.free()
        self.local.clear()
        self.world.clear()


# ================================================================== 小工具
def _f(x, nd=1):
    return f"{x:.{nd}f}"


def _vec(v):
    return "(" + ", ".join(_f(c) for c in v) + ")"


def _enum_ids(owner, prop):
    return [i.identifier for i in owner.bl_rna.properties[prop].enum_items]


def _pick(ids, *prefs):
    for p in prefs:
        if p in ids:
            return p
    return ids[0]


def _in_cols(ob, names):
    """物体是否在这些集合（含子集合）里。"""
    for c in ob.users_collection:
        if c.name in names:
            return True
    for n in names:
        col = bpy.data.collections.get(n)
        if col is not None and ob.name in col.all_objects:
            return True
    return False


def _check_objects():
    out = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH" or not ob.name.startswith(("PRINT_", "ELEC_")):
            continue
        if any(c.name.startswith(("REF_", "_TMP")) for c in ob.users_collection):
            continue
        out.append(ob)
    return sorted(out, key=lambda o: o.name)


def _mesh_desc(ob):
    return [o for o in ob.children_recursive if o.type == "MESH" and not o.name.startswith("_TMP")]


def _bbox_hit(a, b, eps=BBOX_EPS):
    return all(a.mn[i] <= b.mx[i] + eps and b.mn[i] <= a.mx[i] + eps for i in range(3))


def _inside(g, p):
    loc, nor, _i, _d = g.bvh.find_nearest(p)
    return loc is not None and (p - loc).dot(nor) < 0.0


def _contained(outer, inner):
    """inner 整个在 outer 里面（表面不相交时用）：最近面法线判断内外，抽 5 个点投票。"""
    if any(inner.mn[i] < outer.mn[i] - 1e-6 or inner.mx[i] > outer.mx[i] + 1e-6 for i in range(3)):
        return False
    pts = inner.verts[:: max(1, len(inner.verts) // 5)][:5]
    return bool(pts) and sum(_inside(outer, p) for p in pts) * 2 > len(pts)


def _tmp_col():
    col = bpy.data.collections.get(TMP_COL)
    if col is None:
        col = bpy.data.collections.new(TMP_COL)
        bpy.context.scene.collection.children.link(col)
    col.hide_render = True
    return col


def _remove_tmp_col():
    col = bpy.data.collections.get(TMP_COL)
    if col is None:
        return
    for ob in list(col.objects):
        me = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(col)


def _intersect_volume(bm_a, bm_b):
    """在副本上做精确布尔 INTERSECT，返回交叠体积 mm³；失败返回 None。副本用完就删。"""
    col = _tmp_col()
    objs = []
    try:
        for tag, bm in (("a", bm_a), ("b", bm_b)):
            me = bpy.data.meshes.new("_TMP_chk_" + tag)
            bm.to_mesh(me)
            ob = bpy.data.objects.new("_TMP_chk_" + tag, me)
            col.objects.link(ob)
            objs.append(ob)
        mod = objs[0].modifiers.new("_chk", "BOOLEAN")
        mod.solver = _pick(_enum_ids(bpy.types.BooleanModifier, "solver"), "EXACT")
        mod.operation = _pick(_enum_ids(bpy.types.BooleanModifier, "operation"), "INTERSECT")
        mod.object = objs[1]
        for attr in ("use_self", "use_hole_tolerant"):   # 元器件是多个小块拼的“汤”，要开自相交
            if hasattr(mod, attr):
                setattr(mod, attr, True)
        dg = bpy.context.evaluated_depsgraph_get()
        res = bmesh.new()
        res.from_object(objs[0], dg)
        vol = abs(res.calc_volume(signed=True)) if res.faces else 0.0
        res.free()
        return vol
    except Exception as e:  # noqa: BLE001
        print(f"[check] 布尔求交失败：{e}")
        return None
    finally:
        for ob in objs:
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if me.users == 0:
                bpy.data.meshes.remove(me)


def _interfere(ga, gb):
    """返回 None（不接触）或 (方式, 体积)。方式：'相交' 表面相交 / '包含' 一个在另一个里面。"""
    if not _bbox_hit(ga, gb):
        return None
    if ga.bvh.overlap(gb.bvh):
        how = "相交"
    elif _contained(ga, gb) or _contained(gb, ga):
        how = "包含"
    else:
        return None
    return how, _intersect_volume(ga.bm, gb.bm)


def _min_dist(ga, gb, limit=CLEAR_SEARCH):
    """两物体最小间隙（抽样顶点到对方表面的最近距离，两个方向都查）；超出 limit 返回 None。"""
    best = None
    for src, dst in ((ga, gb), (gb, ga)):
        lo = dst.mn - Vector((limit, limit, limit))
        hi = dst.mx + Vector((limit, limit, limit))
        for p in src.sample:
            if lo.x <= p.x <= hi.x and lo.y <= p.y <= hi.y and lo.z <= p.z <= hi.z:
                loc, _n, _i, d = dst.bvh.find_nearest(p, limit)
                if loc is not None and (best is None or d < best):
                    best = d
    return best


def _wl_match(a, b, wl):
    for pat, why in wl:
        if re.search(pat, f"{a}|{b}") or re.search(pat, f"{b}|{a}"):
            return why
    return None


def _module_lists(attr):
    out = []
    for name in ("parts.body", "parts.head", "parts.legs", "parts.dock", "parts.electronics"):
        mod = sys.modules.get(name)
        if mod is not None:
            out += list(getattr(mod, attr, []) or [])
    return out


def _mesh_volume_centroid(bm):
    """体积（带符号）和体心：三角面和原点组成的四面体求和。"""
    vol, acc = 0.0, Vector()
    for la, lb, lc in bm.calc_loop_triangles():
        a, b, c = la.vert.co, lb.vert.co, lc.vert.co
        v = a.dot(b.cross(c)) / 6.0
        vol += v
        acc += v * (a + b + c) / 4.0
    return vol, (acc / vol if abs(vol) > 1e-9 else None)


def _nonmanifold(bm):
    return sum(1 for e in bm.edges if not e.is_manifold)


# ================================================================== 关节
def _joint(name):
    ob = bpy.data.objects.get(name)
    return ob if ob is not None and ob.name in bpy.context.scene.objects else None


def _joints():
    j = {"HIP_" + k: _joint("HIP_" + k) for k in LEG_KEYS}
    j["NECK_PAN"] = _joint("NECK_PAN")
    j["HEAD_TILT"] = _joint("HEAD_TILT")
    return {k: v for k, v in j.items() if v is not None}


_AXIS = {"x": 0, "y": 1, "z": 2}


def _set_pose(pose):
    """pose = {关节物体: (轴 'x'/'z', 角度°)}，未列出的关节不动。"""
    for ob, (ax, deg) in pose.items():
        if ob.rotation_mode in ("QUATERNION", "AXIS_ANGLE"):
            ob.rotation_mode = "XYZ"
        e = ob.rotation_euler.copy()
        e[_AXIS[ax]] = math.radians(deg)
        ob.rotation_euler = e
    bpy.context.view_layer.update()


def _zero_joints(joints):
    for name, ob in joints.items():
        ax = "z" if name == "NECK_PAN" else "x"
        _set_pose({ob: (ax, 0.0)})


def _servo_key(leg):
    return next((k for k in P.SERVOS if leg in k), None)


def _horn_names(servo_prefix, objs):
    """某个舵机（如 'S1'）的舵盘物体名。"""
    pat = re.compile(rf"^ELEC_{servo_prefix}_.*_horn$")
    return {o.name for o in objs if pat.match(o.name)}


# ================================================================== 1 打印件体检
def _print_parts(C, objs, out):
    rows = []
    for ob in objs:
        if not ob.name.startswith("PRINT_"):
            continue
        g = C.geo(ob)
        nm = _nonmanifold(g.bm)
        vol = g.bm.calc_volume(signed=True)
        size = g.mx - g.mn
        fits = all(a <= b + 1e-6 for a, b in zip(sorted(size), sorted(BED)))
        rows.append(dict(name=ob.name, nonmanifold=nm, volume=abs(vol), signed_volume=vol,
                         size=tuple(size), fits=fits))
        if nm:
            out["problems"].append(f"打印件 {ob.name} 有 {nm} 条非流形边")
        if not fits:
            out["problems"].append(f"打印件 {ob.name} 放不进打印平台（{_vec(size)} vs {BED}）")
        if vol < 0:
            out["warnings"].append(f"打印件 {ob.name} 体积为负，法线可能朝内")
    return rows


# ================================================================== 2 静态干涉
def _static(C, objs, wl, out):
    geos = {o.name: C.geo(o) for o in objs}
    names = [o.name for o in objs]
    res = dict(objects=len(objs), pairs=0, bbox_pairs=0, hits=0,
               interferences=[], whitelisted=[], contacts=[], failed=[])
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            res["pairs"] += 1
            ga, gb = geos[a], geos[b]
            if not _bbox_hit(ga, gb):
                continue
            res["bbox_pairs"] += 1
            r = _interfere(ga, gb)
            if r is None:
                continue
            res["hits"] += 1
            how, vol = r
            why = _wl_match(a, b, wl)
            rec = dict(a=a, b=b, how=how, volume=vol, reason=why)
            if vol is None:
                res["failed"].append(rec)
                if why is None:
                    out["warnings"].append(f"静态干涉 {a} × {b}：BVH 命中但布尔求交失败，请人工看")
            elif vol <= VOL_TOL:
                res["contacts"].append(rec)
            elif why:
                res["whitelisted"].append(rec)
            else:
                res["interferences"].append(rec)
                out["problems"].append(f"静态干涉 {a} × {b}：交叠 {_f(vol)} mm³（{how}）")
    return res


# ================================================================== 3 运动扫掠
def _run_checks(C, checks, wl):
    """checks = [(movers, others, 排除名集合)]。
    返回 (干涉列表, 间隙 dict {(A, B): mm}, 白名单列表)。贴合（体积≈0）的间隙记 0。"""
    done = set()
    hits, wled = [], []
    dists = {}
    for movers, others, excl in checks:
        for m in movers:
            gm = C.geo(m)
            for o in others:
                if o is m or o.name in excl:
                    continue
                key = frozenset((m.name, o.name))
                if key in done:
                    continue
                done.add(key)
                go = C.geo(o)
                r = _interfere(gm, go)
                if r is not None:
                    how, vol = r
                    if vol is None or vol > VOL_TOL:
                        why = _wl_match(m.name, o.name, wl)
                        rec = dict(a=m.name, b=o.name, how=how, volume=vol, reason=why)
                        (wled if why else hits).append(rec)
                        continue
                    d = 0.0
                else:
                    d = _min_dist(gm, go)
                if d is not None:
                    dists[(m.name, o.name)] = d
    return hits, dists, wled


def _merge_dists(acc, dists, pose):
    for k, d in dists.items():
        if k not in acc or d < acc[k][0]:
            acc[k] = (d, pose)


def _closest(acc, n=3, only=None):
    """间隙最小的 n 对（only = 只看包含这些物体名之一的对）。"""
    items = [(k, v) for k, v in acc.items() if only is None or k[0] in only or k[1] in only]
    items.sort(key=lambda kv: kv[1][0])
    return [dict(a=k[0], b=k[1], dist=v[0], pose=v[1]) for k, v in items[:n]]


def _fmt_clear(lst):
    if not lst:
        return f">{_f(CLEAR_SEARCH, 0)} mm（搜索半径内没有其他物体）"
    first, rest = lst[0], lst[1:]
    s = f"{_f(first['dist'])} mm（{first['a']} ↔ {first['b']}，{first['pose']}）"
    if rest:
        s += "；其次 " + "，".join(f"{_f(r['dist'])} mm（{r['a']} ↔ {r['b']}）" for r in rest)
    return s


def _summarize_hits(hits):
    """同一对物体在多个姿态干涉时合并成一条：姿态数、最大体积和对应姿态。"""
    agg = {}
    for h in hits:
        k = (h["a"], h["b"])
        g = agg.setdefault(k, dict(a=h["a"], b=h["b"], how=h["how"], n=0, max_volume=None, worst_pose=None, poses=[]))
        g["n"] += 1
        g["poses"].append(h["pose"])
        v = h["volume"]
        if v is not None and (g["max_volume"] is None or v > g["max_volume"]):
            g["max_volume"], g["worst_pose"] = v, h["pose"]
        if g["worst_pose"] is None:
            g["worst_pose"] = h["pose"]
    return list(agg.values())


def _fmt_hit(g):
    vol = "布尔求交失败" if g["max_volume"] is None else f"最大交叠 {_f(g['max_volume'])} mm³"
    return f"{g['a']} × {g['b']}：{g['n']} 个姿态干涉，{vol}（{g['worst_pose']}）"


def _finish_case(r, label, out):
    """一个扫掠工况结束：合并干涉、算最近的几对、登记问题/注意。"""
    r["summary"] = _summarize_hits(r["interferences"])
    r["closest"] = _closest(r.pop("_acc"))
    for g in r["summary"]:
        out["problems"].append(f"运动干涉［{label}］{_fmt_hit(g)}")
    c = r["closest"]
    if c and c[0]["dist"] < CLEAR_WARN:
        out["warnings"].append(f"{label} 最小间隙只有 {_f(c[0]['dist'])} mm（{c[0]['a']} ↔ {c[0]['b']}，{c[0]['pose']}）")


def _record(r, hits, wled, dists, pose):
    r["interferences"] += [dict(h, pose=pose) for h in hits]
    r["whitelisted"] += [dict(h, pose=pose) for h in wled]
    _merge_dists(r["_acc"], dists, pose)


def _sweep_legs(C, objs, joints, wl, out):
    sw = P.LEG_SWING_DEG
    angles = (-sw, -sw / 2, 0.0, sw / 2, sw)
    res = dict(swing=sw, legs={}, combined=None)
    hips = {k: joints.get("HIP_" + k) for k in LEG_KEYS}
    if not any(hips.values()):
        return None
    leg_movers = {k: _mesh_desc(h) for k, h in hips.items() if h is not None}
    leg_excl = {}
    for k in leg_movers:
        sk = _servo_key(k)
        leg_excl[k] = _horn_names(sk.split("_")[0], objs) if sk else set()

    for k, movers in leg_movers.items():
        hip = hips[k]
        mover_set = set(movers)
        others = [o for o in objs if o not in mover_set]
        r = dict(interferences=[], whitelisted=[], excluded=sorted(leg_excl[k]), _acc={})
        for ang in angles:
            _set_pose({hip: ("x", ang)})
            hits, dists, wled = _run_checks(C, [(movers, others, leg_excl[k])], wl)
            _record(r, hits, wled, dists, f"{ang:+.1f}°")
        _set_pose({hip: ("x", 0.0)})
        _finish_case(r, f"腿 {k} 摆动", out)
        res["legs"][k] = r

    # 对角步态：左前+右后同向，右前+左后反向（两种相位都测）
    if len(leg_movers) == 4:
        comb = dict(interferences=[], whitelisted=[], _acc={})
        for sgn in (1, -1):
            pose_d = {hips["左前"]: ("x", sgn * sw), hips["右后"]: ("x", sgn * sw),
                      hips["右前"]: ("x", -sgn * sw), hips["左后"]: ("x", -sgn * sw)}
            _set_pose(pose_d)
            checks = []
            for k, movers in leg_movers.items():
                ms = set(movers)
                checks.append((movers, [o for o in objs if o not in ms], leg_excl[k]))
            hits, dists, wled = _run_checks(C, checks, wl)
            _record(comb, hits, wled, dists, f"左前/右后 {sgn * sw:+.0f}°，右前/左后 {-sgn * sw:+.0f}°")
        _set_pose({h: ("x", 0.0) for h in hips.values()})
        _finish_case(comb, "四腿对角步态", out)
        res["combined"] = comb
    return res


def _sweep_head(C, objs, joints, wl, out):
    pan_j, tilt_j = joints.get("NECK_PAN"), joints.get("HEAD_TILT")
    if pan_j is None:
        return None
    pr, tr = P.HEAD_PAN_RANGE_DEG, P.HEAD_TILT_RANGE_DEG
    pans = (-pr, -pr / 2, 0.0, pr / 2, pr)
    tilts = (-tr, 0.0, tr) if tilt_j is not None else (0.0,)
    sw = P.LEG_SWING_DEG
    front = [joints[n] for n in ("HIP_左前", "HIP_右前") if n in joints]
    leg_states = (0.0, sw, -sw) if front else (0.0,)

    head = _mesh_desc(pan_j)
    head_set = set(head)
    tilt_part = _mesh_desc(tilt_j) if tilt_j is not None else []
    tilt_set = set(tilt_part)
    pan_only = [o for o in head if o not in tilt_set]
    others = [o for o in objs if o not in head_set]
    excl_pan = _horn_names("S5", [o for o in objs if o not in head_set])   # S5 舵盘实际随头转
    excl_tilt = _horn_names("S6", pan_only + others)                       # S6 舵盘实际随点头部分转
    body = [o for o in objs if _in_cols(o, (COL_BODY,))]

    res = dict(pans=pans, tilts=tilts, leg_states=leg_states, movers=[o.name for o in head],
               tilt_movers=[o.name for o in tilt_part], interferences=[], whitelisted=[],
               excluded=sorted(excl_pan | excl_tilt), _acc={})
    for ls in leg_states:
        for pa in pans:
            for ti in tilts:
                pose_d = {pan_j: ("z", pa)}
                if tilt_j is not None:
                    pose_d[tilt_j] = ("x", ti)
                for f in front:
                    pose_d[f] = ("x", ls)
                _set_pose(pose_d)
                checks = [(head, others, excl_pan)]
                if tilt_part and pan_only:
                    checks.append((tilt_part, pan_only, excl_tilt))
                hits, dists, wled = _run_checks(C, checks, wl)
                _record(res, hits, wled, dists, f"pan {pa:+.0f}° tilt {ti:+.0f}° 前腿 {ls:+.0f}°")
    _set_pose({pan_j: ("z", 0.0), **({tilt_j: ("x", 0.0)} if tilt_j is not None else {}),
               **{f: ("x", 0.0) for f in front}})
    body_names = {o.name for o in body}
    res["closest_body"] = _closest(res["_acc"], 1, only=body_names) if body_names else None
    _finish_case(res, "头部转动", out)
    res["body_hit"] = any(g["a"] in body_names or g["b"] in body_names for g in res["summary"])
    cb = res["closest_body"]
    if cb and not res["body_hit"] and cb[0]["dist"] < P.HEAD_MIN_GAP_TO_BODY:
        out["warnings"].append(f"头部离机身最近只有 {_f(cb[0]['dist'])} mm（{cb[0]['a']} ↔ {cb[0]['b']}，"
                               f"{cb[0]['pose']}），小于 HEAD_MIN_GAP_TO_BODY = {P.HEAD_MIN_GAP_TO_BODY} mm")
    return res


def _axis_alignment(joints, out):
    """关节空物体的转轴和舵机输出轴是否在同一条线上。"""
    rows = []

    def one(label, emp, col_idx, origin, z_axis):
        mw = emp.matrix_world
        a = mw.col[col_idx].xyz.normalized()
        o = mw.translation
        s_o, s_z = Vector(origin), Vector(z_axis).normalized()
        ang = math.degrees(a.angle(s_z)) if s_z.length > 0 else 0.0
        ang = abs(min(ang, 180.0 - ang))
        dist = (s_o - o).cross(a).length
        ok = dist <= AXIS_TOL_MM and ang <= AXIS_TOL_DEG
        rows.append(dict(joint=label, offset=dist, angle=ang, ok=ok))
        if not ok:
            out["warnings"].append(f"关节 {label} 转轴和舵机输出轴不重合：偏 {_f(dist)} mm / {_f(ang)}°")

    for k in LEG_KEYS:
        emp, sk = joints.get("HIP_" + k), _servo_key(k)
        if emp is not None and sk:
            s = P.SERVOS[sk]
            one(f"HIP_{k}↔{sk}", emp, 0, s["origin"], s["z_axis"])
    if "NECK_PAN" in joints:
        sk = next((k for k in P.SERVOS if k.startswith("S5")), None)
        if sk:
            s = P.SERVOS[sk]
            one(f"NECK_PAN↔{sk}", joints["NECK_PAN"], 2, s["origin"], s["z_axis"])
    head = sys.modules.get("parts.head")
    ts = getattr(head, "TILT_SERVO", None) if head else None
    if "HEAD_TILT" in joints and ts:
        one("HEAD_TILT↔S6(TILT_SERVO)", joints["HEAD_TILT"], 0, ts["origin"], ts["z_axis"])
    return rows


# ================================================================== 4 元器件装壳
def _outline_protrusion(p):
    """点伸出机身外形多少 mm（俯视圆角矩形 × 高度范围；≤0 表示在里面）。上下边缘倒圆不计。"""
    hw, hl, r = P.BODY_W / 2, P.BODY_L / 2, P.BODY_CORNER_R
    dx, dy = abs(p.x) - (hw - r), abs(p.y) - (hl - r)
    if dx > 0 and dy > 0:
        out_xy = math.hypot(dx, dy) - r
    else:
        out_xy = max(abs(p.x) - hw, abs(p.y) - hl)
    out_z = max(P.BODY_Z0 - p.z, p.z - P.BODY_TOP_Z)
    return max(out_xy, out_z)


def _enclosure(C, objs, joints, out, excl, wl):
    head_set = set(_mesh_desc(joints["NECK_PAN"])) if "NECK_PAN" in joints else set()
    rows, skipped = [], []
    for ob in objs:
        if not ob.name.startswith("ELEC_"):
            continue
        why = next((w for pat, w in excl if re.search(pat, ob.name)), None)
        if why is None and (ob in head_set or _in_cols(ob, (COL_HEAD,))):
            why = "头部里的元器件"
        if why is None and _in_cols(ob, (COL_DOCK,)):
            why = "外接底座"
        if why:
            skipped.append((ob.name, why))
            continue
        g = C.geo(ob)
        worst, wp = -1e9, None
        for p in g.verts:
            d = _outline_protrusion(p)
            if d > worst:
                worst, wp = d, p
        row = dict(name=ob.name, protrusion=worst, at=tuple(wp) if wp else None,
                   bbox=(tuple(g.mn), tuple(g.mx)), ok=True, reason=None)
        if worst > ENCLOSURE_TOL:
            allow = next(((lim, w) for pat, lim, w in wl if re.search(pat, ob.name)), None)
            if allow and worst <= allow[0] + ENCLOSURE_TOL:
                row["reason"] = allow[1]
            else:
                row["ok"] = False
                out["problems"].append(f"元器件 {ob.name} 伸出机身外形 {_f(worst)} mm（最远点 {_vec(wp)}）")
        rows.append(row)
    return dict(rows=rows, skipped=skipped)


# ================================================================== 5 重量和重心
def _elec_mass(ob, g):
    for pat, m, note in ELEC_MASS:
        if re.search(pat, ob.name):
            return m, note, True
    size = g.mx - g.mn
    m = size.x * size.y * size.z / 1000.0 * ELEC_UNKNOWN_DENSITY
    return m, f"表里没有，按包围盒体积 × {ELEC_UNKNOWN_DENSITY} g/cm³ 估", False


def _mass_items(C, objs, out):
    items = []
    for ob in objs:
        if any(re.search(p, ob.name) for p in NOT_ON_ROBOT) or _in_cols(ob, (COL_DOCK,)):
            continue
        g = C.geo(ob)
        vol, cen = _mesh_volume_centroid(g.bm)
        size = g.mx - g.mn
        bbox_c = (g.mn + g.mx) / 2
        if ob.name.startswith("PRINT_"):
            mat, rho = "PLA", PLA_DENSITY
            for pat, mname, d in PRINT_MATERIAL_RULES:
                if re.search(pat, ob.name):
                    mat, rho = mname, d
                    break
            m = abs(vol) / 1000.0 * rho * INFILL_FACTOR
            note = f"{mat} {rho} g/cm³ × 体积 {_f(abs(vol) / 1000.0)} cm³ × 填充 {INFILL_FACTOR}"
            kind = "PRINT"
        else:
            m, note, known = _elec_mass(ob, g)
            kind = "ELEC"
            if not known:
                out["warnings"].append(f"元器件 {ob.name} 没有估计质量，{note}（{_f(m)} g）")
        bb_vol = max(size.x * size.y * size.z, 1e-9)
        if cen is None or vol <= 0 or vol < 0.05 * bb_vol:
            cen = bbox_c
        local_c = ob.matrix_world.inverted() @ cen
        items.append(dict(name=ob.name, ob=ob, kind=kind, mass=m, local_c=local_c, note=note))
    body_c = Vector((0.0, 0.0, P.BODY_Z0 + P.BODY_H / 2))
    for name, m, pos, note in EXTRA_MASS:
        items.append(dict(name=name, ob=None, kind="EXTRA", mass=m,
                          world_c=Vector(pos) if pos is not None else body_c, note=note))
    return items


def _com(items):
    tot, acc = 0.0, Vector()
    for it in items:
        c = it["ob"].matrix_world @ it["local_c"] if it["ob"] is not None else it["world_c"]
        tot += it["mass"]
        acc += it["mass"] * c
    return tot, (acc / tot if tot > 0 else Vector())


def _hull(pts):
    pts = sorted(set((round(p[0], 4), round(p[1], 4)) for p in pts))
    if len(pts) < 3:
        return pts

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
    return lower[:-1] + upper[:-1]      # 逆时针


def _margin(hull, p):
    """点到凸多边形各边的带符号距离最小值（里面为正）。"""
    if len(hull) < 3:
        return None
    best = None
    for i in range(len(hull)):
        a, b = hull[i], hull[(i + 1) % len(hull)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ex, ey)
        if L < 1e-9:
            continue
        d = (ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / L
        best = d if best is None else min(best, d)
    return best


def _contacts(C, joints):
    """站立姿态下每条腿脚底接触点（最低点 0.5 mm 以内的顶点）。"""
    per_leg, allpts = {}, []
    for k in LEG_KEYS:
        hip = joints.get("HIP_" + k)
        if hip is None:
            continue
        verts = [p for o in _mesh_desc(hip) for p in C.geo(o).verts]
        if not verts:
            continue
        zmin = min(p.z for p in verts)
        low = [p for p in verts if p.z < zmin + 0.5]
        cx = sum(p.x for p in low) / len(low)
        cy = sum(p.y for p in low) / len(low)
        per_leg[k] = (cx, cy, zmin)
        allpts += [(p.x, p.y) for p in low]
    return per_leg, _hull(allpts)


def _line_dist(a, b, p):
    ex, ey = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ex, ey)
    return abs(ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / L if L > 1e-9 else None


def _mass_and_com(C, objs, joints, out):
    items = _mass_items(C, objs, out)
    tot, com = _com(items)
    per_leg, hull = _contacts(C, joints)
    res = dict(total_g=tot, com=tuple(com), items=[
        dict(name=i["name"], kind=i["kind"], mass=i["mass"], note=i["note"]) for i in items],
        print_g=sum(i["mass"] for i in items if i["kind"] == "PRINT"),
        elec_g=sum(i["mass"] for i in items if i["kind"] == "ELEC"),
        extra_g=sum(i["mass"] for i in items if i["kind"] == "EXTRA"),
        contacts=per_leg, hull=hull, margin=None, margin_head=None, diag=None)
    if len(hull) >= 3:
        m0 = _margin(hull, com)
        res["margin"] = m0
        worst = (m0, "站立，头朝前")
        pan_j, tilt_j = joints.get("NECK_PAN"), joints.get("HEAD_TILT")
        if pan_j is not None:
            pr, tr = P.HEAD_PAN_RANGE_DEG, P.HEAD_TILT_RANGE_DEG
            for pa in (-pr, 0.0, pr):
                for ti in ((-tr, 0.0, tr) if tilt_j is not None else (0.0,)):
                    pose = {pan_j: ("z", pa)}
                    if tilt_j is not None:
                        pose[tilt_j] = ("x", ti)
                    _set_pose(pose)
                    _t, c = _com(items)
                    m = _margin(hull, c)
                    if m < worst[0]:
                        worst = (m, f"pan {pa:+.0f}° tilt {ti:+.0f}°")
            _set_pose({pan_j: ("z", 0.0), **({tilt_j: ("x", 0.0)} if tilt_j is not None else {})})
        res["margin_head"] = dict(margin=worst[0], pose=worst[1], head_built=pan_j is not None)
        if worst[0] <= 0:
            out["problems"].append(f"重心落在支撑多边形外（{worst[1]}，裕度 {_f(worst[0])} mm）")
        elif worst[0] < STABILITY_WARN:
            out["warnings"].append(f"静态稳定裕度只有 {_f(worst[0])} mm（{worst[1]}）")
        if all(k in per_leg for k in LEG_KEYS):
            d1 = _line_dist(per_leg["左前"], per_leg["右后"], com)
            d2 = _line_dist(per_leg["右前"], per_leg["左后"], com)
            res["diag"] = dict(lf_rr=d1, rf_lr=d2)
    if "NECK_PAN" not in joints:
        out["warnings"].append("头部未建，总重和重心不含头部")
    if not any(_in_cols(o, (COL_BODY,)) for o in objs):
        out["warnings"].append("机身未建，总重和重心不含机身外壳")
    return res, items


# ================================================================== 6 舵机扭矩
def _sf(torque):
    return {v: (t / torque if torque > 1e-9 else float("inf")) for v, t in STALL_TORQUE.items()}


def _flag_sf(label, sf, out):
    s = sf[SERVO_SUPPLY]
    if s < 1.0:
        out["problems"].append(f"{label} 扭矩超过堵转扭矩（{SERVO_SUPPLY} 安全系数 {_f(s)}）")
    elif s < SAFETY_MIN:
        out["warnings"].append(f"{label} 安全系数 {_f(s)}（{SERVO_SUPPLY}），低于 {SAFETY_MIN}")


def _torque(C, joints, mass, items, out):
    res = dict(legs=None, s6=None, s5=None)
    tot_kg = mass["total_g"] / 1000.0
    sw = P.LEG_SWING_DEG
    arms = {}
    for k in LEG_KEYS:
        hip = joints.get("HIP_" + k)
        if hip is None:
            continue
        a_max = 0.0
        for ang in (sw, -sw):
            _set_pose({hip: ("x", ang)})
            verts = [p for o in _mesh_desc(hip) for p in C.geo(o).verts]
            if not verts:
                continue
            low = min(verts, key=lambda p: p.z)
            axis_y = hip.matrix_world.translation.y
            a_max = max(a_max, abs(low.y - axis_y))
        _set_pose({hip: ("x", 0.0)})
        arms[k] = a_max
    if arms:
        arm = max(arms.values())
        cases = []
        for label, share in (("站立四脚支撑（每腿约 1/4 体重）", 4), ("对角两脚支撑（走路，每腿约 1/2 体重）", 2)):
            load = tot_kg / share
            t = load * arm / 10.0
            sf = _sf(t)
            cases.append(dict(case=label, load_g=load * 1000, arm_mm=arm, torque=t, sf=sf))
            _flag_sf(f"腿部舵机［{label}，摆到 {sw}°］", sf, out)
        res["legs"] = dict(arms=arms, cases=cases)

    pan_j, tilt_j = joints.get("NECK_PAN"), joints.get("HEAD_TILT")
    if tilt_j is not None:
        tset = set(_mesh_desc(tilt_j))
        t_items = [i for i in items if i["ob"] in tset]
        if t_items:
            worst = None
            tr = P.HEAD_TILT_RANGE_DEG
            for ti in (-tr, 0.0, tr):
                _set_pose({tilt_j: ("x", ti)})
                m_g, c = _com(t_items)
                o, a = tilt_j.matrix_world.translation, tilt_j.matrix_world.col[0].xyz.normalized()
                lever = abs((c - o).cross(G_DOWN).dot(a))
                t = m_g / 1000.0 * lever / 10.0
                if worst is None or t > worst["torque"]:
                    worst = dict(mass_g=m_g, lever_mm=lever, torque=t, tilt=ti)
            _set_pose({tilt_j: ("x", 0.0)})
            worst["sf"] = _sf(worst["torque"])
            res["s6"] = worst
            _flag_sf("S6 点头舵机", worst["sf"], out)
    if pan_j is not None:
        hset = set(_mesh_desc(pan_j))
        h_items = [i for i in items if i["ob"] in hset]
        if h_items:
            worst = None
            tr = P.HEAD_TILT_RANGE_DEG if tilt_j is not None else 0.0
            for ti in ((-tr, 0.0, tr) if tilt_j is not None else (0.0,)):
                if tilt_j is not None:
                    _set_pose({tilt_j: ("x", ti)})
                m_g, c = _com(h_items)
                o, a = pan_j.matrix_world.translation, pan_j.matrix_world.col[2].xyz.normalized()
                r = c - o
                horiz = (r - a * r.dot(a)).length
                t = m_g / 1000.0 * horiz / 10.0
                if worst is None or t > worst["moment"]:
                    worst = dict(mass_g=m_g, lever_mm=horiz, moment=t, tilt=ti)
            if tilt_j is not None:
                _set_pose({tilt_j: ("x", 0.0)})
            res["s5"] = worst
    return res


# ================================================================== 报告
def _report(out, t0):
    L = []
    n_p, n_w = len(out["problems"]), len(out["warnings"])
    L.append(f"xiaozhi 机器狗 · 全局检查报告    {time.strftime('%Y-%m-%d %H:%M:%S')}    用时 {_f(time.time() - t0)} s")
    L.append(("结论：通过" if n_p == 0 else f"结论：有 {n_p} 个问题") + (f"，另有 {n_w} 条注意" if n_w else ""))
    L.append("模块：" + "｜".join(f"{k} {v}" for k, v in out["modules"].items()))
    if n_p:
        L.append("")
        L.append("问题清单：")
        L += [f"  [问题] {s}" for s in out["problems"]]
    if n_w:
        L.append("注意：")
        L += [f"  [注意] {s}" for s in out["warnings"]]

    # 1
    L.append("")
    L.append(f"一、打印件体检（平台 {BED[0]:.0f}×{BED[1]:.0f}×{BED[2]:.0f}，任意摆放方向）")
    pp = out["print_parts"]
    if not pp:
        L.append("  没有 PRINT_ 物体")
    for r in pp:
        s = r["size"]
        L.append(f"  {r['name']:<22} 非流形边 {r['nonmanifold']:>3}  体积 {_f(r['volume']):>9} mm³  "
                 f"包围盒 {_f(s[0])}×{_f(s[1])}×{_f(s[2])}  {'能放下' if r['fits'] else '放不下'}")
    if pp:
        L.append(f"  合计体积 {_f(sum(r['volume'] for r in pp) / 1000.0)} cm³")

    # 2
    st = out["static"]
    L.append("")
    L.append(f"二、静态干涉（{st['objects']} 个物体，{st['pairs']} 对，包围盒相交 {st['bbox_pairs']} 对，"
             f"BVH 命中 {st['hits']} 对；体积 > {VOL_TOL} mm³ 才算干涉）")
    if not st["interferences"]:
        L.append("  无干涉")
    for r in st["interferences"]:
        L.append(f"  [问题] {r['a']} × {r['b']}：交叠 {_f(r['volume'])} mm³（{r['how']}）")
    for r in st["whitelisted"]:
        L.append(f"  白名单（不计）{r['a']} × {r['b']}：{_f(r['volume'])} mm³ — {r['reason']}")
    for r in st["failed"]:
        L.append(f"  布尔失败 {r['a']} × {r['b']}" + (f"（白名单：{r['reason']}）" if r["reason"] else ""))
    if st["contacts"]:
        L.append(f"  贴合（体积≈0，不算干涉）{len(st['contacts'])} 对："
                 + "；".join(f"{r['a']} × {r['b']}" for r in st["contacts"]))

    # 3
    L.append("")
    L.append("三、运动扫掠")
    sw = out["sweep"]
    if sw is None:
        L.append("  已跳过（sweep=False）")
    else:
        legs = sw["legs"]
        if legs is None:
            L.append("  腿：未建（找不到 HIP_ 空物体）")
        else:
            s = legs["swing"]
            L.append(f"  腿：HIP 角度 {-s}/{-s / 2:.1f}/0/{s / 2:.1f}/{s}°，每条腿的全部后代 vs 其他物体"
                     f"（排除自己的舵盘；间隙列最近的 3 对）")
            for k, r in legs["legs"].items():
                head = "无干涉" if not r["summary"] else f"{len(r['summary'])} 对干涉"
                L.append(f"    {k}：{head}；最小间隙 {_fmt_clear(r['closest'])}")
                L += [f"      [问题] {_fmt_hit(g)}" for g in r["summary"]]
            c = legs["combined"]
            if c is not None:
                head = "无干涉" if not c["summary"] else f"{len(c['summary'])} 对干涉"
                L.append(f"    四腿对角步态（左前+右后同向，右前+左后反向，两种相位）：{head}；最小间隙 {_fmt_clear(c['closest'])}")
                L += [f"      [问题] {_fmt_hit(g)}" for g in c["summary"]]
        hd = sw["head"]
        if hd is None:
            L.append("  头部：未建（找不到 NECK_PAN）")
        else:
            L.append(f"  头部：pan {'/'.join(f'{a:+.0f}' for a in hd['pans'])}° × tilt {'/'.join(f'{a:+.0f}' for a in hd['tilts'])}°"
                     f" × 前腿 {'/'.join(f'{a:+.0f}' for a in hd['leg_states'])}°，共 "
                     f"{len(hd['pans']) * len(hd['tilts']) * len(hd['leg_states'])} 个姿态；运动件 {len(hd['movers'])} 个"
                     f"（点头部分 {len(hd['tilt_movers'])} 个），点头部分另和头部固定部分互查")
            if hd["excluded"]:
                L.append(f"    排除（实际随头一起转的舵盘）：{', '.join(hd['excluded'])}")
            L.append(f"    {'无干涉' if not hd['summary'] else str(len(hd['summary'])) + ' 对干涉'}；"
                     f"最小间隙 {_fmt_clear(hd['closest'])}")
            if hd["closest_body"] is not None:
                cb = "有干涉（见下）" if hd["body_hit"] else _fmt_clear(hd["closest_body"])
                L.append(f"    头部 ↔ 机身最小间隙 {cb}（要求 ≥ HEAD_MIN_GAP_TO_BODY = {P.HEAD_MIN_GAP_TO_BODY} mm）")
            L += [f"      [问题] {_fmt_hit(g)}" for g in hd["summary"]]
        wl_all = []
        if legs is not None:
            for r in legs["legs"].values():
                wl_all += r["whitelisted"]
            if legs["combined"]:
                wl_all += legs["combined"]["whitelisted"]
        if hd is not None:
            wl_all += hd["whitelisted"]
        if wl_all:
            seen = {}
            for h in wl_all:
                seen.setdefault((h["a"], h["b"], h["reason"]), 0)
                seen[(h["a"], h["b"], h["reason"])] += 1
            for (a, b, why), n in seen.items():
                L.append(f"    白名单（不计）{a} × {b}：{n} 个姿态 — {why}")
        if sw["axes"]:
            bad = [r for r in sw["axes"] if not r["ok"]]
            L.append("  关节轴和舵机输出轴：" + ("全部对齐" if not bad else f"{len(bad)} 个不对齐") + "（"
                     + "；".join(f"{r['joint']} 偏 {_f(r['offset'])} mm/{_f(r['angle'])}°" for r in sw["axes"]) + "）")

    # 4
    en = out["enclosure"]
    L.append("")
    L.append(f"四、元器件是否装在壳里（机身外形 {P.BODY_W:.0f}×{P.BODY_L:.0f}×{P.BODY_H:.0f}，俯视圆角 R{P.BODY_CORNER_R:.0f}，"
             f"z {P.BODY_Z0:.0f}–{P.BODY_TOP_Z:.0f}；上下边缘倒圆不计）")
    bad = [r for r in en["rows"] if not r["ok"]]
    L.append(f"  查了 {len(en['rows'])} 个，" + ("全部在外形内" if not bad else f"{len(bad)} 个伸出") +
             (f"；跳过 {len(en['skipped'])} 个（{', '.join(n for n, _w in en['skipped'])}）" if en["skipped"] else ""))
    for r in en["rows"]:
        if not r["ok"]:
            L.append(f"  [问题] {r['name']} 伸出 {_f(r['protrusion'])} mm，最远点 {_vec(r['at'])}")
        elif r["reason"]:
            L.append(f"  按设计伸出 {r['name']} {_f(r['protrusion'])} mm — {r['reason']}")

    # 5
    ms = out["mass"]
    L.append("")
    L.append(f"五、重量和重心（估计：打印件 = 体积 × 密度 × 有效填充 {INFILL_FACTOR}；元器件按估计质量表）")
    L.append(f"  整机约 {_f(ms['total_g'])} g（打印件 {_f(ms['print_g'])} g，元器件 {_f(ms['elec_g'])} g，"
             f"线材螺丝等 {_f(ms['extra_g'])} g），重心 {_vec(ms['com'])} mm")
    big = sorted(ms["items"], key=lambda i: -i["mass"])[:8]
    L.append("  最重的几项：" + "；".join(f"{i['name']} {_f(i['mass'])} g" for i in big))
    if ms["contacts"]:
        L.append("  脚底接触点：" + "；".join(f"{k} ({_f(v[0])}, {_f(v[1])})" for k, v in ms["contacts"].items()))
    if ms["margin"] is None:
        L.append("  支撑多边形：腿未建，算不了稳定裕度")
    else:
        mh = ms["margin_head"]
        head_txt = (f"头转到极限时最小 {_f(mh['margin'])} mm（{mh['pose']}）" if mh.get("head_built")
                    else "头部未建，没算转头")
        L.append(f"  静态稳定裕度（重心投影到四脚接触面凸包边界的最短距离）：站立 {_f(ms['margin'])} mm；{head_txt}")
        if ms["diag"]:
            L.append(f"  对角两脚支撑时重心离支撑线：左前-右后 {_f(ms['diag']['lf_rr'])} mm，"
                     f"右前-左后 {_f(ms['diag']['rf_lr'])} mm（走路时要靠步态动态平衡）")

    # 6
    tq = out["torque"]
    L.append("")
    L.append(f"六、舵机扭矩估算（MG90S 堵转 {STALL_TORQUE['4.8V']} kg·cm@4.8V / {STALL_TORQUE['6V']} kg·cm@6V；"
             f"供电 {SERVO_SUPPLY}；安全系数 < {SAFETY_MIN} 标注意）")
    if tq["legs"] is None:
        L.append("  腿：未建")
    else:
        lg = tq["legs"]
        L.append("  腿：摆到 ±" + str(P.LEG_SWING_DEG) + "° 时脚底最低点到髋轴的水平距离 "
                 + "，".join(f"{k} {_f(v)}" for k, v in lg["arms"].items()) + " mm")
        for c in lg["cases"]:
            L.append(f"    {c['case']}：承重 {_f(c['load_g'])} g × 力臂 {_f(c['arm_mm'])} mm = {_f(c['torque'], 2)} kg·cm，"
                     f"安全系数 {_f(c['sf']['4.8V'])}@4.8V / {_f(c['sf']['6V'])}@6V"
                     + ("  [注意]" if c["sf"][SERVO_SUPPLY] < SAFETY_MIN else ""))
    if tq["s6"] is None:
        L.append("  S6 点头：头部未建")
    else:
        s6 = tq["s6"]
        L.append(f"  S6 点头：点头部分 {_f(s6['mass_g'])} g，重心到点头轴水平距离最大 {_f(s6['lever_mm'])} mm"
                 f"（tilt {s6['tilt']:+.0f}°）= {_f(s6['torque'], 2)} kg·cm，安全系数 {_f(s6['sf']['4.8V'])}@4.8V / "
                 f"{_f(s6['sf']['6V'])}@6V" + ("  [注意]" if s6["sf"][SERVO_SUPPLY] < SAFETY_MIN else ""))
    if tq["s5"] is None:
        L.append("  S5 左右：头部未建")
    else:
        s5 = tq["s5"]
        L.append(f"  S5 左右：重力不产生绕竖轴的扭矩；头部 {_f(s5['mass_g'])} g 的重心离转轴 {_f(s5['lever_mm'])} mm，"
                 f"对输出轴的侧向弯矩约 {_f(s5['moment'], 2)} kg·cm（提示：舵机输出轴不宜长期承受侧向力，"
                 f"支架最好有对侧支撑或轴承）")
    L.append("")
    return "\n".join(L)


# ================================================================== 主函数
def check(verbose=True, sweep=True, write_report=True, report_path=None, extra_whitelist=None):
    """全局检查。返回 dict（键见下），同时打印中文报告并写 3d/check_report.txt。

    返回键：ok, n_problems, n_warnings, problems, warnings, modules, print_parts, static,
            sweep(legs/head/axes), enclosure, mass, torque, report, report_path, time_s
    """
    t0 = time.time()
    bpy.context.view_layer.update()
    joints = _joints()
    _zero_joints(joints)
    objs = _check_objects()
    wl = list(WHITELIST) + _module_lists("CHECK_WHITELIST") + list(extra_whitelist or [])
    swl = wl + list(SWEEP_WHITELIST) + _module_lists("CHECK_SWEEP_WHITELIST")
    excl = list(ENCLOSURE_EXCLUDE)
    enc_wl = list(ENCLOSURE_WHITELIST) + _module_lists("CHECK_ENCLOSURE_WHITELIST")

    out = dict(problems=[], warnings=[])

    def built(col):
        c = bpy.data.collections.get(col)
        return c is not None and any(o.type == "MESH" for o in c.all_objects)
    n_leg = sum(1 for k in LEG_KEYS if "HIP_" + k in joints)
    n_elec = sum(1 for o in objs if o.name.startswith("ELEC_"))
    out["modules"] = {
        "机身": "已建" if built(COL_BODY) else "未建",
        "头部": ("已建" if "NECK_PAN" in joints else "已建（但没有 NECK_PAN）") if built(COL_HEAD) or "NECK_PAN" in joints else "未建",
        "腿": f"已建（{n_leg} 条）" if n_leg else ("已建（没有 HIP_）" if built(COL_LEGS) else "未建"),
        "底座": "已建" if built(COL_DOCK) else "未建",
        "元器件": f"已建（{n_elec} 个）" if n_elec else "未建",
    }

    C = _Cache()
    try:
        out["print_parts"] = _print_parts(C, objs, out)
        out["static"] = _static(C, objs, wl, out)
        if sweep:
            out["sweep"] = dict(legs=_sweep_legs(C, objs, joints, swl, out),
                                head=_sweep_head(C, objs, joints, swl, out),
                                axes=_axis_alignment(joints, out))
        else:
            out["sweep"] = None
        out["enclosure"] = _enclosure(C, objs, joints, out, excl, enc_wl)
        mass, items = _mass_and_com(C, objs, joints, out)
        out["mass"] = mass
        out["torque"] = _torque(C, joints, mass, items, out)
    finally:
        _zero_joints(joints)
        C.free()
        _remove_tmp_col()

    out["n_problems"] = len(out["problems"])
    out["n_warnings"] = len(out["warnings"])
    out["ok"] = out["n_problems"] == 0
    text = _report(out, t0)
    out["report"] = text
    out["time_s"] = time.time() - t0
    path = report_path or REPORT_PATH
    if write_report:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            out["report_path"] = path
        except OSError as e:
            print(f"[check] 写报告失败：{e}")
            out["report_path"] = None
    if verbose:
        print(text)
        if write_report and out.get("report_path"):
            print(f"[check] 报告已写到 {path}")
    return out


if __name__ == "__main__":
    if not any(o.name.startswith(("PRINT_", "ELEC_")) for o in bpy.data.objects):
        import build_robot as _B
        importlib.reload(_B)
        _B.build_all()
    check(verbose=True)
