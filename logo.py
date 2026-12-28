"""Draws the Happy RockU logo: a stacked-stone figure traced from a photo of the real one. Needs Pillow."""
import random
from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 2048                       # drawn large, scaled down at the end
STONES = {                     # outlines in the photo's pixels (1942 x 1217), drawn in this order
    "foot_l": [(360,970),(390,905),(450,868),(620,860),(850,855),(920,870),(980,930),(985,985),(945,1050),(880,1100),(760,1128),(600,1115),(450,1080),(380,1030)],
    "foot_r": [(1015,990),(1040,925),(1120,860),(1300,870),(1500,945),(1560,990),(1580,1050),(1560,1110),(1480,1155),(1330,1167),(1180,1145),(1070,1085),(1025,1035)],
    "leg_l": [(425,800),(427,740),(445,685),(500,660),(640,655),(760,690),(840,765),(858,850),(830,905),(770,940),(680,930),(550,905),(450,865)],
    "leg_r": [(1130,800),(1200,765),(1290,715),(1370,675),(1450,690),(1540,735),(1590,810),(1592,880),(1555,925),(1500,953),(1380,948),(1250,925),(1170,885),(1132,845)],
    "hips": [(618,690),(650,645),(760,628),(1000,615),(1250,602),(1375,604),(1392,635),(1360,680),(1270,745),(1190,775),(1120,775),(1000,752),(880,752),(780,765),(680,745),(630,718)],
    "arms": [(87,545),(110,490),(170,440),(260,408),(420,390),(600,370),(750,352),(1000,328),(1250,310),(1400,318),(1560,345),(1700,385),(1800,430),(1850,490),(1840,545),(1790,585),(1650,598),(1400,605),(1100,615),(800,632),(560,652),(350,655),(200,650),(120,610)],
    "head": [(724,250),(760,180),(850,125),(1000,85),(1130,67),(1220,85),(1285,140),(1302,200),(1280,270),(1225,325),(1120,370),(1000,392),(900,380),(800,345),(745,300)],
}
GREYS = {"foot_l": "8E8B86", "foot_r": "7F938A", "leg_l": "59665F", "leg_r": "9AA39A", "hips": "8A8F9C", "arms": "76897F", "head": "4B4C58"}


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def curve(pts, steps=14):
    """Closed smooth line through the points (Catmull-Rom)."""
    out, n = [], len(pts)
    for i in range(n):
        p0, p1, p2, p3 = (pts[(i + k) % n] for k in (-1, 0, 1, 2))
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * p1[a] + (p2[a] - p0[a]) * t + (2 * p0[a] - 5 * p1[a] + 4 * p2[a] - p3[a]) * t * t
                                    + (3 * p1[a] - p0[a] - 3 * p2[a] + p3[a]) * t ** 3) for a in (0, 1)))
    return out


def ground(top, bottom, glow=None):
    im = Image.new("RGB", (1, S))
    for y in range(S):
        im.putpixel((0, y), mix(rgb(top), rgb(bottom), y / S))
    im = im.resize((S, S))
    if glow:
        m = Image.new("L", (S // 8, S // 8), 0)
        ImageDraw.Draw(m).ellipse([S * .02, S * .015, S * .105, S * .1], fill=150)
        m = m.filter(ImageFilter.GaussianBlur(S // 60)).resize((S, S), Image.BICUBIC)
        im.paste(Image.new("RGB", (S, S), rgb(glow)), (0, 0), m)
    return im


def figure(im, width, cx, base, colours, line="1B2230", weight=.011, speckle=True):
    """Draws the stones: width of the arms, middle and floor line in canvas pixels."""
    k = width / 1764.0
    place = lambda p: (cx + (p[0] - 969) * k, base + (p[1] - 1167) * k)
    pen, rnd = int(S * weight), random.Random(4)
    for name, pts in STONES.items():
        shape = curve([place(p) for p in pts])
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).polygon(shape, fill=255)
        edge = mask.filter(ImageFilter.GaussianBlur(pen / 2)).point(lambda v: 255 if v > 8 else 0) if pen else mask
        im.paste(rgb(line), (0, 0), edge)
        base_c = rgb(colours[name])
        im.paste(mix(base_c, rgb("141A2A"), .34), (0, 0), mask)
        d = int(width * .017)
        im.paste(base_c, (0, 0), ImageChops.multiply(mask, ImageChops.offset(mask, -d // 2, -d)))
        inner = ImageChops.multiply(mask, ImageChops.offset(mask, -d // 2, -d))
        rim = ImageChops.subtract(inner, ImageChops.offset(mask, d // 3, int(d * .55)))
        im.paste(mix(base_c, (255, 255, 255), .42), (0, 0), rim)
        if speckle:
            dots = Image.new("L", (S, S), 0)
            pen2 = ImageDraw.Draw(dots)
            x0, y0, x1, y1 = mask.getbbox()
            for _ in range(int((x1 - x0) * (y1 - y0) / (width * width) * 150)):
                x, y, r = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(.0022, .0048) * width
                pen2.ellipse([x - r * 1.5, y - r, x + r * 1.5, y + r], fill=95)
            im.paste(mix(base_c, (255, 255, 255), .75), (0, 0), ImageChops.multiply(dots, inner))


def shadow(im, cx, y, w, h, strength=90):
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).ellipse([cx - w / 2, y - h / 2, cx + w / 2, y + h / 2], fill=strength)
    im.paste((0, 0, 0), (0, 0), m.filter(ImageFilter.GaussianBlur(h / 4)))


def cartoon():
    im = ground("2DD4BF", "0B5F73", "9BF3E4")
    shadow(im, S / 2, S * .765, S * .66, S * .07)
    figure(im, S * .86, S / 2, S * .77, GREYS)
    return im


def small(im, size=512):
    return im.resize((size, size), Image.LANCZOS)
