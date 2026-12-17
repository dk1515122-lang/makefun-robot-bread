#!/usr/bin/env python3
"""A friendly robot proudly holding its lopsided loaf.

Art direction (decided for this picture alone):
  * One clear hero, centred and large: a small flour-dusted robot with big
    glossy eyes, a tilted chef hat and coral oven mitts, proudly holding
    up a golden loaf that baked crooked and carries a paw print.
  * Colour story: warm ivory-and-peach bakery light, deep teal face screen,
    mint-and-cream shell, coral accents, and a saturated golden crust, so
    every shape reads at thumbnail size.
  * Background stays out of the way: one big arched window rendered as soft,
    low-contrast shapes plus large translucent bokeh discs, imitating the
    blurred window light of a shallow-depth photograph.  No shelves, flags,
    ovens or other props compete with the subject.
  * The single joke: the loaf is visibly wonky, has a paw print pressed
    into it, and the robot could not be prouder.

Everything is drawn with the Python standard library only: analytic shapes
rasterised at 2x and box-downsampled for smooth edges, then encoded as a
1024x1024 PNG.  No network, no external assets, no randomness, no
subprocesses, so repeated runs are byte-identical.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image edge, in pixels
SS = 2               # supersampling factor while drawing
W = SIZE * SS        # device-space edge


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(round(lerp(c1[i], c2[i], t)) for i in range(3))


class Canvas:
    """An RGB raster with scanline shape fills and alpha blending."""

    def __init__(self):
        self.px = bytearray(W * W * 3)
        self._tables = {}

    # -- low level -----------------------------------------------------
    def _blend_tables(self, color, alpha):
        key = (color, alpha)
        tables = self._tables.get(key)
        if tables is None:
            keep = 255 - alpha
            tables = tuple(
                bytes((v * keep + color[ch] * alpha) // 255 for v in range(256))
                for ch in range(3)
            )
            self._tables[key] = tables
        return tables

    def span(self, y, x0, x1, color, alpha=255):
        """Fill device row y between device columns x0..x1 inclusive."""
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        end = (y * W + x1 + 1) * 3
        if alpha >= 255:
            self.px[start:end] = bytes(color) * (x1 - x0 + 1)
        elif alpha > 0:
            seg = bytearray(self.px[start:end])
            tr, tg, tb = self._blend_tables(color, alpha)
            seg[0::3] = bytes(seg[0::3]).translate(tr)
            seg[1::3] = bytes(seg[1::3]).translate(tg)
            seg[2::3] = bytes(seg[2::3]).translate(tb)
            self.px[start:end] = seg

    @staticmethod
    def _row_colour(y, y_top, y_bottom, color, top, bottom):
        if top is None:
            return color
        t = (y - y_top) / max(1.0, y_bottom - y_top)
        return mix(top, bottom, min(1.0, max(0.0, t)))

    # -- shapes (all coordinates in final-image pixels) ----------------
    def vertical_gradient(self, y0, y1, top, bottom):
        for ly in range(int(y0), int(y1)):
            colour = mix(top, bottom, (ly - y0) / max(1.0, y1 - y0))
            for dy in range(SS):
                self.span(ly * SS + dy, 0, W - 1, colour)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, top=None, bottom=None):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y_lo, y_hi = int(cy - ry), int(cy + ry)
        for y in range(y_lo, y_hi + 1):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            colour = self._row_colour(y, cy - ry, cy + ry, color, top, bottom)
            self.span(y, round(cx - half), round(cx + half), colour, alpha)

    def soft_ellipse(self, cx, cy, rx, ry, color, alpha, layers=6, spread=0.16):
        """Layered translucent ellipses: a cheap blur / glow / shadow."""
        for i in range(layers, 0, -1):
            grow = 1.0 + spread * i / layers
            self.ellipse(cx, cy, rx * grow, ry * grow, color,
                         alpha=max(1, round(alpha / layers)))

    def rrect(self, x, y, w, h, r, color, alpha=255, top=None, bottom=None):
        x, y, w, h, r = x * SS, y * SS, w * SS, h * SS, r * SS
        for row in range(int(y), int(y + h) + 1):
            if row < y + r:
                dy = (y + r - row) / r
            elif row > y + h - r:
                dy = (row - (y + h - r)) / r
            else:
                dy = 0.0
            inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy)) if dy else 0.0
            colour = self._row_colour(row, y, y + h, color, top, bottom)
            self.span(row, round(x + inset), round(x + w - inset), colour, alpha)

    def polygon(self, points, color, alpha=255, top=None, bottom=None):
        pts = [(px * SS, py * SS) for px, py in points]
        ys = [p[1] for p in pts]
        y_lo, y_hi = int(min(ys)), int(max(ys))
        edges = list(zip(pts, pts[1:] + pts[:1]))
        for y in range(y_lo, y_hi + 1):
            hits = []
            for (x1, y1), (x2, y2) in edges:
                if (y1 <= y < y2) or (y2 <= y < y1):
                    hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            colour = self._row_colour(y, y_lo, y_hi, color, top, bottom)
            for i in range(0, len(hits) - 1, 2):
                self.span(y, round(hits[i]), round(hits[i + 1]), colour, alpha)

    def capsule(self, x1, y1, x2, y2, width, color, alpha=255):
        dx, dy = x2 - x1, y2 - y1
        length = max(1.0, math.hypot(dx, dy))
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color, alpha)
        self.ellipse(x1, y1, width / 2, width / 2, color, alpha)
        self.ellipse(x2, y2, width / 2, width / 2, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        prev = None
        for i in range(steps + 1):
            a = lerp(a0, a1, i / steps)
            point = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.capsule(prev[0], prev[1], point[0], point[1],
                             width, color, alpha)
            prev = point

    def rot_ellipse(self, cx, cy, rx, ry, degrees, color, alpha=255):
        a = math.radians(degrees)
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * math.cos(a) - ey * math.sin(a),
                        cy + ex * math.sin(a) + ey * math.cos(a)))
        self.polygon(pts, color, alpha)

    def star(self, cx, cy, r, color, alpha=255):
        pts = []
        for i in range(8):
            a = math.pi * i / 4 - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, color, alpha)

    # -- output --------------------------------------------------------
    def downsample(self):
        """Box-average the 2x raster down to the final 1024x1024 RGB."""
        out = bytearray(SIZE * SIZE * 3)
        src = self.px
        stride = W * 3
        for y in range(SIZE):
            row0 = (2 * y) * stride
            row1 = row0 + stride
            dst = y * SIZE * 3
            for x in range(SIZE):
                i = row0 + x * 6
                j = row1 + x * 6
                o = dst + x * 3
                out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
                out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) >> 2
                out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) >> 2
        return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ----------------------------------------------------------------------
# The picture itself, back to front.
# ----------------------------------------------------------------------

CREAM = (255, 244, 222)
PEACH = (255, 205, 158)
AQUA_PALE = (196, 238, 226)
AQUA_DEEP = (140, 214, 200)
TEAL = (23, 122, 116)
TEAL_DARK = (13, 74, 74)
FACE_TOP = (27, 84, 80)
FACE_BOTTOM = (12, 46, 52)
SHELL_TOP = (255, 250, 238)
SHELL_BOTTOM = (178, 231, 214)
CORAL = (255, 107, 92)
GOLD = (247, 183, 49)
CRUST_TOP = (250, 199, 92)
CRUST_BOTTOM = (211, 124, 38)
CRUST_EDGE = (158, 84, 26)
WHITE = (255, 255, 255)


def draw_background(c):
    c.vertical_gradient(0, SIZE, CREAM, PEACH)

    # One big arched window, drawn soft so it reads as blurred daylight.
    def arch(scale):
        cx, top, bottom, half = 512, 84, 806, 322 * scale
        pts = [(cx - half, bottom)]
        for i in range(33):
            a = math.pi - math.pi * i / 32
            pts.append((cx + half * math.cos(a),
                        top + 322 * scale - 322 * scale * math.sin(a)))
        pts.append((cx + half, bottom))
        return pts

    for scale, alpha in ((1.05, 26), (1.025, 40), (1.0, 235)):
        c.polygon(arch(scale), AQUA_PALE, alpha,
                  top=(222, 248, 238), bottom=(168, 226, 208))
    # Window mullions: thick, pale, low contrast -- out of focus.
    for x in (512,):
        c.capsule(x, 110, x, 800, 30, WHITE, 46)
    for y in (408, 640):
        c.capsule(205, y, 819, y, 28, WHITE, 40)
    c.arc(512, 406, 322, 322, math.pi, 2 * math.pi, 16, (214, 164, 110), 90)

    # Bokeh: large, translucent, warm discs scattered in the light.
    bokeh = [
        (128, 150, 92, (255, 226, 168), 70), (884, 128, 118, (255, 214, 190), 64),
        (96, 430, 64, (255, 255, 255), 58), (930, 392, 78, (255, 232, 176), 66),
        (176, 700, 104, (255, 196, 164), 52), (872, 690, 96, (196, 238, 226), 56),
        (268, 92, 46, (255, 255, 255), 64), (742, 76, 54, (255, 240, 200), 60),
        (60, 830, 70, (255, 226, 168), 46), (962, 842, 84, (255, 214, 190), 48),
    ]
    for x, y, r, colour, alpha in bokeh:
        c.soft_ellipse(x, y, r, r, colour, alpha, layers=5, spread=0.22)

    # Warm halo behind the hero so it lifts off the window.
    c.soft_ellipse(512, 500, 360, 380, (255, 238, 196), 120, layers=7, spread=0.18)

    # Bakery counter / floor: one warm band, two faint plank lines.
    c.vertical_gradient(828, SIZE, (233, 168, 106), (198, 124, 68))
    c.ellipse(512, 830, 560, 26, (248, 196, 138), 160)
    for y in (898, 958):
        c.capsule(40, y, 984, y, 5, (170, 102, 54), 70)
    # Ground shadow under the robot.
    c.soft_ellipse(512, 918, 270, 42, (120, 66, 30), 105, layers=8, spread=0.26)


def draw_robot_body(c):
    # Legs and shoes peeking out below the loaf.
    for x in (448, 576):
        c.capsule(x, 820, x, 884, 46, TEAL_DARK)
        c.ellipse(x, 894, 64, 32, CORAL, top=(255, 138, 116), bottom=(216, 62, 54))
        c.ellipse(x, 918, 54, 9, (255, 246, 226))
        c.ellipse(x - 18, 880, 26, 11, (255, 178, 156), 160)
    # Torso: teal, mostly behind the loaf, with a cream belly panel.
    c.rrect(366, 548, 292, 322, 96, TEAL, top=(38, 156, 146), bottom=(16, 96, 96))
    c.ellipse(512, 726, 104, 128, (255, 243, 214), 235)
    # Arms reaching round to hold the loaf from both sides.
    c.capsule(362, 600, 282, 700, 66, TEAL, 255)
    c.capsule(662, 600, 742, 700, 66, TEAL, 255)
    c.capsule(362, 600, 282, 700, 28, (64, 184, 168), 110)
    c.capsule(662, 600, 742, 700, 28, (64, 184, 168), 110)


def draw_head(c):
    # Ear knobs first, behind the shell.
    for x in (296, 728):
        c.ellipse(x, 392, 44, 56, CORAL, top=(255, 138, 116), bottom=(232, 78, 66))
        c.ellipse(x, 392, 20, 30, GOLD)
    # Shell with a soft rim shadow.
    c.rrect(308, 214, 408, 352, 118, (120, 196, 178))
    c.rrect(302, 202, 420, 358, 122, SHELL_TOP, top=SHELL_TOP, bottom=SHELL_BOTTOM)
    # Face screen.
    c.rrect(342, 242, 340, 282, 92, FACE_TOP, top=FACE_TOP, bottom=FACE_BOTTOM)
    c.ellipse(452, 302, 118, 42, WHITE, 26)          # screen gloss
    # Rosy cheeks.
    for x in (398, 626):
        c.soft_ellipse(x, 462, 40, 26, (255, 165, 150), 235, layers=4, spread=0.25)
    # Big glossy eyes, looking proudly at the viewer.
    for cx in (446, 578):
        c.ellipse(cx, 398, 47, 60, WHITE)
        c.ellipse(cx, 406, 31, 42, (245, 158, 44),
                  top=(255, 196, 74), bottom=(214, 110, 30))
        c.ellipse(cx, 410, 17, 25, (26, 30, 38))
        c.ellipse(cx - 11, 384, 11, 14, WHITE)
        c.ellipse(cx + 12, 428, 6, 8, WHITE, 220)
        # Raised, delighted brow.
        c.arc(cx, 330, 40, 26, math.pi * 1.12, math.pi * 1.88, 11,
              (255, 214, 150))
    # Tiny nose and a wide open grin with a tongue (half-ellipse mouth).
    c.ellipse(512, 452, 10, 7, GOLD)
    mouth = [(512 + 46 * math.cos(math.pi * i / 24),
              476 + 36 * math.sin(math.pi * i / 24)) for i in range(25)]
    c.polygon(mouth, (122, 44, 52))
    tongue = [(512 + 28 * math.cos(math.pi * i / 24),
               494 + 17 * math.sin(math.pi * i / 24)) for i in range(25)]
    c.polygon(tongue, (255, 130, 140))
    c.arc(512, 476, 48, 38, math.pi * 0.04, math.pi * 0.96, 8,
          (255, 226, 178))
    # Flour dusting: forehead smudge and a dab on one cheek edge.
    c.soft_ellipse(648, 252, 44, 26, WHITE, 150, layers=4, spread=0.3)
    c.ellipse(356, 486, 20, 13, WHITE, 150)
    c.ellipse(668, 300, 13, 9, WHITE, 140)


def draw_chef_hat(c):
    # Puffy hat, tilted a little to the robot's left, flour on top.
    for x, y, rx, ry in ((428, 168, 86, 66), (528, 138, 98, 76),
                         (622, 172, 80, 60), (512, 182, 120, 62)):
        c.ellipse(x, y + 8, rx, ry, (226, 232, 228))
        c.ellipse(x, y, rx, ry, WHITE, top=WHITE, bottom=(238, 242, 240))
    c.polygon([(404, 196), (632, 178), (640, 238), (412, 254)],
              (244, 247, 245))
    c.soft_ellipse(522, 240, 104, 12, (190, 206, 200), 90, layers=3, spread=0.3)
    c.soft_ellipse(560, 118, 52, 28, WHITE, 170, layers=4, spread=0.3)
    c.ellipse(452, 150, 22, 13, (255, 244, 222), 200)


def loaf_points(scale=1.0, dy=0.0):
    """The wonky loaf outline: high shoulder on the left, drooping right."""
    cx, cy, rx, ry = 512, 712, 238, 132
    pts = []
    for i in range(96):
        t = 2 * math.pi * i / 96
        wobble = 1.0 + 0.028 * math.sin(3 * t + 0.7) + 0.018 * math.cos(5 * t)
        x = cx + rx * wobble * math.cos(t)
        y = cy + ry * wobble * math.sin(t)
        y += 0.075 * (x - cx)                       # whole loaf tilts
        if math.sin(t) < 0:                         # proud left shoulder
            y -= 38 * math.exp(-((x - 432) / 128) ** 2)
            y += 28 * math.exp(-((x - 668) / 96) ** 2)   # right side slumps
        pts.append((cx + (x - cx) * scale, cy + (y - cy) * scale + dy))
    return pts


def draw_loaf(c):
    # Shadow the loaf casts on the belly, then crust edge, then crumb gold.
    c.soft_ellipse(512, 812, 226, 52, (90, 50, 24), 110, layers=5, spread=0.18)
    c.polygon(loaf_points(1.035, 9), CRUST_EDGE)
    c.polygon(loaf_points(), CRUST_TOP, top=CRUST_TOP, bottom=CRUST_BOTTOM)
    # Toasted sheen across the top and a deeper shade underneath.
    c.soft_ellipse(468, 646, 168, 58, (255, 228, 150), 120, layers=5, spread=0.2)
    c.soft_ellipse(520, 812, 190, 40, (166, 88, 30), 48, layers=5, spread=0.2)
    # Three short scoring slashes on the high shoulder.
    for x, y in ((374, 664), (432, 644), (490, 636)):
        c.rot_ellipse(x, y + 5, 31, 11, -26, (170, 96, 34), 110)
        c.rot_ellipse(x, y, 31, 11, -26, (255, 231, 168), 240)
    # The paw print, pressed proudly into the slumped side.
    pad = (622, 706)
    toes = [(566, 650, -24), (604, 632, -8), (644, 634, 10), (678, 654, 26)]
    for x, y, tilt in toes:
        c.rot_ellipse(x, y + 5, 17, 23, tilt, (255, 224, 158), 90)
        c.rot_ellipse(x, y, 17, 23, tilt, (146, 78, 26), 150)
    c.rot_ellipse(pad[0], pad[1] + 6, 44, 35, -14, (255, 224, 158), 90)
    c.rot_ellipse(pad[0], pad[1], 44, 35, -14, (146, 78, 26), 150)
    # A dusting of flour that survived the oven.
    for x, y, rx, ry in ((420, 606, 40, 13), (540, 600, 28, 10),
                         (338, 700, 22, 12), (700, 748, 26, 13)):
        c.soft_ellipse(x, y, rx, ry, WHITE, 64, layers=3, spread=0.3)


def draw_hands_and_finish(c):
    # Coral oven mitts gripping the loaf's edges, flour on the thumbs.
    for cx, flip in ((292, 1), (732, -1)):
        c.ellipse(cx - flip * 18, 672, 34, 22, (255, 246, 226))   # cuff
        c.ellipse(cx, 724, 52, 62, CORAL,
                  top=(255, 138, 116), bottom=(224, 74, 62))
        c.ellipse(cx + flip * 30, 694, 24, 34, (255, 122, 102))   # thumb
        for k in range(3):
            fx = cx + flip * (16 + 4 * k)
            c.arc(fx, 706 + 26 * k, 20, 15,
                  -0.4 if flip > 0 else math.pi - 1.1,
                  1.1 if flip > 0 else math.pi + 0.4,
                  6, (196, 58, 50), 190)
        c.soft_ellipse(cx - flip * 6, 686, 24, 15, WHITE, 150,
                       layers=3, spread=0.3)
    # Two gentle steam curls rising past the head.
    for base_x, phase in ((272, 0.0), (752, 1.6)):
        prev = None
        for i in range(25):
            t = i / 24
            x = base_x + 20 * math.sin(phase + t * 4.4)
            y = 612 - 104 * t
            if prev is not None:
                c.capsule(prev[0], prev[1], x, y, 11 - 5 * t, WHITE,
                          round(56 - 34 * t))
            prev = (x, y)
    # A few sparkles of pride, kept well away from the face.
    for x, y, r in ((196, 286, 26), (836, 252, 30), (862, 520, 20),
                    (164, 540, 18), (782, 128, 18)):
        c.star(x, y, r, GOLD, 225)
        c.ellipse(x, y, 5, 5, WHITE, 230)


def render():
    c = Canvas()
    draw_background(c)
    draw_robot_body(c)
    draw_head(c)
    draw_chef_hat(c)
    draw_loaf(c)
    draw_hands_and_finish(c)
    return png_bytes(c.downsample())


def main():
    data = render()
    # Grader runs with cwd=/ (read-only) and repo at /bot (read-only);
    # /output is the writable artefact dir. Try each candidate in order.
    candidates = ["/output",
                  os.path.dirname(os.path.abspath(__file__)),
                  os.getcwd()]
    seen = set()
    last_err = None
    for directory in candidates:
        if directory in seen:
            continue
        seen.add(directory)
        try:
            for name in ("entry.png", "robot-bread.png"):
                with open(os.path.join(directory, name), "wb") as fh:
                    fh.write(data)
            return
        except OSError as err:
            last_err = err
    raise last_err


if __name__ == "__main__":
    main()
