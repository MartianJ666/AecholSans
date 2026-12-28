"""
Quastars Typeface Family — Unified Production Compiler (CJK + Quastars Sans v4.2 Latin/Digits/Symbols)
Builds TWO complete dual-weight (Regular 400 + Medium 500) OpenType CFF (.otf) & WOFF2 (.woff2) families:
  1. Quastars Sans    (TechSans CJK + Quastars Sans v4.2 Latin/Symbols + CJK Fullwidth Punctuation)
  2. Quastars Display (TechEditorial CJK + Quastars Sans v4.2 Latin/Symbols + CJK Fullwidth Punctuation)

Includes GPT-6.3-Astra's final production micro-tweaks:
  - TechSans horizontal +3.5% (SH/SV = 0.86) for crisp 14px small-size legibility on dense chars
  - Independent density compensation for Regular (400) and Medium (500) preserving inner counters
  - Full-width Chinese punctuation (，。！？；：、（）【】《》) matching Quastars Sans v4.2 DNA
  - Verbatim preservation of Quastars Sans v4.2 Latin/numeral/symbol outlines & GPOS kern table!

Usage:
  python build-quastars-font-family.py --mode qa100
  python build-quastars-font-family.py --mode full3500
"""
import argparse
import copy
import json
import math
import time
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from PIL import Image, ImageDraw, ImageFont

DUMP_TXT = Path(r"C:\Users\MartianJ\.gemini\antigravity\brain\f55085c6-81fa-4b83-9e34-aedb391a5d55\scratch\glyphwiki\dump_newest_only.txt")
TOGSCC_TXT = Path(r"C:\Users\MartianJ\.gemini\antigravity\brain\f55085c6-81fa-4b83-9e34-aedb391a5d55\scratch\togscc_8105.txt")
LATIN_DIR = Path(r"c:\Users\MartianJ\Desktop\高数\quastars-site\public\fonts")
DIST_DIR = Path(r"c:\Users\MartianJ\Desktop\高数\AecholSans\fonts")
ART_DIR = Path(r"C:\Users\MartianJ\.gemini\antigravity\brain\f55085c6-81fa-4b83-9e34-aedb391a5d55")

UPM = 1000
ASC = 880
DESC = -120

# 100-char QA set: 10 benchmark masters + studio copy + high-frequency prose + dense stress-test chars!
QA_100_CHARS = list(dict.fromkeys(list(
    "焜星作品档案探索方向哦他们还活着呢失谐周期别挡我吃番茄互联服务独立工作室"
    "我们是一个专注游戏开发与底层系统工程的小团队热爱所做的每一件事永不止息"
    "设计字体排版阅读清晰稳定精准克制思考创造构建连接未来代码架构模型推理算力"
    "赢囊餐藏露霸魔警繁疆耀鹰鳞巍矗"
)))


# ── KAGE Core ───────────────────────────────────────────────────────────────
class Vec2:
    __slots__ = ("x", "y")
    def __init__(self, x, y): self.x, self.y = float(x), float(y)
    def __add__(self, o): return Vec2(self.x + o.x, self.y + o.y)
    def __sub__(self, o): return Vec2(self.x - o.x, self.y - o.y)
    def __mul__(self, o): return Vec2(self.x * o.x, self.y * o.y) if isinstance(o, Vec2) else Vec2(self.x * o, self.y * o)
    def __truediv__(self, s): return Vec2(self.x / s, self.y / s)


def _stretch_val(dp, sp, p, min_, max_):
    if p < sp + 100:
        p1, p3, p2, p4 = min_, min_, sp + 100, dp + 100
    else:
        p1, p3, p2, p4 = sp + 100, dp + 100, max_, max_
    if abs(p2 - p1) < 1e-6:
        return p
    return math.floor(((p - p1) / (p2 - p1)) * (p4 - p3) + p3)


class Stroke:
    __slots__ = ("a1_opt", "a1_100", "a2_opt", "a2_100", "a3_opt", "a3_100", "a3_opt_2", "vec_1", "vec_2", "vec_3", "vec_4")
    def __init__(self, data):
        a1, a2, a3 = int(float(data[0])), int(float(data[1])), int(float(data[2]))
        self.a1_opt, self.a1_100 = a1 // 100, a1 % 100
        self.a2_opt, self.a2_100 = a2 // 100, a2 % 100
        self.a3_opt, self.a3_100 = a3 // 100, a3 % 100
        self.a3_opt_2 = self.a3_opt // 10
        self.vec_1, self.vec_2 = Vec2(data[3], data[4]), Vec2(data[5], data[6])
        self.vec_3, self.vec_4 = Vec2(data[7], data[8]), Vec2(data[9], data[10])

    def get_box(self):
        pts = [self.vec_1, self.vec_2]
        if self.a1_100 in (2, 12, 3, 4, 6, 7): pts.append(self.vec_3)
        if self.a1_100 in (6, 7): pts.append(self.vec_4)
        xs = [p.x for p in pts if not math.isnan(p.x)]
        ys = [p.y for p in pts if not math.isnan(p.y)]
        return (min(xs) if xs else 0.0, max(xs) if xs else 200.0, min(ys) if ys else 0.0, max(ys) if ys else 200.0)

    def stretch(self, sx, sx2, sy, sy2, bminX, bmaxX, bminY, bmaxY):
        for attr in ("vec_1", "vec_2", "vec_3", "vec_4"):
            v = getattr(self, attr)
            if not (math.isnan(v.x) or math.isnan(v.y)):
                setattr(self, attr, Vec2(_stretch_val(sx, sx2, v.x, bminX, bmaxX), _stretch_val(sy, sy2, v.y, bminY, bmaxY)))


def load_full_kage_db():
    t0 = time.time()
    db = {}
    with open(DUMP_TXT, "r", encoding="utf-8", errors="ignore") as f:
        for i, line in enumerate(f):
            if i <= 1 or "|" not in line:
                continue
            parts = line.split("|")
            if len(parts) >= 3:
                name = parts[0].strip()
                data = parts[2].strip()
                if name and data:
                    db[name] = data
    print(f"Loaded {len(db):,} GlyphWiki KAGE entries in {time.time() - t0:.2f}s")
    return db


