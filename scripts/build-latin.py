import math
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from PIL import Image, ImageDraw, ImageFont

# ==============================================================================
# Quastars Sans v3.0 — "Warm Geometric Rationalism"
# Built on GPT-6.3-Astra's 5 P0/P1 architectural upgrades:
#   1. DNA 1 (Outer Round, Inner Taut): outer n=2.08, inner counter n=2.40
#   2. DNA 2 (Soft Join, Crisp 10° Cut): smooth arch joins + angled open terminals
#   3. DNA 3 (Restrained 1.35:1 Modulation): vertical heavy, horizontal light, ink traps
#   4. P0: Clean E/B/M/N/A/V/W intersections (zero protruding corners, crisp apexes)
#   5. P0: Continuous cubic-bezier shoulders on h/n/m/r/u (no flat half-ellipse look)
#   6. P1: Narrowed o/e/g/a (-5%) for lively rhythm; open e; shorter upturned g tail
#   7. P1: Narrower symmetric bracketed i (-20%) echoed subtly in j/l/t
# ==============================================================================

UPM = 1000
OUT_DIR = Path(r"c:\Users\MartianJ\Desktop\高数\quastars-site\public\fonts")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def signed_area(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def clean_pts(pts, eps=0.45):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append((round(p[0], 1), round(p[1], 1)))
    if len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def eval_cubic(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
        u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
    )


def sample_beziers(segs, steps=28):
    pts = []
    for idx, (p0, p1, p2, p3) in enumerate(segs):
        start = 0 if idx == 0 else 1
        for i in range(start, steps + 1):
            pts.append(eval_cubic(p0, p1, p2, p3, i / steps))
    return pts


def superellipse_pts(cx, cy, rx, ry, n=2.08, steps=80, a0=0.0, a1=2 * math.pi):
    pts = []
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        ct, st = math.cos(t), math.sin(t)
        x = cx + rx * math.copysign(abs(ct) ** (2.0 / n), ct)
        y = cy + ry * math.copysign(abs(st) ** (2.0 / n), st)
        pts.append((x, y))
    return pts


def stroke_variable(pts, wx, wy, taper_start=1.0, taper_end=1.0, cut_angle_deg=0.0):
    """Expand centerline into smooth contour with elliptical nib, tapering, and optional angled terminal cut."""
    pts = clean_pts(pts, eps=0.5)
    if len(pts) < 2:
        return []
    left, right = [], []
    m = len(pts)
    ca = math.radians(cut_angle_deg)
    for i in range(m):
        u = i / (m - 1)
        scale = 1.0
        if u < 0.22:
            s = u / 0.22
            scale = taper_start + (1.0 - taper_start) * (s * s * (3 - 2 * s))
        elif u > 0.78:
            s = (1.0 - u) / 0.22
            scale = taper_end + (1.0 - taper_end) * (s * s * (3 - 2 * s))
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(m - 1, i + 1)]
        dx, dy = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        # Apply subtle 10-deg angled cut at endpoints if requested
        if cut_angle_deg != 0.0 and (i == 0 or i == m - 1):
            nx2 = nx * math.cos(ca) - ny * math.sin(ca)
            ny2 = nx * math.sin(ca) + ny * math.cos(ca)
            nx, ny = nx2, ny2
        ox = nx * (wx * 0.5 * scale)
        oy = ny * (wy * 0.5 * scale)
        x, y = pts[i]
        left.append((x + ox, y + oy))
        right.append((x - ox, y - oy))
    return left + list(reversed(right))


class Glyph:
    def __init__(self):
        self.contours = []

    def add_poly(self, pts, ccw=True):
        pts = clean_pts(pts)
        if len(pts) < 3:
            return
        area = signed_area(pts)
        if abs(area) < 1.0:
            return
        if ccw and area < 0:
            pts = list(reversed(pts))
        elif not ccw and area > 0:
            pts = list(reversed(pts))
        self.contours.append(pts)

    def add_rect(self, x0, y0, x1, y1, ccw=True):
        self.add_poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], ccw=ccw)

    def add_ring(self, cx, cy, rx, ry, wx, wy, n_out=2.08, n_in=2.40, inner_offset_x=0.0):
        """DNA 1: Outer round (n=2.08), inner taut (n=2.40) — never mechanical concentric circles."""
        outer = superellipse_pts(cx, cy, rx, ry, n=n_out, steps=80)[:-1]
        inner = superellipse_pts(cx + inner_offset_x, cy, max(4, rx - wx), max(4, ry - wy), n=n_in, steps=80)[:-1]
        self.add_poly(outer, ccw=True)
        self.add_poly(inner, ccw=False)

    def add_arc(self, cx, cy, rx, ry, wx, wy, deg0, deg1, n_out=2.08, n_in=2.38, steps=64, taper_start=1.0, taper_end=1.0, cut_shift_deg=0.0):
        """Smooth arc with outer-round/inner-taut DNA + optional 10-deg crisp angled terminal shift."""
        a0, a1 = math.radians(deg0), math.radians(deg1)
        cs = math.radians(cut_shift_deg)
        outer, inner = [], []
        for i in range(steps + 1):
            u = i / steps
            t_out = a0 + (a1 - a0) * u
            # DNA 2: subtle angled cut at open ends by slightly offsetting inner angle at start/end
            t_in = t_out
            if cut_shift_deg != 0.0:
                if u < 0.15:
                    t_in = t_out + cs * (1.0 - u / 0.15)
                elif u > 0.85:
                    t_in = t_out - cs * ((u - 0.85) / 0.15)
            sc = 1.0
            if u < 0.25:
                s = u / 0.25
                sc = taper_start + (1.0 - taper_start) * (s * s * (3 - 2 * s))
            elif u > 0.75:
                s = (1.0 - u) / 0.25
                sc = taper_end + (1.0 - taper_end) * (s * s * (3 - 2 * s))
            ct, st_v = math.cos(t_out), math.sin(t_out)
            ox = cx + rx * math.copysign(abs(ct) ** (2.0 / n_out), ct)
            oy = cy + ry * math.copysign(abs(st_v) ** (2.0 / n_out), st_v)
            cti, sti = math.cos(t_in), math.sin(t_in)
            irx = max(4, rx - wx * sc)
            iry = max(4, ry - wy * sc)
            ix = cx + irx * math.copysign(abs(cti) ** (2.0 / n_in), cti)
            iy = cy + iry * math.copysign(abs(sti) ** (2.0 / n_in), sti)
            outer.append((ox, oy))
            inner.append((ix, iy))
        self.add_poly(outer + list(reversed(inner)), ccw=True)

    def add_stroke(self, pts, wx, wy, taper_start=1.0, taper_end=1.0, cut_angle_deg=0.0):
        p = stroke_variable(pts, wx, wy, taper_start=taper_start, taper_end=taper_end, cut_angle_deg=cut_angle_deg)
        if p:
            self.add_poly(p, ccw=True)

    def bbox(self):
        xs = [p[0] for c in self.contours for p in c]
        return (min(xs), max(xs)) if xs else (0, 0)

    def emit(self, pen, shift_x=0.0):
        for c in self.contours:
            pen.moveTo((round(c[0][0] + shift_x), round(c[0][1])))
            for p in c[1:]:
                pen.lineTo((round(p[0] + shift_x), round(p[1])))
            pen.closePath()


def build_quastars_sans_v3(weight_name, weight_class, st, st_lc, th, th_lc):
    # v4.0 Unified DNA: harmonious ~1.20:1 contrast across ALL glyphs (no split between U/V/W/Y and C/D/O/Q!)
    CAP = 708
    XH = 532
    DESC = -188
    WS = 1.06
    NARROW = 0.87
    OV = 14
    AP = 46

    # Gentle, unified optical thinning on diagonals (~91% of vertical stem) so U/V/W/Y match C/D/O/Q seamlessly
    ST_THIN = round(st * 0.91)
    ST_LC_THIN = round(st_lc * 0.91)
    SB = 50

    W = lambda v: v * WS
    WR = lambda v: v * WS * NARROW

    def diag(g, x0, y0, x1, y1, w):
        g.add_poly([(x0, y0), (x0 + w, y0), (x1 + w, y1), (x1, y1)])

    def make(draw_fn, lsb_m=1.0, rsb_m=1.0, fixed_adv=None):
        g = Glyph()
        draw_fn(g)
        if fixed_adv is not None:
            return (g, 0.0, fixed_adv)
        xmin, xmax = g.bbox()
        lsb = round(SB * lsb_m)
        rsb = round(SB * rsb_m)
        return (g, lsb - xmin, round((xmax - xmin) + lsb + rsb))

    def concave_stem(g, x0, y0, y1, w, sw_b=0.0, sw_t=0.0, sh_b=0.0, sh_t=0.0, br_b=0.0, br_t=0.0, left_top_only=False):
        """Unified Quastars subtle concave-bracketed stem used across i (full), l/j/t (subtle)."""
        x1 = x0 + w
        right_bot = sample_beziers([((x1 + sw_b, y0 + sh_b), (x1 + sw_b * 0.22, y0 + sh_b), (x1, y0 + sh_b + br_b * 0.22), (x1, y0 + sh_b + br_b))], steps=12) if sw_b > 1 else [(x1, y0)]
        right_top = sample_beziers([((x1, y1 - sh_t - br_t), (x1, y1 - sh_t - br_t * 0.22), (x1 + sw_t * 0.22, y1 - sh_t), (x1 + sw_t, y1 - sh_t))], steps=12) if (sw_t > 1 and not left_top_only) else [(x1, y1)]
        left_top = sample_beziers([((x0 - sw_t, y1 - sh_t), (x0 - sw_t * 0.22, y1 - sh_t), (x0, y1 - sh_t - br_t * 0.22), (x0, y1 - sh_t - br_t))], steps=12) if sw_t > 1 else [(x0, y1)]
        left_bot = sample_beziers([((x0, y0 + sh_b + br_b), (x0, y0 + sh_b + br_b * 0.22), (x0 - sw_b * 0.22, y0 + sh_b), (x0 - sw_b, y0 + sh_b))], steps=12) if sw_b > 1 else [(x0, y0)]

        pts = []
        if sw_b > 1:
            pts += [(x0 - sw_b, y0), (x1 + sw_b, y0)] + right_bot
        else:
            pts += [(x0, y0), (x1, y0)]
        if sw_t > 1 and not left_top_only:
            pts += right_top + [(x1 + sw_t, y1), (x0 - sw_t, y1)] + left_top
        elif sw_t > 1 and left_top_only:
            pts += [(x1, y1), (x0 - sw_t, y1)] + left_top
        else:
            pts += [(x1, y1), (x0, y1)]
        if sw_b > 1:
            pts += left_bot
        g.add_poly(pts, ccw=True)

    def draw_shoulder_arch(g, x_left_stem_r, x_right_stem_r, y_bot, y_top, st_w, th_w):
        """P1 v3.2: Shorter flat crown, earlier fluid descent — zero rounded-rectangle feel."""
        spring_y = y_top - 210
        cx_r = x_right_stem_r - st_w * 0.5
        x_join = x_left_stem_r - st_w * 0.42
        y_join = y_top - 188
        peak_x = x_left_stem_r + (x_right_stem_r - x_left_stem_r) * 0.45
        peak_y = y_top + OV * 0.65 - th_w * 0.5
        segs = [
            ((x_join, y_join), (x_left_stem_r + 12, y_top - 16), (peak_x - 52, peak_y), (peak_x, peak_y)),
            ((peak_x, peak_y), (peak_x + (cx_r - peak_x) * 0.68, peak_y), (cx_r, y_top - 64), (cx_r, spring_y)),
            ((cx_r, spring_y), (cx_r, spring_y * 0.5), (cx_r, 40), (cx_r, y_bot)),
        ]
        g.add_stroke(sample_beziers(segs, steps=30), st_w, th_w * 1.03, taper_start=0.72, taper_end=1.0)

    glyphs = {}
    glyphs[".notdef"] = make(lambda g: (g.add_rect(60, 0, 440, CAP), g.add_rect(120, 60, 380, CAP - 60, False)), fixed_adv=500)
    glyphs["space"] = make(lambda g: None, fixed_adv=round(245 * WS))

    # === UPPERCASE (P0: Clean intersections, crisp apexes, full optical weight) ===
    def g_A(g):
        # True constant-width legs (left=ST_THIN, right=st) converging to a crisp narrow apex
        w = W(615)
        mid = w * 0.5
        ah = 18
        # Left outer: (0,0) -> (mid-ah, CAP); slope dx/dy = (mid-ah)/CAP
        # Left inner parallel offset by ST_THIN horizontally: (ST_THIN, 0) -> (mid-ah+ST_THIN, CAP)
        # Right outer: (w,0) -> (mid+ah, CAP); Right inner: (w-st, 0) -> (mid+ah-st, CAP)
        # Inner crotch intersection height y_in where left_inner meets right_inner:
        sl_l = (mid - ah) / CAP
        sl_r = (w - (mid + ah)) / CAP
        y_in = (w - st - ST_THIN) / (sl_l + sl_r)
        x_in = ST_THIN + sl_l * y_in
        g.add_poly([
            (0, 0), (ST_THIN, 0), (x_in, y_in), (w - st, 0), (w, 0),
            (mid + ah, CAP), (mid - ah, CAP)
        ], ccw=True)
        g.add_rect(w * 0.19, CAP * 0.255, w * 0.81, CAP * 0.255 + th)
    glyphs["A"] = make(g_A, 0.32, 0.32)

    def g_B(g):
        # P0: Flush stem joins + solid mid junction (zero white gap)
        w1, w2 = WR(245), WR(280)
        y_mid = CAP * 0.505
        g.add_rect(0, 0, st, CAP)
        g.add_rect(st * 0.4, CAP - th, w1 + 4, CAP)
        g.add_rect(st * 0.4, y_mid, w1 + 26, y_mid + th)
        g.add_rect(st * 0.4, 0, w2 + 4, th)
        rt = (CAP - y_mid) * 0.5
        rb = (y_mid + th) * 0.5
        g.add_arc(w1, CAP - rt, WR(188), rt, st, th, -90, 90)
        g.add_arc(w2, rb, WR(204), rb, st, th, -90, 90)
    glyphs["B"] = make(g_B, 1.0, 0.78)

    glyphs["C"] = make(
        lambda g: g.add_arc(W(350), CAP / 2, W(346), CAP / 2 + OV, st, th, AP, 360 - AP, cut_shift_deg=7.0),
        0.7, 0.62
    )

    def g_D(g):
        w0 = WR(185)
        g.add_rect(0, 0, st, CAP)
        g.add_rect(st * 0.4, CAP - th, w0, CAP)
        g.add_rect(st * 0.4, 0, w0, th)
        g.add_arc(w0, CAP / 2, W(342), CAP / 2, st, th, -90, 90)
    glyphs["D"] = make(g_D, 1.0, 0.7)

    def g_E(g):
        # P0: Flush inner joins, zero protruding edges
        g.add_rect(0, 0, st, CAP)
        g.add_rect(st * 0.5, CAP - th, WR(418), CAP)
        g.add_rect(st * 0.5, CAP * 0.50, WR(362), CAP * 0.50 + th)
        g.add_rect(st * 0.5, 0, WR(432), th)
    glyphs["E"] = make(g_E, 1.0, 0.72)

    def g_F(g):
        g.add_rect(0, 0, st, CAP)
        g.add_rect(st * 0.5, CAP - th, WR(410), CAP)
        g.add_rect(st * 0.5, CAP * 0.495, WR(350), CAP * 0.495 + th)
    glyphs["F"] = make(g_F, 1.0, 0.58)

    def g_G(g):
        # Razor-clean Google Sans / Futura style G: smooth continuous arc to exact midline (360°),
        # crisp horizontal crossbar meeting inner right edge — ZERO downward spur, ZERO seam!
        rx = W(350)
        ry = CAP / 2 + OV
        y_mid = CAP / 2
        # Arc stops cleanly at y_mid + th*0.5 (exact top of crossbar) on the right side
        deg_end = 360.0 + math.degrees(math.asin(min(0.9, (th * 0.5) / ry)))
        g.add_arc(rx, y_mid, rx, ry, st, th, AP - 2, deg_end, cut_shift_deg=4.0)
        # Compute exact right inner/outer x at y_mid so crossbar is 100% flush with arc
        g.add_rect(rx + 12, y_mid - th * 0.5, rx * 2 - 2, y_mid + th * 0.5)
    glyphs["G"] = make(g_G, 0.7, 0.78)

    def g_H(g):
        w = WR(460)
        g.add_rect(0, 0, st, CAP)
        g.add_rect(w, 0, w + st, CAP)
        g.add_rect(st * 0.5, CAP * 0.505, w + st * 0.5, CAP * 0.505 + th)
    glyphs["H"] = make(g_H, 1.0, 1.0)

    glyphs["I"] = make(lambda g: g.add_rect(0, 0, st, CAP), 1.05, 1.05)

    def g_J(g):
        # Compact, poised bottom hook aligned optically with U & G (zero bottom sink!)
        w = WR(296)
        cx = w - st * 0.5
        y_bot = th * 0.5 + 2
        segs = [
            ((cx, CAP), (cx, CAP * 0.55), (cx, CAP * 0.34), (cx, CAP * 0.26)),
            ((cx, CAP * 0.26), (cx, y_bot), (w * 0.64, y_bot), (w * 0.46, y_bot)),
            ((w * 0.46, y_bot), (w * 0.18, y_bot), (26, CAP * 0.11), (18, CAP * 0.24)),
        ]
        g.add_stroke(sample_beziers(segs, steps=32), st, th * 1.02, cut_angle_deg=8.0)
    glyphs["J"] = make(g_J, 0.55, 1.0)

    def g_K(g):
        # 100% flush analytical K: upper arm buried cleanly inside stem; lower leg's top edge lies strictly inside upper arm
        w_top = W(432)
        w_bot = W(446)
        g.add_rect(0, 0, st, CAP)
        # Upper arm line: left edge goes from (st*0.2, CAP*0.30) to (w_top-ST_THIN, CAP)
        # Right edge parallel shifted +ST_THIN horizontally -> buried inside stem, zero exposed bottom cut
        x0_l, y0_l = st * 0.25, CAP * 0.28
        x1_l, y1_l = w_top - ST_THIN, CAP
        g.add_poly([(x0_l, y0_l), (x0_l + ST_THIN, y0_l), (w_top, CAP), (x1_l, CAP)], ccw=True)
        # Exact points on upper arm's left edge (t1=0.22) and right edge (t2=0.34) so lower leg never protrudes!
        t1, t2 = 0.24, 0.36
        p_tl = (x0_l + (x1_l - x0_l) * t1 + ST_THIN * 0.25, y0_l + (y1_l - y0_l) * t1)
        p_tr = (x0_l + ST_THIN + (w_top - (x0_l + ST_THIN)) * t2 - 4, y0_l + (y1_l - y0_l) * t2)
        g.add_poly([p_tl, p_tr, (w_bot, 0), (w_bot - st, 0)], ccw=True)
    glyphs["K"] = make(g_K, 1.0, 0.48)

    def g_L(g):
        g.add_rect(0, 0, st, CAP)
        g.add_rect(st * 0.5, 0, WR(388), th)
    glyphs["L"] = make(g_L, 1.0, 0.52)

    def g_M(g):
        # Blue-circle fix: exact shared top-right & top-left flat vertices — zero spike/step at top-right!
        w = W(668)
        mid = w * 0.5
        top_l = W(44)
        top_r = w - W(44)
        y_val = 56
        ah = 16
        # Left outer leg & right outer leg cleanly aligned with inner V at top_l and top_r
        g.add_poly([(0, 0), (ST_THIN, 0), (top_l + ST_THIN, CAP), (top_l, CAP)], ccw=True)
        g.add_poly([(top_r - st, CAP), (top_r, CAP), (w, 0), (w - st, 0)], ccw=True)
        # Inner V strictly inside [top_l, top_r] so top-right corner is 100% flush!
        xl0 = top_l
        xr0 = top_r
        w_l = st * 0.94
        w_r = st * 0.94
        h = CAP - y_val
        sl_l = (mid - ah - xl0) / h
        sl_r = (xr0 - (mid + ah)) / h
        dy = (xr0 - w_r - (xl0 + w_l)) / (sl_l + sl_r)
        y_in = CAP - dy
        x_in = (xl0 + w_l) + sl_l * dy
        g.add_poly([
            (xl0, CAP), (xl0 + w_l, CAP), (x_in, y_in), (xr0 - w_r, CAP), (xr0, CAP),
            (mid + ah, y_val), (mid - ah, y_val)
        ], ccw=True)
    glyphs["M"] = make(g_M, 0.82, 0.82)

    def g_N(g):
        # P0: Clean N with exact flush top-left and bottom-right corners (no overshoot spike)
        w = W(512)
        g.add_rect(0, 0, ST_THIN, CAP)
        g.add_rect(w - ST_THIN, 0, w, CAP)
        g.add_poly([(0, CAP), (st * 0.96, CAP), (w, 0), (w - st * 0.96, 0)])
    glyphs["N"] = make(g_N, 1.0, 1.0)

    glyphs["O"] = make(
        lambda g: g.add_ring(W(355), CAP / 2, W(355), CAP / 2 + OV, st, th),
        0.65, 0.65
    )

    def g_P(g):
        w0 = WR(222)
        g.add_rect(0, 0, st, CAP)
        g.add_rect(st * 0.5, CAP - th, w0, CAP)
        g.add_rect(st * 0.5, CAP * 0.44, w0, CAP * 0.44 + th)
        r = (CAP - CAP * 0.44) * 0.5
        g.add_arc(w0, CAP - r, WR(206), r, st, th, -90, 90)
    glyphs["P"] = make(g_P, 1.0, 0.62)

    def g_Q(g):
        # User redline: echo Quastars Logo's signature Q — open/sliced bottom-right ring with bold orbital diagonal tail
        cx, cy = W(355), CAP / 2
        rx, ry = W(355), CAP / 2 + OV
        # Main ring cleanly open at bottom-right where the orbital slash passes through (just like the Logo Q!)
        g.add_arc(cx, cy, rx, ry, st, th, -36, 294, cut_shift_deg=0.0)
        # Bold clean diagonal slash originating inside lower-middle and extending sharply down-right
        g.add_poly([
            (cx - W(45), cy - ry * 0.22),
            (cx + W(58), cy - ry * 0.22),
            (cx + rx * 0.82, -62),
            (cx + rx * 0.82 - st * 1.05, -62),
        ], ccw=True)
    glyphs["Q"] = make(g_Q, 0.65, 0.55)

    def g_R(g):
        # User redline: tuck R leg inward for tighter, more poised stance
        g_P(g)
        diag(g, WR(195), CAP * 0.46, W(378), 0, st)
    glyphs["R"] = make(g_R, 1.0, 0.58)

    def g_S(g):
        w = WR(468)
        h = CAP
        segs = [
            ((w * 0.85, h * 0.84), (w * 0.77, h * 1.015), (w * 0.21, h * 1.02), (w * 0.145, h * 0.81)),
            ((w * 0.145, h * 0.81), (w * 0.085, h * 0.61), (w * 0.36, h * 0.55), (w * 0.54, h * 0.505)),
            ((w * 0.54, h * 0.505), (w * 0.90, h * 0.42), (w * 0.955, h * 0.23), (w * 0.84, h * 0.11)),
            ((w * 0.84, h * 0.11), (w * 0.70, -h * 0.03), (w * 0.14, -h * 0.025), (w * 0.065, h * 0.175)),
        ]
        g.add_stroke(sample_beziers(segs, steps=28), st * 0.96, th * 1.02, taper_start=0.90, taper_end=0.90, cut_angle_deg=9.0)
    glyphs["S"] = make(g_S, 0.72, 0.72)

    def g_T(g):
        w = WR(500)
        g.add_rect((w - st) * 0.5, 0, (w + st) * 0.5, CAP - th * 0.3)
        g.add_rect(0, CAP - th, w, CAP)
    glyphs["T"] = make(g_T, 0.38, 0.38)

    def g_U(g):
        # Razor-clean, truly round U: exact circular bottom semicircle (n=2.0) merged into one continuous closed outline
        w = W(506)
        r_out = w * 0.5
        y_c = r_out - OV  # exact center so bottom arc is a true smooth semicircle!
        steps = 64
        outer = [(0, CAP)]
        inner = [(st, CAP)]
        # Semicircle from pi (left) to 2*pi (right)
        for i in range(steps + 1):
            u = i / steps
            t = math.pi + math.pi * u
            ct, sv = math.cos(t), math.sin(t)
            # Outer: pure round circle (n=2.0)
            ox = r_out + r_out * ct
            oy = y_c + r_out * sv
            outer.append((ox, oy))
            # Inner: smoothly modulate horizontal thickness from st (left) to ST_THIN (right), vertical thickness = th
            wx = st * (1.0 - u) + ST_THIN * u
            irx = r_out - wx
            iry = r_out - th
            ix = r_out + irx * ct
            iy = y_c + iry * sv
            inner.append((ix, iy))
        outer.append((w, CAP))
        inner.append((w - ST_THIN, CAP))
        g.add_poly(outer + list(reversed(inner)), ccw=True)
    glyphs["U"] = make(g_U, 0.9, 0.9)

    def make_V_poly(g, x0, x1, y_bot, y_top, w_l, w_r, ah=18):
        """Draw a single clean constant-width V contour from x0..x1, y_bot..y_top."""
        mid = (x0 + x1) * 0.5
        h = y_top - y_bot
        sl_l = (mid - ah - x0) / h
        sl_r = (x1 - (mid + ah)) / h
        dy = (x1 - w_r - (x0 + w_l)) / (sl_l + sl_r)
        y_in = y_top - dy
        x_in = (x0 + w_l) + sl_l * dy
        g.add_poly([
            (x0, y_top), (x0 + w_l, y_top), (x_in, y_in), (x1 - w_r, y_top), (x1, y_top),
            (mid + ah, y_bot), (mid - ah, y_bot)
        ], ccw=True)

    def g_V(g):
        make_V_poly(g, 0, W(582), 0, CAP, st, ST_THIN, ah=18)
    glyphs["V"] = make(g_V, 0.32, 0.32)

    def g_W(g):
        w = W(805)
        xm = w * 0.5
        overlap = ST_THIN * 0.55
        make_V_poly(g, 0, xm + overlap, 0, CAP, st * 0.95, ST_THIN, ah=16)
        make_V_poly(g, xm - overlap, w, 0, CAP, st * 0.95, ST_THIN, ah=16)
    glyphs["W"] = make(g_W, 0.32, 0.32)

    def g_X(g):
        w = W(518)
        diag(g, 0, CAP, w - st, 0, st)
        diag(g, 0, 0, w - ST_THIN, CAP, ST_THIN)
    glyphs["X"] = make(g_X, 0.48, 0.48)

    def g_Y(g):
        w = W(540)
        mid = w * 0.5
        diag(g, 0, CAP, mid - st * 0.5, CAP * 0.42, st)
        diag(g, mid - st * 0.32, CAP * 0.42, w - ST_THIN, CAP, ST_THIN)
        g.add_rect(mid - st * 0.5, 0, mid + st * 0.5, CAP * 0.45)
    glyphs["Y"] = make(g_Y, 0.38, 0.38)

    def g_Z(g):
        # Blue-circle fix: single unified 10-vertex Z polygon — 100% zero corner protrusion at top-right & bottom-left!
        w = WR(472)
        h = CAP
        # Slope of diagonal inner edges
        dx = w - st
        dy = h - 2 * th
        # Exact intersection where diagonal outer edge meets top-right (w, h - th) and bottom-left (0, th)
        g.add_poly([
            (0, h), (w, h), (w, h - th),
            (st * 1.15, th), (w, th), (w, 0),
            (0, 0), (0, th),
            (w - st * 1.15, h - th), (0, h - th),
        ], ccw=True)
    glyphs["Z"] = make(g_Z, 0.7, 0.7)

    # === LOWERCASE (P1: o/e/g/a narrowed ~4-5% for refined editorial rhythm) ===
    def g_a(g):
        w = W(466)
        g.add_ring(w * 0.475, XH / 2, w * 0.475, XH / 2 + OV, st_lc, th_lc, inner_offset_x=5.0)
        g.add_rect(w - st_lc, 0, w, XH)
    glyphs["a"] = make(g_a, 0.68, 0.90)

    def g_b(g):
        g.add_rect(0, 0, st_lc, CAP + 22)
        g.add_ring(W(242), XH / 2, W(236), XH / 2 + OV, st_lc, th_lc, inner_offset_x=-5.0)
    glyphs["b"] = make(g_b, 0.92, 0.68)

    glyphs["c"] = make(
        lambda g: g.add_arc(W(238), XH / 2, W(236), XH / 2 + OV, st_lc, th_lc, AP, 360 - AP, cut_shift_deg=7.5),
        0.72, 0.62
    )

    def g_d(g):
        w = W(468)
        g.add_rect(w - st_lc, 0, w, CAP + 22)
        g.add_ring(w - W(242), XH / 2, W(236), XH / 2 + OV, st_lc, th_lc, inner_offset_x=5.0)
    glyphs["d"] = make(g_d, 0.68, 0.92)

    def g_e(g):
        # P1: Slightly narrower (-5%), wider open breathing aperture (326 deg), crisp 10-deg angled lower cut, flush crossbar
        rx = W(238)
        g.add_arc(rx, XH / 2, rx, XH / 2 + OV, st_lc, th_lc, 0, 326, cut_shift_deg=8.0)
        g.add_rect(st_lc * 0.55, XH * 0.485, rx * 2 - st_lc * 0.25, XH * 0.485 + th_lc)
    glyphs["e"] = make(g_e, 0.7, 0.7)

    def g_f(g):
        cx = W(74) + st_lc * 0.5
        segs = [
            ((cx, 0), (cx, CAP * 0.4), (cx, CAP - 165), (cx, CAP - 125)),
            ((cx, CAP - 125), (cx, CAP + 10), (W(190), CAP + 10), (W(260), CAP - 12)),
        ]
        g.add_stroke(sample_beziers(segs, steps=24), st_lc, th_lc * 1.02, cut_angle_deg=8.0)
        g.add_rect(0, XH - th_lc, W(250), XH)
    glyphs["f"] = make(g_f, 0.4, 0.38)

    def g_g(g):
        # P1: Narrower bowl (-5%), shorter upturned tail (no rightward heavy sag!)
        w = W(466)
        g.add_ring(w - W(240), XH / 2, W(232), XH / 2 + OV, st_lc, th_lc, inner_offset_x=5.0)
        cx_stem = w - st_lc * 0.5
        segs = [
            ((cx_stem, XH), (cx_stem, XH * 0.45), (cx_stem, 32), (cx_stem, -16)),
            ((cx_stem, -16), (cx_stem, -138), (w * 0.70, DESC + th_lc * 0.55), (w * 0.46, DESC + th_lc * 0.55)),
            ((w * 0.46, DESC + th_lc * 0.55), (w * 0.27, DESC + th_lc * 0.55), (w * 0.16, DESC + 48), (w * 0.12, DESC + 88)),
        ]
        g.add_stroke(sample_beziers(segs, steps=30), st_lc, th_lc * 1.03, taper_start=1.0, taper_end=0.90, cut_angle_deg=10.0)
    glyphs["g"] = make(g_g, 0.68, 0.88)

    def g_h(g):
        # P0: Continuous cubic shoulder arch with lively rise
        w = W(448)
        g.add_rect(0, 0, st_lc, CAP + 22)
        draw_shoulder_arch(g, st_lc, w, 0, XH, st_lc, th_lc)
    glyphs["h"] = make(g_h, 0.92, 0.92)

    def g_i(g):
        # P1 v3.2: Restraint (-20% width vs v3.1) so 'i' blends seamlessly into words without looking dark/heavy
        sw_b = st_lc * 0.54
        sw_t = st_lc * 0.33
        sh_b = th_lc * 0.62
        sh_t = th_lc * 0.52
        br_b = st_lc * 0.42
        br_t = st_lc * 0.32
        concave_stem(g, sw_b, 0, XH, st_lc, sw_b=sw_b, sw_t=sw_t, sh_b=sh_b, sh_t=sh_t, br_b=br_b, br_t=br_t)
        r = st_lc * 0.56
        g.add_poly(superellipse_pts(sw_b + st_lc * 0.5, XH + 122, r, r, n=2.0, steps=36)[:-1], ccw=True)
    glyphs["i"] = make(g_i, 0.76, 0.76)

    def g_j(g):
        cx_stem = W(142)
        segs = [
            ((cx_stem, XH), (cx_stem, 40), (cx_stem, -20), (cx_stem, -55)),
            ((cx_stem, -55), (cx_stem, -148), (cx_stem - W(68), DESC + th_lc * 0.5), (cx_stem - W(138), DESC + th_lc * 0.5 + 22)),
        ]
        g.add_stroke(sample_beziers(segs, steps=26), st_lc, th_lc * 1.03, taper_end=0.90, cut_angle_deg=9.0)
        concave_stem(g, cx_stem - st_lc * 0.5, XH - 110, XH, st_lc, sw_t=st_lc * 0.27, sh_t=th_lc * 0.48, br_t=st_lc * 0.26, left_top_only=True)
        r = st_lc * 0.56
        g.add_poly(superellipse_pts(cx_stem, XH + 122, r, r, n=2.0, steps=36)[:-1], ccw=True)
    glyphs["j"] = make(g_j, 0.55, 0.92)

    def g_k(g):
        # Same 100% flush analytical geometry as uppercase K
        w_top = W(378)
        w_bot = W(392)
        g.add_rect(0, 0, st_lc, CAP + 22)
        x0_l, y0_l = st_lc * 0.25, XH * 0.26
        x1_l, y1_l = w_top - ST_LC_THIN, XH
        g.add_poly([(x0_l, y0_l), (x0_l + ST_LC_THIN, y0_l), (w_top, XH), (x1_l, XH)], ccw=True)
        t1, t2 = 0.24, 0.38
        p_tl = (x0_l + (x1_l - x0_l) * t1 + ST_LC_THIN * 0.25, y0_l + (y1_l - y0_l) * t1)
        p_tr = (x0_l + ST_LC_THIN + (w_top - (x0_l + ST_LC_THIN)) * t2 - 4, y0_l + (y1_l - y0_l) * t2)
        g.add_poly([p_tl, p_tr, (w_bot, 0), (w_bot - st_lc, 0)], ccw=True)
    glyphs["k"] = make(g_k, 0.92, 0.48)

    def g_l(g):
        # P1 v3.2: Restrained (-20%) subtle concave flare matching refined 'i'
        sw_b = st_lc * 0.27
        sw_t = st_lc * 0.22
        concave_stem(g, sw_b, 0, CAP + 22, st_lc, sw_b=sw_b, sw_t=sw_t, sh_b=th_lc * 0.52, sh_t=th_lc * 0.48, br_b=st_lc * 0.30, br_t=st_lc * 0.26, left_top_only=True)
    glyphs["l"] = make(g_l, 0.80, 0.80)

    def g_m(g):
        # P0: Continuous cubic-bezier twin shoulders
        u = W(352)
        g.add_rect(0, 0, st_lc * 0.96, XH)
        draw_shoulder_arch(g, st_lc * 0.96, u + st_lc * 0.96, 0, XH, st_lc * 0.96, th_lc)
        draw_shoulder_arch(g, u + st_lc * 0.96, u * 2 + st_lc * 0.96, 0, XH, st_lc * 0.96, th_lc)
    glyphs["m"] = make(g_m, 0.92, 0.92)

    def g_n(g):
        # P0: Continuous cubic-bezier shoulder
        w = W(448)
        g.add_rect(0, 0, st_lc, XH)
        draw_shoulder_arch(g, st_lc, w, 0, XH, st_lc, th_lc)
    glyphs["n"] = make(g_n, 0.92, 0.92)

    glyphs["o"] = make(
        # P1: Narrowed ~5% + DNA 1 outer-round / inner-taut
        lambda g: g.add_ring(W(248), XH / 2, W(248), XH / 2 + OV, st_lc, th_lc),
        0.65, 0.65
    )

    def g_p(g):
        g.add_rect(0, DESC, st_lc, XH)
        g.add_ring(W(242), XH / 2, W(236), XH / 2 + OV, st_lc, th_lc, inner_offset_x=-5.0)
    glyphs["p"] = make(g_p, 0.92, 0.68)

    def g_q(g):
        w = W(468)
        g.add_rect(w - st_lc, DESC, w, XH)
        g.add_ring(w - W(242), XH / 2, W(236), XH / 2 + OV, st_lc, th_lc, inner_offset_x=5.0)
    glyphs["q"] = make(g_q, 0.68, 0.92)

    def g_r(g):
        # P0: Smooth continuous rising shoulder + DNA 2 crisp angled terminal
        g.add_rect(0, 0, st_lc, XH)
        x_join = st_lc * 0.56
        y_join = XH - 178
        segs = [
            ((x_join, y_join), (st_lc + 14, XH - 28), (W(195), XH + 6 - th_lc * 0.5), (W(275), XH - 8 - th_lc * 0.5)),
        ]
        g.add_stroke(sample_beziers(segs, steps=22), st_lc, th_lc * 1.04, taper_start=0.72, taper_end=0.95, cut_angle_deg=10.0)
    glyphs["r"] = make(g_r, 0.92, 0.38)

    def g_s(g):
        w = WR(384)
        h = XH
        segs = [
            ((w * 0.86, h * 0.82), (w * 0.77, h * 1.02), (w * 0.21, h * 1.03), (w * 0.14, h * 0.80)),
            ((w * 0.14, h * 0.80), (w * 0.08, h * 0.59), (w * 0.37, h * 0.54), (w * 0.56, h * 0.495)),
            ((w * 0.56, h * 0.495), (w * 0.91, h * 0.41), (w * 0.955, h * 0.22), (w * 0.84, h * 0.10)),
            ((w * 0.84, h * 0.10), (w * 0.70, -h * 0.03), (w * 0.14, -h * 0.025), (w * 0.065, h * 0.18)),
        ]
        g.add_stroke(sample_beziers(segs, steps=28), st_lc * 0.96, th_lc * 1.02, taper_start=0.90, taper_end=0.90, cut_angle_deg=9.0)
    glyphs["s"] = make(g_s, 0.72, 0.72)

    def g_t(g):
        # P1: Clean stem + subtle bottom right micro-curve echoing the soft concave DNA
        cx = W(82) + st_lc * 0.5
        segs = [
            ((cx, CAP - 65), (cx, XH * 0.5), (cx, 130), (cx, 95)),
            ((cx, 95), (cx, 18), (cx + 42, th_lc * 0.5), (cx + 122, th_lc * 0.5 + 4)),
        ]
        g.add_stroke(sample_beziers(segs, steps=24), st_lc, th_lc * 1.02, cut_angle_deg=10.0)
        g.add_rect(0, XH - th_lc, W(258), XH)
    glyphs["t"] = make(g_t, 0.38, 0.44)

    def g_u(g):
        # Mirror continuous shoulder for 'u'
        w = W(448)
        g.add_rect(w - st_lc, 0, w, XH)
        cx_l = st_lc * 0.5
        x_join = w - st_lc * 0.58
        y_join = 176
        valley_x = w * 0.48
        valley_y = th_lc * 0.5 - OV * 0.55
        segs = [
            ((cx_l, XH), (cx_l, XH * 0.5), (cx_l, 220), (cx_l, 178)),
            ((cx_l, 178), (cx_l, 48), (valley_x - 65, valley_y), (valley_x, valley_y)),
            ((valley_x, valley_y), (w - st_lc - 14, 22), (x_join, y_join), (x_join, y_join)),
        ]
        g.add_stroke(sample_beziers(segs, steps=26), st_lc, th_lc * 1.03, taper_start=1.0, taper_end=0.72)
    glyphs["u"] = make(g_u, 0.92, 0.92)

    def g_v(g):
        make_V_poly(g, 0, W(454), 0, XH, st_lc, ST_LC_THIN, ah=15)
    glyphs["v"] = make(g_v, 0.34, 0.34)

    def g_w(g):
        w = W(672)
        xm = w * 0.5
        overlap = ST_LC_THIN * 0.55
        make_V_poly(g, 0, xm + overlap, 0, XH, st_lc * 0.94, ST_LC_THIN, ah=14)
        make_V_poly(g, xm - overlap, w, 0, XH, st_lc * 0.94, ST_LC_THIN, ah=14)
    glyphs["w"] = make(g_w, 0.34, 0.34)

    def g_x(g):
        w = W(432)
        diag(g, 0, XH, w - st_lc, 0, st_lc)
        diag(g, 0, 0, w - ST_LC_THIN, XH, ST_LC_THIN)
    glyphs["x"] = make(g_x, 0.46, 0.46)

    def g_y(g):
        # User redline: seamless aligned V meeting cleanly on baseline, right stroke flows straight down to descender
        w = W(454)
        # Right diagonal goes straight from top-right (w, XH) through (x_bot, 0) down to (x_desc, DESC)
        x_top_r = w
        x_desc = w * 0.22
        slope = (x_top_r - x_desc) / (XH - DESC)
        # Point on right diagonal outer edge at y = 0:
        x_meet = x_desc + slope * (0 - DESC)
        # Right stroke (thin, constant width ST_LC_THIN)
        g.add_poly([
            (x_desc, DESC), (x_desc + ST_LC_THIN, DESC),
            (x_top_r, XH), (x_top_r - ST_LC_THIN, XH)
        ], ccw=True)
        # Left stroke (thick st_lc) converges seamlessly into the right stroke at y=0
        g.add_poly([
            (0, XH), (st_lc, XH),
            (x_meet + ST_LC_THIN * 0.55, 0), (x_meet - st_lc * 0.35, 0)
        ], ccw=True)
    glyphs["y"] = make(g_y, 0.34, 0.34)

    def g_z(g):
        # Single unified 10-vertex z polygon — 100% flush corners
        w = WR(395)
        h = XH
        g.add_poly([
            (0, h), (w, h), (w, h - th_lc),
            (st_lc * 1.15, th_lc), (w, th_lc), (w, 0),
            (0, 0), (0, th_lc),
            (w - st_lc * 1.15, h - th_lc), (0, h - th_lc),
        ], ccw=True)
    glyphs["z"] = make(g_z, 0.65, 0.65)

    # === DIGITS ===
    glyphs["zero"] = make(lambda g: g.add_ring(W(272), CAP / 2, W(268), CAP / 2 + OV, st, th), 0.72, 0.72)

    def g_1(g):
        # Blue-circle fix: single unified 7-vertex polygon — flat top at CAP, zero protruding top spike!
        x_s = W(138)
        g.add_poly([
            (x_s, 0), (x_s + st, 0), (x_s + st, CAP), (x_s - 6, CAP),
            (0, CAP * 0.76 + th * 0.45), (0, CAP * 0.76 - th * 0.45),
            (x_s, CAP - th * 1.25),
        ], ccw=True)
    glyphs["one"] = make(g_1, 0.7, 0.88)

    def g_2(g):
        w = W(456)
        segs = [
            ((w * 0.11, CAP * 0.77), (w * 0.12, CAP * 1.02), (w * 0.87, CAP * 1.03), (w * 0.87, CAP * 0.74)),
            ((w * 0.87, CAP * 0.74), (w * 0.87, CAP * 0.52), (w * 0.54, CAP * 0.34), (w * 0.12, th * 0.65)),
        ]
        g.add_stroke(sample_beziers(segs, steps=34), st * 0.96, th * 1.02, cut_angle_deg=5.0)
        g.add_rect(w * 0.06, 0, w * 0.94, th)
    glyphs["two"] = make(g_2, 0.75, 0.75)

    def g_3(g):
        # Blue-circle fix: clean waist left terminal — horizontal tangent at exact shared endpoint (zero crossed spike!)
        w = W(462)
        h = CAP
        y_w = h * 0.53
        x_w = w * 0.36
        # Top curve ends strictly horizontally at (x_w, y_w); bottom curve starts strictly horizontally at (x_w, y_w)
        segs_top = [
            ((w * 0.15, h * 0.84), (w * 0.22, h * 1.02), (w * 0.84, h * 1.02), (w * 0.84, h * 0.76)),
            ((w * 0.84, h * 0.76), (w * 0.84, y_w + 18), (w * 0.64, y_w), (x_w, y_w)),
        ]
        segs_bot = [
            ((x_w, y_w), (w * 0.68, y_w), (w * 0.90, y_w - 18), (w * 0.90, h * 0.27)),
            ((w * 0.90, h * 0.27), (w * 0.90, -h * 0.025), (w * 0.20, -h * 0.025), (w * 0.10, h * 0.17)),
        ]
        g.add_stroke(sample_beziers(segs_top, steps=34), st * 0.93, th, cut_angle_deg=0.0)
        g.add_stroke(sample_beziers(segs_bot, steps=34), st * 0.96, th, cut_angle_deg=0.0)
    glyphs["three"] = make(g_3, 0.75, 0.75)

    def g_4(g):
        # Blue-circle fix: clean bottom-left corner with zero notch/step (diagonal merges cleanly into horizontal bar)
        w = W(500)
        x_stem = w * 0.72 - st * 0.5
        h_bar = round(th * 1.02)
        y_bar_bot = CAP * 0.25
        y_bar_top = y_bar_bot + h_bar
        g.add_rect(x_stem, 0, x_stem + st, CAP)
        g.add_rect(0, y_bar_bot, w, y_bar_top)
        # Diagonal outer left edge meets horizontal bar cleanly at (0, y_bar_top) -> (x_stem, CAP)
        # Inner edge parallel offset by ST_THIN horizontally, buried cleanly into stem & bar!
        x_tl = x_stem + st * 0.08
        x_tr = min(x_stem + st, x_tl + ST_THIN)
        g.add_poly([
            (0, y_bar_bot),
            (ST_THIN * 1.05, y_bar_bot),
            (x_tr, CAP),
            (x_tl, CAP),
            (0, y_bar_top),
        ], ccw=True)
    glyphs["four"] = make(g_4, 0.65, 0.65)

    def g_5(g):
        # Blue-circle fix: smooth seamless stem-to-bowl transition (zero step/notch on left waist!)
        w = W(462)
        h = CAP
        x_l = w * 0.14
        # Top bar + left stem going cleanly down to bowl spring point
        g.add_rect(x_l, h - th, w * 0.84, h)
        g.add_rect(x_l, h * 0.44, x_l + ST_THIN, h)
        # Bowl starts cleanly inside the vertical stem at (x_l + ST_THIN*0.5, h*0.46)
        segs = [
            ((x_l + ST_THIN * 0.5, h * 0.46), (w * 0.28, h * 0.59), (w * 0.90, h * 0.59), (w * 0.90, h * 0.28)),
            ((w * 0.90, h * 0.28), (w * 0.90, -h * 0.025), (w * 0.22, -h * 0.025), (w * 0.10, h * 0.16)),
        ]
        g.add_stroke(sample_beziers(segs, steps=36), st * 0.96, th, taper_start=0.86, cut_angle_deg=0.0)
    glyphs["five"] = make(g_5, 0.75, 0.75)

    def _build_6_contours(g, w, rotate_180=False):
        """Blue-circle fix: SINGLE continuous outer silhouette (top arc + bowl outer seamlessly merged) + clean inner round hole -> 0% seam on 6 & 9!"""
        h = CAP
        st_w = st * 0.96
        rx = w * 0.44
        ry = h * 0.305 + OV * 0.5
        cx = w * 0.50
        cy = ry - OV * 0.7

        rx_a = rx * 1.44
        ry_a = (h + OV * 0.6) - cy
        x_ac = (cx - rx) + rx_a
        deg_top = 74.0

        # Build ONE continuous outer contour for 6:
        # 1) Upper arc outer edge from deg_top -> 180° (exact 9-o'clock point (cx-rx, cy))
        # 2) Lower bowl outer edge from 180° -> 360° -> 130° (entering the upper arc inner side cleanly!)
        # 3) Upper arc inner edge from ~170° back up to deg_top
        s1, s2 = 44, 64
        out_top = []
        for i in range(s1 + 1):
            t = math.radians(deg_top + (180.0 - deg_top) * i / s1)
            ct, sv = math.cos(t), math.sin(t)
            out_top.append((x_ac + rx_a * math.copysign(abs(ct) ** (2.0 / 2.04), ct),
                            cy + ry_a * math.copysign(abs(sv) ** (2.0 / 2.04), sv)))

        out_bowl = []
        # Continue seamlessly from 180° -> 360° -> 485° (125° on top-left of bowl, where inner arc meets bowl top)
        for i in range(1, s2 + 1):
            t = math.radians(180.0 + (486.0 - 180.0) * i / s2)
            ct, sv = math.cos(t), math.sin(t)
            out_bowl.append((cx + rx * math.copysign(abs(ct) ** (2.0 / 2.04), ct),
                             cy + ry * math.copysign(abs(sv) ** (2.0 / 2.04), sv)))

        in_top = []
        # Inner edge of upper arc from angle where it clears bowl top (~142°) back up to deg_top
        for i in range(s1 + 1):
            t = math.radians(146.0 + (deg_top - 146.0) * i / s1)
            ct, sv = math.cos(t), math.sin(t)
            in_top.append((x_ac + (rx_a - st_w) * math.copysign(abs(ct) ** (2.0 / 2.20), ct),
                           cy + (ry_a - th) * math.copysign(abs(sv) ** (2.0 / 2.20), sv)))

        outer_single = out_top + out_bowl + in_top
        inner_hole = superellipse_pts(cx, cy, max(4, rx - st_w), max(4, ry - th), n=2.24, steps=76)[:-1]

        # Gentle upright rotation (+5.2°) around glyph center
        ang = math.radians(5.2)
        ca, sa = math.cos(ang), math.sin(ang)
        rcx, rcy = w * 0.5, h * 0.5
        def rot_pts(pts):
            return [(rcx + (px - rcx) * ca - (py - rcy) * sa,
                     rcy + (px - rcx) * sa + (py - rcy) * ca) for px, py in pts]

        outer_single = rot_pts(outer_single)
        inner_hole = rot_pts(inner_hole)

        all_y = [p[1] for p in outer_single]
        ymin, ymax = min(all_y), max(all_y)
        sy = (h + 2 * OV) / (ymax - ymin)
        outer_single = [(px, (py - ymin) * sy - OV) for px, py in outer_single]
        inner_hole = [(px, (py - ymin) * sy - OV) for px, py in inner_hole]

        if rotate_180:
            outer_single = [(w - px, h - py) for px, py in outer_single]
            inner_hole = [(w - px, h - py) for px, py in inner_hole]

        g.add_poly(outer_single, ccw=True)
        g.add_poly(inner_hole, ccw=False)

    def g_6(g):
        _build_6_contours(g, W(472), rotate_180=False)
    glyphs["six"] = make(g_6, 0.75, 0.75)

    def g_7(g):
        # Blue-circle fix: single unified 6-vertex polygon — 100% seamless top-right corner!
        w = W(456)
        x_bl = w * 0.18
        # Inner right corner where bottom of top bar meets inner edge of diagonal
        g.add_poly([
            (0, CAP), (w, CAP), (w, CAP - th * 0.85),
            (x_bl + st, 0), (x_bl, 0),
            (w - st * 1.05, CAP - th), (0, CAP - th),
        ], ccw=True)
    glyphs["seven"] = make(g_7, 0.65, 0.65)

    def g_8(g):
        # Softened waist on 8: balanced upper (0.41) & lower (0.47) ovals overlapping smoothly at waist
        w = W(466)
        g.add_ring(w * 0.5, CAP * 0.745, w * 0.405, CAP * 0.255 + OV, st * 0.92, th)
        g.add_ring(w * 0.5, CAP * 0.275, w * 0.475, CAP * 0.275 + OV, st * 0.96, th)
    glyphs["eight"] = make(g_8, 0.75, 0.75)

    def g_9(g):
        # Exact 180° rotational twin of the smooth spiral 6 (zero right-shoulder kink!)
        _build_6_contours(g, W(472), rotate_180=True)
    glyphs["nine"] = make(g_9, 0.75, 0.75)

    # === COMPLETE PUNCTUATION & SYMBOLS (Unified 1.20:1 Geometric Sans DNA) ===
    r_dot = st_lc * 0.56
    def add_dot(g, cx, cy, r=r_dot):
        g.add_poly(superellipse_pts(cx, cy, r, r, n=2.0, steps=28)[:-1], ccw=True)

    def add_comma_shape(g, cx, cy, r=r_dot, tail_scale=1.0):
        add_dot(g, cx, cy, r)
        # Smooth curved tapered tail sweeping cleanly down-left (~23% longer for crisp small-size legibility)
        L = 3.12 * tail_scale
        segs_outer = [((cx + r * 0.92, cy - r * 0.05),
                       (cx + r * 0.98, cy - r * (1.35 * tail_scale)),
                       (cx + r * 0.25, cy - r * (2.55 * tail_scale)),
                       (cx - r * 0.52, cy - r * L))]
        segs_inner = [((cx - r * 1.02, cy - r * (L - 0.28 * tail_scale)),
                       (cx - r * 0.28, cy - r * (2.05 * tail_scale)),
                       (cx + r * 0.10, cy - r * (1.15 * tail_scale)),
                       (cx + r * 0.05, cy - r * 0.15))]
        pts = sample_beziers(segs_outer, steps=14) + sample_beziers(segs_inner, steps=14)
        g.add_poly(pts, ccw=True)

    glyphs["period"] = make(lambda g: add_dot(g, r_dot, r_dot), 0.72, 0.72)
    glyphs["comma"] = make(lambda g: add_comma_shape(g, r_dot, r_dot), 0.72, 0.72)
    glyphs["colon"] = make(lambda g: (add_dot(g, r_dot, r_dot), add_dot(g, r_dot, XH - r_dot * 1.4)), 0.78, 0.78)
    glyphs["semicolon"] = make(lambda g: (add_comma_shape(g, r_dot, r_dot), add_dot(g, r_dot, XH - r_dot * 1.4)), 0.78, 0.78)
    glyphs["periodcentered"] = make(lambda g: add_dot(g, r_dot, CAP * 0.46, r_dot * 0.9), 1.0, 1.0)
    glyphs["ellipsis"] = make(lambda g: (
        add_dot(g, r_dot, r_dot),
        add_dot(g, r_dot + 200, r_dot),
        add_dot(g, r_dot + 400, r_dot),
    ), 0.72, 0.72)

    glyphs["exclam"] = make(lambda g: (
        g.add_rect(r_dot - st * 0.48, 175, r_dot + st * 0.48, CAP),
        add_dot(g, r_dot, r_dot),
    ), 0.82, 0.82)

    def g_question(g):
        w = W(436)
        h = CAP
        segs = [
            ((w * 0.11, h * 0.77), (w * 0.13, h * 1.03), (w * 0.87, h * 1.03), (w * 0.87, h * 0.75)),
            ((w * 0.87, h * 0.75), (w * 0.87, h * 0.51), (w * 0.50, h * 0.49), (w * 0.50, h * 0.32)),
            ((w * 0.50, h * 0.32), (w * 0.50, h * 0.28), (w * 0.50, h * 0.24), (w * 0.50, 185)),
        ]
        g.add_stroke(sample_beziers(segs, steps=30), st * 0.94, th * 1.02)
        add_dot(g, w * 0.50, r_dot)
    glyphs["question"] = make(g_question, 0.7, 0.7)

    # Quotes & apostrophe
    r_q = r_dot * 1.12
    def add_open_quote(g, cx, cy, r=r_q):
        add_dot(g, cx, cy, r)
        g.add_poly([
            (cx - r * 0.85, cy + r * 0.15),
            (cx + r * 0.15, cy + r * 0.15),
            (cx + r * 1.05, cy + r * 2.55),
            (cx + r * 0.30, cy + r * 2.75),
        ], ccw=True)

    glyphs["quotesingle"] = make(lambda g: g.add_rect(0, CAP - 215, st * 0.78, CAP), 0.72, 0.72)
    glyphs["quotedbl"] = make(lambda g: (
        g.add_rect(0, CAP - 215, st * 0.76, CAP),
        g.add_rect(st * 1.48, CAP - 215, st * 2.24, CAP),
    ), 0.72, 0.72)
    glyphs["quoteright"] = make(lambda g: add_comma_shape(g, r_q, CAP - r_q, r_q, tail_scale=0.86), 0.62, 0.62)
    glyphs["quoteleft"] = make(lambda g: add_open_quote(g, r_q, CAP - r_q * 2.75, r_q), 0.62, 0.62)
    glyphs["quotedblright"] = make(lambda g: (
        add_comma_shape(g, r_q, CAP - r_q, r_q, tail_scale=0.86),
        add_comma_shape(g, r_q + st * 1.72, CAP - r_q, r_q, tail_scale=0.86),
    ), 0.62, 0.62)
    glyphs["quotedblleft"] = make(lambda g: (
        add_open_quote(g, r_q, CAP - r_q * 2.75, r_q),
        add_open_quote(g, r_q + st * 1.72, CAP - r_q * 2.75, r_q),
    ), 0.62, 0.62)

    # Dashes, underscore, slashes, bar
    glyphs["hyphen"] = make(lambda g: g.add_rect(0, XH * 0.54, W(250), XH * 0.54 + th), 0.82, 0.82)
    glyphs["endash"] = make(lambda g: g.add_rect(0, XH * 0.54, W(440), XH * 0.54 + th), 0.72, 0.72)
    glyphs["emdash"] = make(lambda g: g.add_rect(0, XH * 0.54, W(720), XH * 0.54 + th), 0.68, 0.68)
    glyphs["underscore"] = make(lambda g: g.add_rect(0, -135, W(460), -135 + th), 0.4, 0.4)
    glyphs["slash"] = make(lambda g: diag(g, 0, -60, W(245), CAP + 25, ST_THIN), 0.62, 0.62)
    glyphs["backslash"] = make(lambda g: diag(g, W(245), -60, 0, CAP + 25, ST_THIN), 0.62, 0.62)
    glyphs["bar"] = make(lambda g: g.add_rect(0, -120, st * 0.82, CAP + 60), 1.0, 1.0)

    # Brackets & parens
    def g_parenleft(g):
        segs = [((W(185), CAP + 40), (W(25), CAP * 0.64), (W(25), CAP * 0.12), (W(185), -145))]
        g.add_stroke(sample_beziers(segs, steps=30), st * 0.88, th * 0.96)
    def g_parenright(g):
        segs = [((W(20), CAP + 40), (W(180), CAP * 0.64), (W(180), CAP * 0.12), (W(20), -145))]
        g.add_stroke(sample_beziers(segs, steps=30), st * 0.88, th * 0.96)
    glyphs["parenleft"] = make(g_parenleft, 0.65, 0.45)
    glyphs["parenright"] = make(g_parenright, 0.45, 0.65)

    def g_bracketleft(g):
        # Single unified 8-vertex polygon — 100% flush corners, zero overlap shoulders
        w = W(198)
        sw = st * 0.86
        hb = th * 0.92
        y0, y1 = -130, CAP + 35
        g.add_poly([
            (0, y0), (w, y0), (w, y0 + hb), (sw, y0 + hb),
            (sw, y1 - hb), (w, y1 - hb), (w, y1), (0, y1),
        ], ccw=True)
    def g_bracketright(g):
        w = W(198)
        sw = st * 0.86
        hb = th * 0.92
        y0, y1 = -130, CAP + 35
        g.add_poly([
            (0, y0), (w, y0), (w, y1), (0, y1),
            (0, y1 - hb), (w - sw, y1 - hb), (w - sw, y0 + hb), (0, y0 + hb),
        ], ccw=True)
    glyphs["bracketleft"] = make(g_bracketleft, 0.72, 0.45)
    glyphs["bracketright"] = make(g_bracketright, 0.45, 0.72)

    def g_braceleft(g):
        ym = (CAP + 35 - 130) * 0.5
        segs = [
            ((W(216), CAP + 35), (W(112), CAP + 35), (W(112), CAP * 0.78), (W(112), ym + 95)),
            ((W(112), ym + 95), (W(112), ym + 32), (W(78), ym + 4), (W(32), ym)),
            ((W(32), ym), (W(78), ym - 4), (W(112), ym - 32), (W(112), ym - 95)),
            ((W(112), ym - 95), (W(112), -25), (W(112), -130), (W(216), -130)),
        ]
        g.add_stroke(sample_beziers(segs, steps=26), st * 0.86, th * 0.94)
    def g_braceright(g):
        ym = (CAP + 35 - 130) * 0.5
        segs = [
            ((W(20), CAP + 35), (W(124), CAP + 35), (W(124), CAP * 0.78), (W(124), ym + 95)),
            ((W(124), ym + 95), (W(124), ym + 32), (W(158), ym + 4), (W(204), ym)),
            ((W(204), ym), (W(158), ym - 4), (W(124), ym - 32), (W(124), ym - 95)),
            ((W(124), ym - 95), (W(124), -25), (W(124), -130), (W(20), -130)),
        ]
        g.add_stroke(sample_beziers(segs, steps=26), st * 0.86, th * 0.94)
    glyphs["braceleft"] = make(g_braceleft, 0.65, 0.5)
    glyphs["braceright"] = make(g_braceright, 0.5, 0.65)

    def g_less(g):
        ym = CAP * 0.44
        w = W(370)
        segs = [((w, ym + 205), (w * 0.5, ym + 102), (w * 0.25, ym + 51), (10, ym)),
                ((10, ym), (w * 0.25, ym - 51), (w * 0.5, ym - 102), (w, ym - 205))]
        g.add_stroke(sample_beziers(segs, steps=16), st * 0.88, th * 0.98)
    def g_greater(g):
        ym = CAP * 0.44
        w = W(370)
        segs = [((10, ym + 205), (w * 0.5, ym + 102), (w * 0.75, ym + 51), (w, ym)),
                ((w, ym), (w * 0.75, ym - 51), (w * 0.5, ym - 102), (10, ym - 205))]
        g.add_stroke(sample_beziers(segs, steps=16), st * 0.88, th * 0.98)
    glyphs["less"] = make(g_less, 0.7, 0.7)
    glyphs["greater"] = make(g_greater, 0.7, 0.7)

    # Math, tech & currency symbols
    def g_plus(g):
        w = W(400)
        ym = CAP * 0.44
        g.add_rect(0, ym - th * 0.5, w, ym + th * 0.5)
        g.add_rect(w * 0.5 - st * 0.46, ym - w * 0.5, w * 0.5 + st * 0.46, ym + w * 0.5)
    glyphs["plus"] = make(g_plus, 0.7, 0.7)

    def g_equal(g):
        w = W(400)
        ym = CAP * 0.44
        g.add_rect(0, ym + 68, w, ym + 68 + th)
        g.add_rect(0, ym - 68 - th, w, ym - 68)
    glyphs["equal"] = make(g_equal, 0.7, 0.7)

    def g_numbersign(g):
        w = W(475)
        # Two slanted verticals + two clean horizontals
        diag(g, W(82), 0, W(168), CAP, st * 0.84)
        diag(g, W(272), 0, W(358), CAP, st * 0.84)
        g.add_rect(0, CAP * 0.64, w, CAP * 0.64 + th * 0.94)
        g.add_rect(0, CAP * 0.27, w, CAP * 0.27 + th * 0.94)
    glyphs["numbersign"] = make(g_numbersign, 0.62, 0.62)

    def g_percent(g):
        w = W(640)
        diag(g, W(124), 0, W(444), CAP, ST_THIN * 0.90)
        g.add_ring(W(158), CAP * 0.750, W(138), CAP * 0.255, st * 0.72, th * 0.76)
        g.add_ring(W(482), CAP * 0.250, W(138), CAP * 0.255, st * 0.72, th * 0.76)
    glyphs["percent"] = make(g_percent, 0.62, 0.62)

    def g_ampersand(g):
        w = W(545)
        h = CAP
        segs = [
            ((w * 0.72, h * 0.76), (w * 0.68, h * 1.02), (w * 0.22, h * 1.02), (w * 0.20, h * 0.76)),
            ((w * 0.20, h * 0.76), (w * 0.18, h * 0.54), (w * 0.56, h * 0.30), (w * 0.90, 0)),
        ]
        segs2 = [
            ((w * 0.72, h * 0.76), (w * 0.72, h * 0.54), (w * 0.08, h * 0.42), (w * 0.08, h * 0.22)),
            ((w * 0.08, h * 0.22), (w * 0.08, -h * 0.02), (w * 0.56, -h * 0.02), (w * 0.88, h * 0.36)),
        ]
        g.add_stroke(sample_beziers(segs, steps=26), st * 0.92, th)
        g.add_stroke(sample_beziers(segs2, steps=28), st * 0.92, th)
    glyphs["ampersand"] = make(g_ampersand, 0.68, 0.58)

    def g_asterisk(g):
        cx, cy = W(175), CAP * 0.58
        r = 144
        w_arm = st * 0.62
        for k in range(3):
            ang = math.radians(90 + k * 60)
            dx, dy = r * math.cos(ang), r * math.sin(ang)
            nx, ny = -math.sin(ang) * w_arm * 0.5, math.cos(ang) * w_arm * 0.5
            g.add_poly([(cx - dx + nx, cy - dy + ny), (cx + dx + nx, cy + dy + ny),
                        (cx + dx - nx, cy + dy - ny), (cx - dx - nx, cy - dy - ny)], ccw=True)
    glyphs["asterisk"] = make(g_asterisk, 0.65, 0.65)

    def g_asciitilde(g):
        w = W(430)
        ym = CAP * 0.44
        segs = [((0, ym - 36), (w * 0.28, ym + 144), (w * 0.72, ym - 144), (w, ym + 36))]
        g.add_stroke(sample_beziers(segs, steps=28), st * 0.86, th * 0.96)
    glyphs["asciitilde"] = make(g_asciitilde, 0.65, 0.65)

    def g_asciicircum(g):
        w = W(310)
        y0, y1 = CAP * 0.54, CAP + 16
        segs = [((0, y0), (w * 0.25, (y0 + y1) * 0.5), (w * 0.5, y1), (w * 0.5, y1)),
                ((w * 0.5, y1), (w * 0.5, y1), (w * 0.75, (y0 + y1) * 0.5), (w, y0))]
        g.add_stroke(sample_beziers(segs, steps=16), st * 0.84, th * 0.94)
    glyphs["asciicircum"] = make(g_asciicircum, 0.65, 0.65)

    def g_dollar(g):
        g_S(g)
        w = WR(468)
        g.add_rect(w * 0.5 - st * 0.36, -85, w * 0.5 + st * 0.36, CAP + 85)
    glyphs["dollar"] = make(g_dollar, 0.72, 0.72)

    def g_yen(g):
        g_Y(g)
        w = W(540)
        g.add_rect(W(70), CAP * 0.34, w - W(70), CAP * 0.34 + th * 0.92)
        g.add_rect(W(70), CAP * 0.16, w - W(70), CAP * 0.16 + th * 0.92)
    glyphs["yen"] = make(g_yen, 0.45, 0.45)

    def g_copyright(g):
        r = W(345)
        cy = CAP * 0.5
        g.add_ring(r, cy, r, r, st * 0.72, th * 0.78)
        g.add_arc(r + 6, cy, r * 0.54, r * 0.54, st * 0.72, th * 0.78, 46, 314)
    glyphs["copyright"] = make(g_copyright, 0.68, 0.68)

    def g_at(g):
        # True open-spiral @: open bottom-right outer ring + inner 'a' stem smoothly hooking into right rim
        cx, cy = W(350), CAP * 0.46
        rx, ry = W(340), CAP * 0.47
        sw_o, th_o = st * 0.74, th * 0.82
        # Open outer spiral from -6° (3 o'clock) CCW all the way around to 306° (~4:30 o'clock)
        g.add_arc(cx, cy, rx, ry, sw_o, th_o, -6, 306)
        # Inner 'a' bowl slightly left-of-center
        acx, acy = cx - W(26), cy + 4
        arx, ary = W(146), CAP * 0.225
        g.add_ring(acx, acy, arx, ary, st * 0.72, th * 0.82)
        # Inner 'a' right stem flows down and curves smoothly out-and-up to join the outer spiral at 3 o'clock
        xs = acx + arx - st * 0.36
        x_rim = cx + rx - sw_o * 0.5
        segs = [
            ((xs, acy + ary - 6), (xs, acy), (xs, acy - ary * 0.55), (xs, acy - ary * 0.78)),
            ((xs, acy - ary * 0.78), (xs, acy - ary * 1.12), (x_rim - 8, acy - ary * 1.05), (x_rim, cy - 18)),
        ]
        g.add_stroke(sample_beziers(segs, steps=26), st * 0.72, th * 0.82)
    glyphs["at"] = make(g_at, 0.68, 0.68)

    def g_arrow_ne(g):
        # Clean architectural north-east link arrow ↗ (used throughout quastars.com)
        s = W(430)
        y0 = CAP * 0.14
        y1 = y0 + s
        g.add_rect(s * 0.28, y1 - th, s, y1)
        g.add_rect(s - st * 0.92, y0 + s * 0.28, s, y1)
        segs = [((24, y0 + 24), (s * 0.5, (y0 + y1) * 0.5), (s - 34, y1 - 34), (s - 34, y1 - 34))]
        g.add_stroke(sample_beziers(segs, steps=12), st * 0.90, th * 0.98)
    glyphs["uni2197"] = make(g_arrow_ne, 0.65, 0.65)

    def draw_star(g):
        cx, cy, ro, ri = 300, CAP * 0.5, 265, 72
        pts = [(cx + (ro if k % 2 == 0 else ri) * math.cos(math.radians(k * 45)),
                cy + (ro if k % 2 == 0 else ri) * math.sin(math.radians(k * 45))) for k in range(8)]
        g.add_poly(pts, ccw=True)
    glyphs["uni2726"] = make(draw_star, 0.85, 0.85)

    cmap = {
        0x0020: "space", 0x0021: "exclam", 0x0022: "quotedbl", 0x0023: "numbersign",
        0x0024: "dollar", 0x0025: "percent", 0x0026: "ampersand", 0x0027: "quotesingle",
        0x0028: "parenleft", 0x0029: "parenright", 0x002A: "asterisk", 0x002B: "plus",
        0x002C: "comma", 0x002D: "hyphen", 0x002E: "period", 0x002F: "slash",
        0x003A: "colon", 0x003B: "semicolon", 0x003C: "less", 0x003D: "equal",
        0x003E: "greater", 0x003F: "question", 0x0040: "at",
        0x005B: "bracketleft", 0x005C: "backslash", 0x005D: "bracketright",
        0x005E: "asciicircum", 0x005F: "underscore", 0x007B: "braceleft",
        0x007C: "bar", 0x007D: "braceright", 0x007E: "asciitilde",
        0x00A5: "yen", 0x00A9: "copyright", 0x00B7: "periodcentered",
        0x2013: "endash", 0x2014: "emdash", 0x2018: "quoteleft", 0x2019: "quoteright",
        0x201C: "quotedblleft", 0x201D: "quotedblright", 0x2026: "ellipsis",
        0x2197: "uni2197", 0x2726: "uni2726",
    }
    for i in range(26):
        cmap[ord("A") + i] = chr(ord("A") + i)
        cmap[ord("a") + i] = chr(ord("a") + i)
    for i, dn in enumerate(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]):
        cmap[ord("0") + i] = dn

    order = [".notdef"] + [k for k in glyphs.keys() if k != ".notdef"]
    fb = FontBuilder(UPM, isTTF=False)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)

    charstrings, metrics = {}, {}
    for name in order:
        g, shift, adv = glyphs[name]
        pen = T2CharStringPen(adv, None)
        g.emit(pen, shift_x=shift)
        charstrings[name] = pen.getCharString()
        metrics[name] = (adv, 0)

    ps_name = f"QuastarsSans-{weight_name}"
    fb.setupCFF(
        psName=ps_name,
        fontInfo={"FullName": f"Quastars Sans {weight_name}", "FamilyName": "Quastars Sans"},
        charStringsDict=charstrings,
        privateDict={"defaultWidthX": 500, "nominalWidthX": 0},
    )
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=820, descent=-200)
    fb.setupNameTable({
        "familyName": "Quastars Sans",
        "styleName": weight_name,
        "uniqueFontIdentifier": f"{ps_name}-4.2",
        "fullName": f"Quastars Sans {weight_name}",
        "version": "Version 4.200",
        "psName": ps_name,
    })
    fb.setupOS2(
        usWeightClass=weight_class,
        sTypoAscender=820, sTypoDescender=-200, sTypoLineGap=0,
        usWinAscent=860, usWinDescent=220, sxHeight=XH, sCapHeight=CAP
    )
    fb.setupPost()

    kern_pairs = {
        ("T", "o"): -88, ("T", "e"): -78, ("T", "a"): -80, ("T", "r"): -54, ("T", "u"): -46, ("T", "y"): -42, ("T", "h"): -24, ("T", "A"): -78,
        ("W", "e"): -72, ("W", "o"): -68, ("W", "a"): -64, ("W", "r"): -44, ("W", "h"): -22, ("W", "A"): -62,
        ("V", "e"): -68, ("V", "o"): -66, ("V", "a"): -68, ("V", "A"): -82, ("V", "W"): -34, ("W", "V"): -34,
        ("T", "V"): -28, ("V", "T"): -28, ("T", "W"): -24, ("W", "T"): -24, ("Y", "V"): -26, ("V", "Y"): -26,
        ("A", "V"): -82, ("A", "W"): -62, ("A", "T"): -78, ("A", "Y"): -78, ("A", "v"): -44, ("A", "w"): -36,
        ("L", "o"): -66, ("L", "e"): -48, ("L", "T"): -74, ("L", "V"): -72, ("L", "W"): -58, ("L", "Y"): -76,
        ("F", "o"): -64, ("F", "e"): -56, ("F", "a"): -58, ("F", "r"): -34, ("F", "A"): -64,
        ("P", "o"): -52, ("P", "a"): -56, ("P", "e"): -46, ("P", "A"): -64,
        ("Y", "o"): -76, ("Y", "e"): -72, ("Y", "a"): -72, ("Y", "A"): -78,
        ("Q", "u"): -24, ("Q", "U"): -20,
        ("v", "e"): -28, ("v", "o"): -26, ("w", "e"): -24, ("y", "o"): -26, ("y", "e"): -24,
        ("r", "e"): -22, ("r", "o"): -24, ("r", "a"): -22, ("r", "t"): -14,
        ("f", "o"): -20, ("f", "e"): -18, ("t", "o"): -20, ("t", "e"): -16,
        ("e", "v"): -20, ("e", "y"): -20, ("o", "v"): -22, ("o", "y"): -22, ("o", "p"): -12,
        ("d", "period"): -20, ("y", "period"): -52, ("v", "period"): -48, ("r", "period"): -50,
        ("zero", "one"): 26,
    }
    valid_pairs = {k: v for k, v in kern_pairs.items() if k[0] in glyphs and k[1] in glyphs}
    fea_lines = ["feature kern {"] + [f"  pos {g1} {g2} {val};" for (g1, g2), val in valid_pairs.items()] + ["} kern;"]
    fb.addOpenTypeFeatures("\n".join(fea_lines))

    otf_path = OUT_DIR / f"QuastarsSans-{weight_name}.otf"
    woff2_path = OUT_DIR / f"QuastarsSans-{weight_name}.woff2"
    fb.font.save(str(otf_path))
    fb.font.flavor = "woff2"
    fb.font.save(str(woff2_path))
    print(f"Built v3.0 {woff2_path.name} ({woff2_path.stat().st_size} bytes)")
    return otf_path