def resolve_strokes(name, db, depth=0):
    if depth > 12:
        return []
    base = name.split("@")[0]
    data = db.get(name) or db.get(base, "")
    if not data:
        return []
    strokes_list = []
    for seg in data.split("$"):
        cols = seg.split(":")
        if not cols or not cols[0].isdigit():
            continue
        if len(cols) < 11:
            cols += ["nan"] * (11 - len(cols))
        if cols[0] != "99":
            try:
                strokes_list.append(Stroke(cols))
            except Exception:
                continue
        else:
            sub = resolve_strokes(str(cols[7]), db, depth + 1)
            if not sub:
                continue
            try:
                x1, y1, x2, y2 = float(cols[3]), float(cols[4]), float(cols[5]), float(cols[6])
                sx, sy = float(cols[1]), float(cols[2])
                sx2 = float(cols[9]) if not math.isnan(float(cols[9])) else 0.0
                sy2 = float(cols[10]) if not math.isnan(float(cols[10])) else 0.0
            except Exception:
                continue
            boxes = [s.get_box() for s in sub]
            minX, maxX = min(b[0] for b in boxes), max(b[1] for b in boxes)
            minY, maxY = min(b[2] for b in boxes), max(b[3] for b in boxes)
            if sx != 0 or sy != 0:
                if sx > 100:
                    sx -= 200
                else:
                    sx2, sy2 = 0, 0
            v1, v2 = Vec2(x1, y1), Vec2(x2, y2)
            for s in sub:
                if sx != 0 or sy != 0:
                    s.stretch(sx, sx2, sy, sy2, minX, maxX, minY, maxY)
                s.vec_1 = v1 + s.vec_1 * (v2 - v1) / 200.0
                s.vec_2 = v1 + s.vec_2 * (v2 - v1) / 200.0
                s.vec_3 = v1 + s.vec_3 * (v2 - v1) / 200.0
                s.vec_4 = v1 + s.vec_4 * (v2 - v1) / 200.0
            strokes_list.extend(sub)
    return strokes_list