# v4.0 Unified ~1.20:1 modulation across entire character set (eliminating style split!)
otf_reg = build_quastars_sans_v3("Regular", 400, st=84, st_lc=78, th=70, th_lc=65)
otf_med = build_quastars_sans_v3("Medium", 500, st=100, st_lc=92, th=83, th_lc=77)

# Render v3.0 specimen with close-up inspection row
W_IMG, H_IMG = 1580, 1220
img = Image.new("RGB", (W_IMG, H_IMG), "#F7F6F1")
draw = ImageDraw.Draw(img)
try:
    sys_zh = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 20)
    sys_sm = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
except Exception:
    sys_zh = ImageFont.load_default()
    sys_sm = ImageFont.load_default()

draw.text((54, 34), "QUASTARS SANS v3.0 — WARM GEOMETRIC RATIONALISM (1.35:1 · OUTER ROUND / INNER TAUT · 10° CUTS · COHESIVE i/j/l/t)", fill="#5A5953", font=sys_sm)
draw.line([(54, 68), (W_IMG - 54, 68)], fill="#D8D5CC", width=1)

f_zoom = ImageFont.truetype(str(otf_reg), 118)
draw.text((54, 86), "v3.0 核心重构特写（肩部 h n m r · 家族微凹 i j l t · 收窄 o e g a · 清理交点 A V W M N E B）：", fill="#A86B49", font=sys_zh)
draw.text((54, 126), "hnmr  ijlt  oega  AVWMNEB", fill="#161614", font=f_zoom)
draw.line([(54, 286), (W_IMG - 54, 286)], fill="#DFDCD3", width=1)