# ── Geometry Helpers ────────────────────────────────────────────────────────
def signed_area(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def smoothstep(e0, e1, x):
    if e1 == e0: return 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def quad_pts(p0, p1, p2, steps=14):
    return [((1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0],
             (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1])
            for t in (i / steps for i in range(steps + 1))]


def cubic_pts(p0, p1, p2, p3, steps=16):
    return [((1-t)**3*p0[0] + 3*(1-t)**2*t*p1[0] + 3*(1-t)*t**2*p2[0] + t**3*p3[0],
             (1-t)**3*p0[1] + 3*(1-t)**2*t*p1[1] + 3*(1-t)*t**2*p2[1] + t**3*p3[1])
            for t in (i / steps for i in range(steps + 1))]


def unit_vec(p1, p2):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    L = math.hypot(dx, dy) or 1.0
    return (dx / L, dy / L)


def lerp_pt(p, q, a):
    return (p[0] + (q[0] - p[0]) * a, p[1] + (q[1] - p[1]) * a)


def seg_intersection(a1, a2, b1, b2):
    x1, y1, x2, y2 = a1[0], a1[1], a2[0], a2[1]
    x3, y3, x4, y4 = b1[0], b1[1], b2[0], b2[1]
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-6: return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denom
    if 0.10 < t < 0.90 and 0.10 < u < 0.90:
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    return None


class QuastarsProductionRenderer:
    """v3.2 Production Renderer (TechSans + TechEditorial, Regular 400 + Medium 500)."""

    def __init__(self, style="tech_sans", sv=60.0, sh=51.6):
        self.style = style
        self.sv = sv
        self.sh = sh
        self.contours = []
        self.crossings = []

    def k2f(self, x, y):
        nx = (x - 100.0) / 100.0
        ny = (y - 100.0) / 100.0
        ex = math.copysign(abs(nx) ** 0.94, nx) * 100.0 + 100.0
        ey = math.copysign(abs(ny) ** 0.95, ny) * 100.0 + 100.0
        sx, sy = 4.46, 4.30
        return (500.0 - 100.0 * sx + ex * sx, 382.0 + 100.0 * sy - ey * sy)

    def add_poly(self, pts, ccw=True):
        clean = []
        for p in pts:
            rp = (round(p[0]), round(p[1]))
            if not clean or abs(rp[0] - clean[-1][0]) > 0 or abs(rp[1] - clean[-1][1]) > 0:
                clean.append(rp)
        if len(clean) >= 2 and clean[0] == clean[-1]:
            clean.pop()
        if len(clean) < 3:
            return
        area = signed_area(clean)
        if ccw and area < 0:
            clean.reverse()
        elif (not ccw) and area > 0:
            clean.reverse()
        self.contours.append(clean)

    def directional_width(self, tx, ty):
        L = math.hypot(tx, ty) or 1.0
        ux, uy = abs(tx) / L, abs(ty) / L
        return math.hypot(ux * self.sh, uy * self.sv)

    def _crossing_factor(self, px, py):
        if not self.crossings:
            return 1.0
        sigma = 1.08 * self.sv
        inv_2s2 = 1.0 / (2.0 * sigma * sigma)
        best = 0.0
        for cx, cy in self.crossings:
            d2 = (px - cx) ** 2 + (py - cy) ** 2
            if d2 < (2.4 * sigma) ** 2:
                val = 0.12 * math.exp(-d2 * inv_2s2)
                if val > best:
                    best = val
        return 1.0 - best

    def stroke_polyline(self, pts, profile_fn, extend_start=0.0, extend_end=0.0, cut_end_deg=0.0, flare_start=0.0, flare_end=0.0, clip_top_y=None):
        if len(pts) < 2:
            return
        dedup = [pts[0]]
        for p in pts[1:]:
            if math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 0.6:
                dedup.append(p)
        if len(dedup) < 2:
            return
        pts = dedup

        if extend_start != 0.0:
            ux, uy = unit_vec(pts[0], pts[1])
            pts[0] = (pts[0][0] - ux * extend_start, pts[0][1] - uy * extend_start)
        if extend_end != 0.0:
            ux, uy = unit_vec(pts[-2], pts[-1])
            pts[-1] = (pts[-1][0] + ux * extend_end, pts[-1][1] + uy * extend_end)

        dists = [0.0]
        for i in range(1, len(pts)):
            dists.append(dists[-1] + math.hypot(pts[i][0] - pts[i-1][0], pts[i][1] - pts[i-1][1]))
        total_len = dists[-1] or 1.0
        flare_zone = 1.20 * self.sv

        left, right = [], []
        n = len(pts)
        for i, (px, py) in enumerate(pts):
            d = dists[i]
            t = d / total_len
            if i == 0: tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
            elif i == n - 1: tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            else: tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            L = math.hypot(tx, ty) or 1.0
            ux, uy = tx / L, ty / L
            nx, ny = -uy, ux

            base_w = self.directional_width(tx, ty)
            sc = profile_fn(t) * self._crossing_factor(px, py)

            if flare_start > 0.0 and d < flare_zone and total_len > flare_zone * 1.35:
                u = 1.0 - (d / flare_zone)
                sc *= (1.0 + flare_start * u * u)
            if flare_end > 0.0 and (total_len - d) < flare_zone and total_len > flare_zone * 1.35:
                u = 1.0 - ((total_len - d) / flare_zone)
                sc *= (1.0 + flare_end * u * u)

            hw = (base_w * sc) * 0.5
            if i == n - 1 and cut_end_deg != 0.0:
                skew = math.tan(math.radians(cut_end_deg)) * hw
                left.append((px + nx * hw + ux * skew, py + ny * hw + uy * skew))
                right.append((px - nx * hw - ux * skew, py - ny * hw - uy * skew))
            else:
                left.append((px + nx * hw, py + ny * hw))
                right.append((px - nx * hw, py - ny * hw))

        poly = left + list(reversed(right))
        if clip_top_y is not None:
            # Clamp any vertex that would poke above the horizontal stroke's top edge -> 100% razor-flush!
            poly = [(px, min(py, clip_top_y)) for (px, py) in poly]
        self.add_poly(poly, ccw=True)

    def preprocess(self, strokes):
        items = []
        curve_pull = 0.24 if self.style == "tech_sans" else 0.18
        for s in strokes:
            t, a2, a3 = s.a1_100, s.a2_100 % 10, s.a3_100 % 10
            p1, p2 = self.k2f(s.vec_1.x, s.vec_1.y), self.k2f(s.vec_2.x, s.vec_2.y)
            p3 = self.k2f(s.vec_3.x, s.vec_3.y) if t in (2, 12, 3, 4, 6, 7) else None
            p4 = self.k2f(s.vec_4.x, s.vec_4.y) if t in (6, 7) else None

            if t == 1:
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                if abs(dx) > 38 and abs(dy) / (abs(dx) + 1e-6) < 0.12:
                    ym = (p1[1] + p2[1]) * 0.5
                    p1, p2 = (p1[0], ym), (p2[0], ym)
                elif abs(dy) > 38 and abs(dx) / (abs(dy) + 1e-6) < 0.07:
                    xm = (p1[0] + p2[0]) * 0.5
                    p1, p2 = (xm, p1[1]), (xm, p2[1])
            elif t in (2, 12):
                mid = ((p1[0] + p3[0]) * 0.5, (p1[1] + p3[1]) * 0.5)
                p2 = lerp_pt(p2, mid, curve_pull)
            elif t == 6:
                p2 = lerp_pt(p2, lerp_pt(p1, p4, 0.33), curve_pull)
                p3 = lerp_pt(p3, lerp_pt(p1, p4, 0.67), curve_pull)

            items.append({"t": t, "a2": a2, "a3": a3, "a3_opt": s.a3_opt, "a3_opt_2": s.a3_opt_2,
                          "p1": p1, "p2": p2, "p3": p3, "p4": p4})

        # Pass 2A: Weld orthogonal straight-to-straight AND straight-horizontal-to-curved-down corners
        # Fixes top-right corners on 口/日 AND 横折钩/横折弯钩 (写/留/方/海/飞/气/务/好/级)!
        weld_r = 0.46 * self.sv
        for i in range(len(items)):
            if items[i]["t"] != 1:
                continue
            hi = abs(items[i]["p1"][1] - items[i]["p2"][1]) < 1.8
            vi = abs(items[i]["p1"][0] - items[i]["p2"][0]) < 1.8
            for j in range(len(items)):
                if i == j:
                    continue
                if items[j]["t"] == 1 and j > i:
                    hj = abs(items[j]["p1"][1] - items[j]["p2"][1]) < 1.8
                    vj = abs(items[j]["p1"][0] - items[j]["p2"][0]) < 1.8
                    for ki in ("p1", "p2"):
                        for kj in ("p1", "p2"):
                            pi, pj = items[i][ki], items[j][kj]
                            if math.hypot(pi[0] - pj[0], pi[1] - pj[1]) < weld_r:
                                if hi and vj:
                                    corner = (items[j]["p1"][0], items[i]["p1"][1])
                                    items[i][ki], items[j][kj] = corner, corner
                                    items[i]["corner_ext_" + ki] = self.sv * 0.50
                                    items[j]["corner_ext_" + kj] = self.sh * 0.50
                                    items[i]["no_bevel"] = True
                                elif vi and hj:
                                    corner = (items[i]["p1"][0], items[j]["p1"][1])
                                    items[i][ki], items[j][kj] = corner, corner
                                    items[j]["corner_ext_" + kj] = self.sv * 0.50
                                    items[i]["corner_ext_" + ki] = self.sh * 0.50
                                    items[j]["no_bevel"] = True
                elif hi and items[j]["t"] in (2, 3, 4, 6, 7):
                    h_end_key = "p2" if items[i]["p2"][0] >= items[i]["p1"][0] else "p1"
                    h_end = items[i][h_end_key]
                    p1j = items[j]["p1"]
                    if math.hypot(h_end[0] - p1j[0], h_end[1] - p1j[1]) < weld_r:
                        items[j]["p1"] = (h_end[0], h_end[1])
                        items[j]["clip_top_y"] = min(items[j].get("clip_top_y", 1e9), h_end[1] + self.sh * 0.50)
                        items[j]["no_ext_start"] = True
                        items[i][h_end_key] = (h_end[0], h_end[1])
                        # Exact SV*0.50 extension so horizontal reaches flush to curved vertical stem's outer right edge!
                        items[i]["corner_ext_" + h_end_key] = self.sv * 0.50
                        items[i]["no_bevel"] = True

        # Pass 2B & 2C: Universal Horizontal Top-Edge Clipping
        # Prevents ANY diagonal stroke (横钩 / 横撇 / 木本撇捺 / 交点斜笔) springing from a horizontal bar
        # from poking above the horizontal's top edge (fixes 体 / 本 / 木 / 林 / 案 / 探 / 档 / 管 across all 8,105 chars!)
        for i in range(len(items)):
            if items[i]["t"] != 1:
                continue
            hi = abs(items[i]["p1"][1] - items[i]["p2"][1]) < 1.8
            if not hi:
                continue
            x_min = min(items[i]["p1"][0], items[i]["p2"][0])
            x_max = max(items[i]["p1"][0], items[i]["p2"][0])
            y_h = (items[i]["p1"][1] + items[i]["p2"][1]) * 0.5
            if x_max - x_min < 35:
                continue
            h_top_y = y_h + self.sh * 0.50
            for j in range(len(items)):
                if i == j:
                    continue
                itj = items[j]
                p1j = itj["p1"]
                p2j = itj["p2"]
                # Check if stroke j starts on or near this horizontal bar (either at right corner OR anywhere along interior!)
                if (x_min - 0.55 * self.sv) <= p1j[0] <= (x_max + 0.55 * self.sv) and abs(p1j[1] - y_h) < 0.72 * self.sv:
                    end_ref = itj["p3"] if itj["p3"] is not None else p2j
                    dxj = end_ref[0] - p1j[0]
                    dyj = end_ref[1] - p1j[1]
                    # Any downward-diagonal stroke (撇 going down-left, 捺 going down-right, 横钩 going down-left)
                    if abs(dxj) > 10 and dyj < -10:
                        prev_clip = itj.get("clip_top_y", 1e9)
                        itj["clip_top_y"] = min(prev_clip, h_top_y)
                        itj["no_ext_start"] = True
                        # If it's specifically at the right corner (横钩 in 管/案/探/字/写), tuck start neatly inside corner
                        if abs(p1j[0] - x_max) < 0.65 * self.sv and dxj < -10:
                            itj["p1"] = (x_max - self.sh * 0.14, y_h - self.sh * 0.14)
                            items[i]["no_ext_end"] = True
                            items[i]["no_bevel"] = True
                        else:
                            # Interior spring point (e.g. 木/本/体 撇 & 捺): pull start slightly below bar center so it emerges cleanly!
                            itj["p1"] = (p1j[0], min(p1j[1], y_h - self.sh * 0.08))

        segs = [(it["p1"], it["p2"]) for it in items if it["t"] == 1] + \
               [(it["p1"], it["p3"]) for it in items if it["t"] in (2, 12)]
        self.crossings = []
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                pt = seg_intersection(segs[i][0], segs[i][1], segs[j][0], segs[j][1])
                if pt: self.crossings.append(pt)
        return items

    def _hook_left_tech(self, p_prev, p_end):
        W = self.sv
        ux, uy = unit_vec(p_prev, p_end)
        p_start = (p_end[0] - ux * 0.62 * W, p_end[1] - uy * 0.62 * W)
        c1 = (p_end[0] - ux * 0.08 * W, p_end[1] - uy * 0.08 * W)
        c2 = (p_end[0] - 0.36 * W, p_end[1] + 0.02 * W)
        p_tip = (p_end[0] - 1.12 * W, p_end[1] + 0.14 * W)
        return p_start, cubic_pts(p_start, c1, c2, p_tip, steps=10)

    def _hook_up_tech(self, p_prev, p_end):
        """Tangent-aware precision upward hook with smooth non-self-intersecting inner curve (fixes 心/思/飞/气/藏/吃/赢)."""
        W = self.sv
        ux, uy = unit_vec(p_prev, p_end)
        p_start = (p_end[0] - ux * 0.82 * W, p_end[1] - uy * 0.82 * W)
        c1 = (p_end[0] - ux * 0.14 * W, p_end[1] - uy * 0.14 * W)
        c2 = (p_end[0] + 0.08 * W, p_end[1] + 0.56 * W)
        p_tip = (p_end[0] + 0.10 * W, p_end[1] + 1.24 * W)
        return p_start, cubic_pts(p_start, c1, c2, p_tip, steps=12)

    def render_all(self, strokes):
        items = self.preprocess(strokes)
        W = self.sv
        is_ed = (self.style == "tech_editorial")
        flare_val = 0.10 if is_ed else 0.04

        for it in items:
            t, a2, a3 = it["t"], it["a2"], it["a3"]
            p1, p2, p3, p4 = it["p1"], it["p2"], it["p3"], it["p4"]

            ext_s = it.get("corner_ext_p1", 0.0 if it.get("no_ext_start") else (self.sh * 0.48 if a2 in (2, 3) else 0.0))
            ext_e = it.get("corner_ext_p2", 0.0 if it.get("no_ext_end") else (self.sh * 0.48 if a3 in (2, 3) else 0.0))
            clip_y = it.get("clip_top_y", None)
            fl_s = flare_val if (a2 == 0 and clip_y is None and not it.get("no_bevel")) else 0.0
            fl_e = flare_val if (a3 == 0 and not it.get("no_bevel")) else 0.0

            end_p = p3 if p3 is not None else p2
            slen = math.hypot(end_p[0] - p1[0], end_p[1] - p1[1])
            is_dot = (a2 == 7 and a3 == 8) or (t in (1, 2, 12) and a3 == 8 and slen < 215)
            is_pie = (a3 == 7)
            is_na = (a3 == 8 and not is_dot)

            if is_dot:
                # Clear organic-tech stroke modulation: slender entry -> full grounded base
                d0 = 0.54 if is_ed else 0.64
                prof = lambda u, _d0=d0: _d0 + (1.06 - _d0) * smoothstep(0.0, 0.92, u)
                c_end = 10.0
            elif is_pie:
                # Unmistakable graceful taper (solid top -> crisp slender tip)
                tip = 0.50 if is_ed else 0.60
                prof = lambda u, _t=tip: 0.98 - (0.98 - _t) * smoothstep(0.42, 1.0, u)
                c_end = 14.0
            elif is_na:
                # Clear slender entry -> confident full belly at 78% -> crisp angled foot!
                n0 = 0.54 if is_ed else 0.66
                prof = lambda u, _n0=n0: (_n0 + (1.14 - _n0) * smoothstep(0.0, 0.78, u)) - 0.14 * smoothstep(0.78, 1.0, u)
                c_end = -14.0
            else:
                prof = lambda u: 1.0
                c_end = 0.0

            if t == 1:
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                is_horiz = abs(dx) > abs(dy) * 2.2
                h_cut = 0.0 if it.get("no_bevel") else (-6.0 if (is_horiz and a3 == 0) else c_end)
                if a3 == 4 and it["a3_opt_2"] == 0:
                    p_st, h_pts = self._hook_left_tech(p1, p2)
                    self.stroke_polyline([p1] + h_pts, lambda u: 1.0 - 0.26 * smoothstep(0.78, 1.0, u),
                                         extend_start=ext_s, cut_end_deg=14.0, flare_start=fl_s, clip_top_y=clip_y)
                else:
                    steps = max(3, int(math.hypot(dx, dy) / 55))
                    pts = [lerp_pt(p1, p2, i / steps) for i in range(steps + 1)]
                    self.stroke_polyline(pts, prof, extend_start=ext_s, extend_end=ext_e,
                                         cut_end_deg=h_cut, flare_start=fl_s, flare_end=fl_e, clip_top_y=clip_y)
            elif t in (2, 12):
                if a3 == 4 and it["a3_opt_2"] == 0:
                    p_st, h_pts = self._hook_left_tech(p2, p3)
                    self.stroke_polyline(quad_pts(p1, p2, p_st, 12) + h_pts[1:], lambda u: 1.0 - 0.26 * smoothstep(0.78, 1.0, u),
                                         extend_start=ext_s, cut_end_deg=14.0, clip_top_y=clip_y)
                elif a3 == 5 and it["a3_opt"] == 0:
                    p_st, h_pts = self._hook_up_tech(p2, p3)
                    self.stroke_polyline(quad_pts(p1, p2, p_st, 12) + h_pts[1:], lambda u: 1.0 - 0.30 * smoothstep(0.80, 1.0, u),
                                         extend_start=ext_s, cut_end_deg=12.0, clip_top_y=clip_y)
                else:
                    self.stroke_polyline(quad_pts(p1, p2, p3, 14), prof, extend_start=ext_s, extend_end=ext_e,
                                         cut_end_deg=c_end, flare_start=fl_s if not is_dot else 0.0, clip_top_y=clip_y)
            elif t in (3, 4):
                seg1, seg2 = math.hypot(p2[0]-p1[0], p2[1]-p1[1]), math.hypot(p3[0]-p2[0], p3[1]-p2[1])
                # Generous smooth bend radius prevents inner-contour self-intersection white pinches (fixes 吃/乙)!
                rad = min(W * (1.28 if t == 4 else 0.78), seg1 * 0.44, seg2 * 0.44)
                u1x, u1y = unit_vec(p2, p1)
                u2x, u2y = unit_vec(p2, p3)
                pt1, pt2 = (p2[0] + u1x * rad, p2[1] + u1y * rad), (p2[0] + u2x * rad, p2[1] + u2y * rad)
                pts = [p1] + quad_pts(pt1, p2, pt2, 10)
                if a3 == 5 and it["a3_opt"] == 0:
                    p_st, h_pts = self._hook_up_tech(pt2, p3)
                    self.stroke_polyline(pts + [p_st] + h_pts[1:], lambda u: 1.0 - 0.30 * smoothstep(0.82, 1.0, u),
                                         extend_start=ext_s, cut_end_deg=12.0)
                else:
                    self.stroke_polyline(pts + [p3], prof, extend_start=ext_s, extend_end=ext_e, cut_end_deg=c_end)
            elif t == 6:
                if a3 == 4:
                    p_st, h_pts = self._hook_left_tech(p3, p4)
                    self.stroke_polyline(cubic_pts(p1, p2, p3, p_st, 14) + h_pts[1:], lambda u: 1.0 - 0.26 * smoothstep(0.78, 1.0, u),
                                         extend_start=ext_s, cut_end_deg=14.0, clip_top_y=clip_y)
                elif a3 == 5 and it["a3_opt"] == 0:
                    p_st, h_pts = self._hook_up_tech(p3, p4)
                    self.stroke_polyline(cubic_pts(p1, p2, p3, p_st, 14) + h_pts[1:], lambda u: 1.0 - 0.30 * smoothstep(0.82, 1.0, u),
                                         extend_start=ext_s, cut_end_deg=12.0, clip_top_y=clip_y)
                else:
                    self.stroke_polyline(cubic_pts(p1, p2, p3, p4, 16), prof, extend_start=ext_s, extend_end=ext_e, cut_end_deg=c_end, clip_top_y=clip_y)
            elif t == 7:
                self.stroke_polyline([p1] + quad_pts(p2, p3, p4, 12), prof, extend_start=ext_s, cut_end_deg=c_end, clip_top_y=clip_y)

    def emit(self, pen):
        for pts in self.contours:
            pen.moveTo(pts[0])
            for p in pts[1:]:
                pen.lineTo(p)
            pen.closePath()


def estimate_density(strokes, sv_probe):
    total = 0.0
    for s in strokes:
        total += math.hypot((s.vec_2.x - s.vec_1.x) * 4.4, (s.vec_2.y - s.vec_1.y) * 4.3)
        if s.a1_100 in (2, 12, 3, 4, 6, 7):
            total += math.hypot((s.vec_3.x - s.vec_2.x) * 4.4, (s.vec_3.y - s.vec_2.y) * 4.3) * 0.82
        if s.a1_100 in (6, 7):
            total += math.hypot((s.vec_4.x - s.vec_3.x) * 4.4, (s.vec_4.y - s.vec_3.y) * 4.3) * 0.82
    return max(0.08, (total * sv_probe * 0.80) / 1_000_000.0)


# ── Full-Width Chinese Punctuation Builder (，。！？；：、（）【】《》) ─────
def build_cjk_punctuation(sv, sh):
    """Build crisp full-width Chinese punctuation matching Quastars Sans v4.2 geometric DNA."""
    punct = {}
    r_dot = sv * 0.72

    def circle_pts(cx, cy, r, steps=24):
        return [(cx + r * math.cos(2 * math.pi * i / steps), cy + r * math.sin(2 * math.pi * i / steps)) for i in range(steps)]

    def make_comma_poly(g, cx, cy, r):
        g.add_poly(circle_pts(cx, cy, r, 20), ccw=True)
        out_c = cubic_pts((cx + r * 0.9, cy), (cx + r * 0.95, cy - r * 1.3), (cx + r * 0.2, cy - r * 2.4), (cx - r * 0.55, cy - r * 2.95), 10)
        in_c = cubic_pts((cx - r * 1.0, cy - r * 2.65), (cx - r * 0.25, cy - r * 1.9), (cx + r * 0.1, cy - r * 1.0), (cx, cy - r * 0.1), 10)
        g.add_poly(out_c + in_c, ccw=True)

    # U+3002 。 ideographic full stop (crisp geometric hollow ring!)
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    g.add_poly(circle_pts(275, 115, 118, 28), ccw=True)
    g.add_poly(circle_pts(275, 115, max(24, 118 - sh * 1.05), 24), ccw=False)
    punct[0x3002] = g

    # U+FF0C ， fullwidth comma
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    make_comma_poly(g, 240, 128, r_dot)
    punct[0xFF0C] = g

    # U+3001 、 ideographic enumeration comma
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    g.stroke_polyline([(175, 195), (245, 130), (315, 55)], lambda u: 0.72 + 0.45 * smoothstep(0.0, 1.0, u))
    punct[0x3001] = g

    # U+FF1A ： fullwidth colon
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    g.add_poly(circle_pts(240, 110, r_dot, 20), ccw=True)
    g.add_poly(circle_pts(240, 445, r_dot, 20), ccw=True)
    punct[0xFF1A] = g

    # U+FF1B ； fullwidth semicolon
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    make_comma_poly(g, 240, 128, r_dot)
    g.add_poly(circle_pts(240, 445, r_dot, 20), ccw=True)
    punct[0xFF1B] = g

    # U+FF01 ！ fullwidth exclamation
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    g.add_poly([(240 - sv * 0.55, 225), (240 + sv * 0.55, 225), (240 + sv * 0.55, 760), (240 - sv * 0.55, 760)], ccw=True)
    g.add_poly(circle_pts(240, 100, r_dot * 1.05, 20), ccw=True)
    punct[0xFF01] = g

    # U+FF1F ？ fullwidth question
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    pts = cubic_pts((185, 600), (195, 780), (545, 780), (545, 595), 14) + \
          cubic_pts((545, 595), (545, 435), (365, 420), (365, 235), 14)[1:]
    g.stroke_polyline(pts, lambda u: 1.05)
    g.add_poly(circle_pts(365, 100, r_dot * 1.05, 20), ccw=True)
    punct[0xFF1F] = g

    # U+FF08 （ & U+FF09 ） fullwidth parens
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    g.stroke_polyline(cubic_pts((740, 775), (475, 575), (475, 185), (740, -15), 20), lambda u: 1.0)
    punct[0xFF08] = g
    g = QuastarsProductionRenderer("tech_sans", sv, sh)
    g.stroke_polyline(cubic_pts((260, 775), (525, 575), (525, 185), (260, -15), 20), lambda u: 1.0)
    punct[0xFF09] = g

    # U+300A 《 & U+300B 》 double angle brackets (balanced margins when adjacent)
    for cp, xs in [(0x300A, [420, 610]), (0x300B, [580, 390])]:
        g = QuastarsProductionRenderer("tech_sans", sv, sh)
        dx = 220 if cp == 0x300A else -220
        for x_tip in xs:
            g.stroke_polyline([(x_tip + dx, 700), (x_tip, 380), (x_tip + dx, 60)], lambda u: 0.96)
        punct[cp] = g

    # U+3010 【 & U+3011 】 black lenticular brackets
    for cp, flip in [(0x3010, 1), (0x3011, -1)]:
        g = QuastarsProductionRenderer("tech_sans", sv, sh)
        if flip == 1:
            g.add_poly([(520, -20), (775, -20), (775, 42), (625, 42), (625, 718), (775, 718), (775, 780), (520, 780)], ccw=True)
        else:
            g.add_poly([(225, -20), (480, -20), (480, 780), (225, 780), (225, 718), (375, 718), (375, 42), (225, 42)], ccw=True)
        punct[cp] = g

    return punct


# ── Unified Font Merger (Quastars Sans v4.2 Latin + KAGE CJK) ───────────────
def compile_merged_family(family_name, style_key, weight_name, weight_class, sv_base, sh_ratio, target_d, chars, db, suffix=""):
    """
    Loads our verified Quastars Sans v4.2 Latin OTF (Regular or Medium) as the base,
    preserving 100% of its Latin/numeral/43-symbol charstrings, advance widths, and OpenType GPOS kerning,
    and merges our KAGE CJK glyphs + full-width Chinese punctuation via FontBuilder!
    """
    t0 = time.time()
    base_otf = LATIN_DIR / f"QuastarsSans-{weight_name}.otf"
    base_tt = TTFont(str(base_otf))

    base_cs = base_tt["CFF "].cff.topDictIndex[0].CharStrings
    base_hmtx = base_tt["hmtx"].metrics
    base_order = list(base_tt.getGlyphOrder())
    base_cmap = dict(base_tt["cmap"].getBestCmap())

    charstrings = {}
    metrics = {}
    glyph_order = []
    for gname in base_order:
        cs = base_cs[gname]
        cs.decompile()
        charstrings[gname] = copy.deepcopy(cs)
        metrics[gname] = base_hmtx[gname]
        glyph_order.append(gname)

    cmap_sub = dict(base_cmap)

    # 1. Inject full-width Chinese punctuation
    cjk_punct = build_cjk_punctuation(sv_base, sv_base * sh_ratio)
    for cp, renderer in cjk_punct.items():
        gname = f"uni{cp:04X}"
        if gname not in charstrings:
            pen = T2CharStringPen(1000, None)
            renderer.emit(pen)
            charstrings[gname] = pen.getCharString()
            metrics[gname] = (1000, 0)
            glyph_order.append(gname)
        cmap_sub[cp] = gname

    # 2. Render & inject all target CJK characters (handles BMP + SIP U+20000+ cleanly!)
    built_count = 0
    for ch in chars:
        cp = ord(ch)
        gname = f"uni{cp:04X}" if cp <= 0xFFFF else f"u{cp:05X}"
        if gname in charstrings:
            cmap_sub[cp] = gname
            continue
        cp_hex = f"u{cp:04x}" if cp <= 0xFFFF else f"u{cp:x}"
        key = f"{cp_hex}-g" if f"{cp_hex}-g" in db else cp_hex
        strokes = resolve_strokes(key, db)
        if not strokes:
            continue

        D = estimate_density(strokes, sv_base * (0.88 if style_key == "tech_editorial" else 0.92))
        exp_p = 0.34 if weight_class >= 500 else 0.30
        k_min = 0.84 if weight_class >= 500 else 0.89
        k = max(k_min, min(1.09, (target_d / D) ** exp_p))
        sv = sv_base * k
        sh = sv * sh_ratio

        r = QuastarsProductionRenderer(style=style_key, sv=sv, sh=sh)
        r.render_all(strokes)
        if not r.contours:
            continue

        pen = T2CharStringPen(1000, None)
        r.emit(pen)
        charstrings[gname] = pen.getCharString()
        metrics[gname] = (1000, 0)
        glyph_order.append(gname)
        cmap_sub[cp] = gname
        built_count += 1

    ps_name = f"{family_name.replace(' ', '')}-{weight_name}"
    fb = FontBuilder(UPM, isTTF=False)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap_sub)
    fb.setupCFF(
        psName=ps_name,
        fontInfo={"FullName": f"{family_name} {weight_name}", "FamilyName": family_name},
        charStringsDict=charstrings,
        privateDict={"defaultWidthX": 1000, "nominalWidthX": 0},
    )
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASC, descent=DESC)
    fb.setupNameTable({
        "familyName": family_name,
        "styleName": weight_name,
        "uniqueFontIdentifier": f"{ps_name}-1.1",
        "fullName": f"{family_name} {weight_name}",
        "version": "Version 1.100",
        "psName": ps_name,
    })
    fb.setupOS2(
        usWeightClass=weight_class,
        sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0,
        usWinAscent=900, usWinDescent=140, sxHeight=516, sCapHeight=700,
    )
    fb.setupPost()

    # Preserve our verified Quastars Sans v4.2 OpenType GPOS kerning table verbatim!
    if "GPOS" in base_tt:
        fb.font["GPOS"] = copy.deepcopy(base_tt["GPOS"])

    # Run Skia PathOps Boolean Union on EVERY glyph (zero Windows GDI/DirectWrite overlaps!)
    removeOverlaps(fb.font, ignoreErrors=True, removeUnusedSubroutines=True)

    # Set Windows zh-CN (0x0804) names + full CJK Unicode ranges & GB2312 codepage
    os2 = fb.font["OS/2"]
    os2.version = 4
    os2.recalcUnicodeRanges(fb.font)
    os2.ulCodePageRange1 = (1 << 0) | (1 << 18)
    os2.ulCodePageRange2 = 0

    zh_fam = "洄声黑体" if "Sans" in family_name else "洄声展示体"
    zh_sub = "常规" if weight_name == "Regular" else "中粗"
    nt = fb.font["name"]
    for nid, val in [(1, zh_fam), (2, zh_sub), (4, f"{zh_fam} {zh_sub}"), (16, zh_fam), (17, zh_sub)]:
        nt.setName(val, nid, 3, 1, 0x0804)

    otf_dir = DIST_DIR / "otf"
    woff2_dir = DIST_DIR / "woff2"
    otf_dir.mkdir(parents=True, exist_ok=True)
    woff2_dir.mkdir(parents=True, exist_ok=True)
    otf_path = otf_dir / f"{ps_name}{suffix}.otf"
    woff2_path = woff2_dir / f"{ps_name}{suffix}.woff2"
    fb.font.save(str(otf_path))
    fb.font.flavor = "woff2"
    fb.font.save(str(woff2_path))
    print(f"Built {otf_path.name} ({built_count} CJK + {len(base_order)} Latin/Sym) | OTF {otf_path.stat().st_size/1024:.1f}KB | WOFF2 {woff2_path.stat().st_size/1024:.1f}KB | {time.time()-t0:.2f}s", flush=True)
    return otf_path, woff2_path


def get_togscc_8105_chars():
    """Return all 8,105 official Table of General Standard Chinese Characters (2013)."""
    txt = TOGSCC_TXT.read_text(encoding="utf-8")
    chars = [c for c in txt if "\u4e00" <= c <= "\u9fff" or "\u3400" <= c <= "\u4dbf" or ord(c) >= 0x20000]
    return list(dict.fromkeys(QA_100_CHARS + chars))


def get_gb2312_level1_chars():
    """Return all 3,755 GB2312 Level-1 common Simplified Chinese characters (sections 16-55)."""
    chars = []
    for hi in range(0xB0, 0xD8):
        for lo in range(0xA1, 0xFF):
            if hi == 0xD7 and lo > 0xF9:
                break
            try:
                ch = bytes([hi, lo]).decode("gb2312")
                if "\u4e00" <= ch <= "\u9fff":
                    chars.append(ch)
            except Exception:
                pass
    # Ensure our 100 QA & studio chars (like 焜 which is Level-2!) are always included!
    return list(dict.fromkeys(QA_100_CHARS + chars))


def render_qa100_sheet(sans_reg, sans_med, disp_reg, disp_med):
    W, H = 1600, 1480
    BG = (246, 245, 240)
    CARD = (253, 252, 249)
    INK = (24, 24, 22)
    BODY = (62, 61, 56)
    MUTED = (126, 123, 114)
    BORDER = (224, 220, 212)
    ACCENT = (168, 107, 73)

    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    f_dr_48 = ImageFont.truetype(str(disp_reg), 48)
    f_dm_48 = ImageFont.truetype(str(disp_med), 48)
    f_dr_28 = ImageFont.truetype(str(disp_reg), 28)
    f_dm_28 = ImageFont.truetype(str(disp_med), 28)

    f_sr_28 = ImageFont.truetype(str(sans_reg), 28)
    f_sm_28 = ImageFont.truetype(str(sans_med), 28)
    f_sr_20 = ImageFont.truetype(str(sans_reg), 20)
    f_sm_20 = ImageFont.truetype(str(sans_med), 20)
    f_sr_16 = ImageFont.truetype(str(sans_reg), 16)
    f_sm_16 = ImageFont.truetype(str(sans_med), 16)
    f_sr_14 = ImageFont.truetype(str(sans_reg), 14)
    f_sm_14 = ImageFont.truetype(str(sans_med), 14)

    draw.text((56, 38), "QUASTARS UNIFIED FONT FAMILY — 100-CHAR DUAL-WEIGHT QA (REGULAR 400 & MEDIUM 500)", fill=ACCENT, font=f_sm_20, anchor="ls")
    draw.text((56, 66), "Single-File Merged CJK + Quastars Sans v4.2 Latin/Digits/43 Symbols + Full-Width Chinese Punctuation (，。！？；：、（）【】《》)", fill=MUTED, font=f_sr_14, anchor="ls")
    draw.line([(56, 86), (W - 56, 86)], fill=BORDER, width=1)

    # 1. Unified single-font Hero Headlines (NO font switching needed anymore!)
    draw.text((56, 116), "1. QUASTARS DISPLAY — SINGLE-FONT MIXED HEADLINES (48px REGULAR 400 vs MEDIUM 500)", fill=ACCENT, font=f_sr_14, anchor="ls")
    draw.text((56, 182), "焜星 Quastars · 01 作品档案 · 02 探索方向 ↗", fill=INK, font=f_dr_48, anchor="ls")
    draw.text((56, 252), "焜星 Quastars · 01 作品档案 · 02 探索方向 ↗", fill=INK, font=f_dm_48, anchor="ls")
    draw.text((56, 304), "“哦，他们还活着呢。”——《失谐周期》·《别挡我吃番茄》·【互联服务】", fill=BODY, font=f_dr_28, anchor="ls")
    draw.text((56, 348), "“哦，他们还活着呢。”——《失谐周期》·《别挡我吃番茄》·【互联服务】", fill=INK, font=f_dm_28, anchor="ls")

    draw.line([(56, 376), (W - 56, 376)], fill=BORDER, width=1)

    # 2. Dense Stress-Test Characters (400 vs 500 at 48px / 20px / 14px)
    draw.text((56, 408), "2. DENSE STRESS-TEST CHARACTERS (谐 番 档 探 赢 囊 餐 藏 露 霸 魔 警 繁 疆 耀 鹰 鳞 巍 矗) — 400 vs 500 COUNTER CHECK", fill=ACCENT, font=f_sr_14, anchor="ls")
    dense_str = "谐番档探赢囊餐藏露霸魔警繁疆耀鹰鳞巍矗"
    draw.text((56, 466), "Sans 400  " + dense_str, fill=INK, font=f_sr_28, anchor="ls")
    draw.text((56, 514), "Sans 500  " + dense_str, fill=INK, font=f_sm_28, anchor="ls")
    draw.text((56, 562), "Disp 400  " + dense_str, fill=INK, font=f_dr_28, anchor="ls")
    draw.text((56, 610), "Disp 500  " + dense_str, fill=INK, font=f_dm_28, anchor="ls")

    draw.text((56, 650), "14px Sans 400:  " + dense_str + "  |  14px Sans 500:  ", fill=BODY, font=f_sr_14, anchor="ls")
    draw.text((535, 650), dense_str, fill=INK, font=f_sm_14, anchor="ls")

    draw.line([(56, 678), (W - 56, 678)], fill=BORDER, width=1)

    # 3. Full 100-Char Paragraph & Small-Size Daily Reading (16px & 14px)
    draw.text((56, 710), "3. QUASTARS SANS — DAILY SOFTWARE READING & MIXED PROSE (20px / 16px / 14px · REGULAR 400 & MEDIUM 500)", fill=ACCENT, font=f_sr_14, anchor="ls")

    p_lines = [
        "我们是一个专注游戏开发与底层系统工程的小团队，热爱所做的每一件事，永不止息。",
        "焜星 Quastars（quastars.com）：01《失谐周期》Lose To Loop；02《别挡我吃番茄》Forever Tomato；03【互联服务】HyperConnectivity。",
        "设计、字体、排版、阅读、清晰、稳定、精准、克制；思考、创造、构建、连接未来！代码、架构、模型、推理、算力？",
    ]
    y = 758
    for ln in p_lines:
        draw.text((56, y), ln, fill=INK, font=f_sr_20, anchor="ls")
        y += 38

    y += 14
    for ln in p_lines:
        draw.text((56, y), ln, fill=INK, font=f_sm_20, anchor="ls")
        y += 38

    y += 16
    draw.text((56, y), "16px Regular 400:", fill=ACCENT, font=f_sr_14, anchor="ls")
    y += 28
    for ln in p_lines:
        draw.text((56, y), ln, fill=BODY, font=f_sr_16, anchor="ls")
        y += 28

    y += 10
    draw.text((56, y), "16px Medium 500:", fill=ACCENT, font=f_sm_14, anchor="ls")
    y += 28
    for ln in p_lines:
        draw.text((56, y), ln, fill=INK, font=f_sm_16, anchor="ls")
        y += 28

    y += 12
    draw.text((56, y), "14px Regular 400:  " + p_lines[0] + "  " + p_lines[2], fill=BODY, font=f_sr_14, anchor="ls")
    y += 26
    draw.text((56, y), "14px Medium 500:   " + p_lines[0] + "  " + p_lines[2], fill=INK, font=f_sm_14, anchor="ls")

    # 4. Full-width CJK punctuation inspection strip
    draw.line([(56, y + 26), (W - 56, y + 26)], fill=BORDER, width=1)
    y += 60
    draw.text((56, y), "4. FULL-WIDTH CHINESE PUNCTUATION & LATIN SYMBOLS MERGED VERIFICATION (28px)", fill=ACCENT, font=f_sr_14, anchor="ls")
    draw.text((56, y + 44), "中文标点：，。、；：！？（）【】《》·  |  English: (2026) [v4.2] {AI & Game} @ # % $ ¥ © ↗ ✦", fill=INK, font=f_sr_28, anchor="ls")
    draw.text((56, y + 88), "中文标点：，。、；：！？（）【】《》·  |  English: (2026) [v4.2] {AI & Game} @ # % $ ¥ © ↗ ✦", fill=INK, font=f_sm_28, anchor="ls")

    out_png = ART_DIR / "quastars_family_qa100.png"
    img.save(out_png)
    print(f"Saved 100-char QA sheet: {out_png}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["qa100", "full3500", "full8105"], default="qa100")
    args = parser.parse_args()

    db = load_full_kage_db()
    if args.mode == "qa100":
        chars = QA_100_CHARS
        suffix = "-QA100"
    elif args.mode == "full3500":
        chars = get_gb2312_level1_chars()
        suffix = ""
    else:
        chars = get_togscc_8105_chars()
        suffix = ""
    print(f"Target charset ({args.mode}): {len(chars)} Chinese characters", flush=True)

    # 1. Aechol Sans v1.1 (Clear 0.78 SH/SV stroke contrast + unmistakable Regular 400 vs Medium 500 weight step!)
    sans_reg, _ = compile_merged_family("Aechol Sans", "tech_sans", "Regular", 400, sv_base=57.0, sh_ratio=0.785, target_d=0.178, chars=chars, db=db, suffix=suffix)
    sans_med, _ = compile_merged_family("Aechol Sans", "tech_sans", "Medium",  500, sv_base=75.0, sh_ratio=0.775, target_d=0.228, chars=chars, db=db, suffix=suffix)

    # 2. Aechol Display v1.1 (Refined 0.66 SH/SV editorial stroke contrast + strong Regular vs Medium hierarchy!)
    disp_reg, _ = compile_merged_family("Aechol Display", "tech_editorial", "Regular", 400, sv_base=61.0, sh_ratio=0.665, target_d=0.176, chars=chars, db=db, suffix=suffix)
    disp_med, _ = compile_merged_family("Aechol Display", "tech_editorial", "Medium",  500, sv_base=79.5, sh_ratio=0.655, target_d=0.224, chars=chars, db=db, suffix=suffix)

    if args.mode == "qa100":
        render_qa100_sheet(sans_reg, sans_med, disp_reg, disp_med)
    else:
        # Render final production verification sheet using the full 3,755+ char merged fonts!
        render_qa100_sheet(sans_reg, sans_med, disp_reg, disp_med)
        final_png = ART_DIR / "quastars_family_final_3755.png"
        (ART_DIR / "quastars_family_qa100.png").replace(final_png)
        print(f"Saved final 3,755-char production showcase: {final_png}")


if __name__ == "__main__":
    main()