y = 316
for label, otf in [("Quastars Sans v3.0 Regular (400)", otf_reg), ("Quastars Sans v3.0 Medium (500)", otf_med)]:
    f_hero = ImageFont.truetype(str(otf), 68)
    f_sub = ImageFont.truetype(str(otf), 36)
    f_abc = ImageFont.truetype(str(otf), 27)
    draw.text((54, y), label, fill="#A86B49", font=sys_zh)
    y += 42
    draw.text((54, y), "Things We Love Never End.", fill="#161614", font=f_hero)
    y += 92
    draw.text((54, y), "QUASTARS · 01 02 03 · Lose To Loop · Forever Tomato", fill="#2C2B27", font=f_sub)
    y += 56
    draw.text((54, y), "HyperConnectivity · AegisPassport · 3459956697@qq.com", fill="#5A5953", font=f_abc)
    y += 44
    draw.text((54, y), "ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz  0123456789", fill="#5A5953", font=f_abc)
    y += 72
    draw.line([(54, y), (W_IMG - 54, y)], fill="#DFDCD3", width=1)
    y += 40

spec = Path(r"C:\Users\MartianJ\.gemini\antigravity\brain\f55085c6-81fa-4b83-9e34-aedb391a5d55\quastars_sans_v30.png")
img.save(spec)
print("Saved:", spec)
