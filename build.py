"""Generates page.xml, the icons and the textures for script.tvpages. Needs Pillow.

python build.py        build
python build.py zip    build, then make dist/script.tvpages-<version>.zip for Kodi
"""
import ast
import os
import re
import sys
import xml.dom.minidom
import zipfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.join(HERE, "script.tvpages")
OUT = os.path.join(ADDON, "resources", "skins", "Default")
SLOTS, PITCH, TOP, GAP = 8, 372, 598, 24
BG = "FF0F0F0F"
LEFT = 150  # content starts here, right of the menu icons
TOP_BAR = ('<onup condition="!String.IsEmpty(Window.Property(search))">SetFocus(11)</onup>'
           '<onup condition="String.IsEmpty(Window.Property(search))">SetFocus(12)</onup>')
TO_MENU = ('<onleft condition="!String.IsEmpty(Window.Property(rail))">SetFocus(50)</onleft>'
           '<onleft condition="String.IsEmpty(Window.Property(rail))">noop</onleft>')
SHAPES = {"landscape": (400, 225), "poster": (170, 255)}


# --- textures -----------------------------------------------------------
def save(im, name):
    im.save(os.path.join(OUT, "media", name))


def rounded(w, h, r):
    s = 4
    im = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * s - 1, h * s - 1), r * s, fill=255)
    return im.resize((w, h), Image.LANCZOS)


def white(alpha):
    im = Image.new("RGBA", alpha.size, (255, 255, 255, 0))
    im.putalpha(alpha)
    return im


def ramp(size, values, final):
    im = Image.new("L", size)
    im.putdata(values)
    return white(im.resize(final))


def textures():
    save(Image.new("RGBA", (8, 8), (255, 255, 255, 255)), "white.png")
    save(white(rounded(120, 60, 30)), "pill.png")
    for n, (w, h) in SHAPES.items():
        save(white(rounded(w, h, 12).point(lambda v: 255 - v)), "corners_%s.png" % n)
        outer = rounded(w + 12, h + 12, 17)
        inner = Image.new("L", outer.size, 0)
        inner.paste(rounded(w, h, 12), (6, 6))
        save(white(Image.composite(Image.new("L", outer.size, 0), outer, inner)), "frame_%s.png" % n)
    save(ramp((256, 1), [int(255 * max(0, 1 - x / 235) ** 1.1) for x in range(256)], (256, 8)), "fade_left.png")
    save(ramp((1, 256), [int(255 * min(1, (y / 235) ** 2.2)) for y in range(256)], (8, 256)), "fade_down.png")


def icons():
    """Side menu icons, drawn on a 24-unit square."""
    k = 16

    def draw(name, paint):
        im = Image.new("L", (24 * k, 24 * k), 0)
        d = ImageDraw.Draw(im)

        def line(*pts, width=2, fill=255):
            pts = [(px * k, py * k) for px, py in pts]
            d.line(pts, fill=fill, width=int(width * k), joint="curve")
            for px, py in (pts[0], pts[-1]):
                r = width * k / 2
                d.ellipse((px - r, py - r, px + r, py + r), fill=fill)

        def box(*b):
            return tuple(v * k for v in b)

        paint(d, line, box)
        save(white(im.resize((96, 96), Image.LANCZOS)), f"icon_{name}.png")

    def play(d, x, y, s):
        d.polygon([(x * k, y * k), (x * k, (y + s) * k), ((x + s * .87) * k, (y + s / 2) * k)], fill=255)

    def search(d, line, box):
        d.ellipse(box(3, 3, 17, 17), outline=255, width=2 * k)
        line((15.2, 15.2), (20.5, 20.5), width=2.2)

    def home(d, line, box):
        line((3, 11.5), (12, 3.5), (21, 11.5))
        line((5.5, 10), (5.5, 20), (10, 20), (10, 14.5), (14, 14.5), (14, 20), (18.5, 20), (18.5, 10))

    def subscriptions(d, line, box):
        line((7, 3), (17, 3), width=1.8)
        line((5, 6.3), (19, 6.3), width=1.8)
        d.rounded_rectangle(box(2.5, 9, 21.5, 21.5), 2 * k, outline=255, width=2 * k)
        play(d, 10, 12, 6.5)

    def channels(d, line, box):
        d.ellipse(box(7.5, 3, 16.5, 12), outline=255, width=2 * k)
        d.arc(box(3.5, 14, 20.5, 29), 180, 360, fill=255, width=2 * k)
        line((4.5, 20.5), (19.5, 20.5))

    def history(d, line, box):
        d.arc(box(3, 3, 21, 21), 200, 520, fill=255, width=2 * k)
        d.polygon([(1 * k, 5 * k), (8.5 * k, 9.5 * k), (1.5 * k, 12 * k)], fill=255)
        line((12, 7.5), (12, 12.5), (15.5, 14.5), width=1.8)

    def later(d, line, box):
        d.ellipse(box(2.5, 2.5, 21.5, 21.5), outline=255, width=2 * k)
        line((12, 7), (12, 12.5), (16, 15))

    def liked(d, line, box):
        d.rounded_rectangle(box(2.5, 10.5, 6.5, 21), 1 * k, fill=255)
        line((9, 11.5), (13, 3.5), (14.8, 5), (13.8, 9.8), (20.5, 9.8), (18.6, 20), (9, 20), (9, 11.5))

    def playlists(d, line, box):
        for y, end in ((5, 21), (10.5, 21), (16, 11)):
            line((3, y), (end, y))
        play(d, 14.5, 13.5, 8.5)

    def mylist(d, line, box):
        line((12, 4), (12, 20), width=2.4)
        line((4, 12), (20, 12), width=2.4)

    def new(d, line, box):
        d.polygon([(px * k, py * k) for px, py in ((12, 2), (14.6, 9.4), (22, 12), (14.6, 14.6), (12, 22), (9.4, 14.6), (2, 12), (9.4, 9.4))], fill=255)

    def tv(d, line, box):
        d.rounded_rectangle(box(2, 4, 22, 17.5), 2 * k, outline=255, width=2 * k)
        line((8, 21), (16, 21))

    def movies(d, line, box):
        d.rounded_rectangle(box(2.5, 9, 21.5, 21), 1.5 * k, outline=255, width=2 * k)
        line((3.5, 7.5), (20.5, 3.8), width=2.6)

    def browse(d, line, box):
        for x, y in ((3, 3), (13.5, 3), (3, 13.5), (13.5, 13.5)):
            d.rounded_rectangle(box(x, y, x + 7.5, y + 7.5), 1.2 * k, outline=255, width=2 * k)

    def flag(d, line, box):
        line((5, 3), (5, 21.5))
        d.rectangle(box(5, 4, 20, 14), outline=255, width=int(1.6 * k))
        for n in range(6):
            x, y = 5 + n % 3 * 5 + (n // 3) * 2.5, 4 + n // 3 * 5
            d.rectangle(box(x, y, min(x + 2.5, 20), y + 5), fill=255)

    def ball(d, line, box):
        d.ellipse(box(2, 2, 22, 22), outline=255, width=2 * k)
        d.polygon([(px * k, py * k) for px, py in ((12, 7.5), (16.3, 10.6), (14.7, 15.6), (9.3, 15.6), (7.7, 10.6))], fill=255)
        for a, c in (((12, 7.5), (12, 3)), ((16.3, 10.6), (20.6, 9.2)), ((14.7, 15.6), (17.3, 19.4)),
                     ((9.3, 15.6), (6.7, 19.4)), ((7.7, 10.6), (3.4, 9.2))):
            line(a, c, width=1.6)

    def hulu(d, line, box):  # a play triangle in a frame: other shows and films
        d.rounded_rectangle(box(2.5, 4, 21.5, 20), 3 * k, outline=255, width=2 * k)
        d.polygon([(px * k, py * k) for px, py in ((9.5, 8), (16, 12), (9.5, 16))], fill=255)

    def person(d, line, box):
        d.ellipse(box(7.5, 2.5, 16.5, 11.5), outline=255, width=2 * k)
        d.arc(box(3.5, 14, 20.5, 31), 180, 360, fill=255, width=2 * k)
        line((4.4, 21.2), (19.6, 21.2))

    for paint in (search, home, subscriptions, channels, history, later, liked, playlists, mylist, new, tv, movies, browse, flag, ball, person, hulu):
        draw(paint.__name__, paint)


def app_icon():
    """The add-on's own icon: a page with artwork on top and a row of cards"""
    s, k = 512, 2
    ramp_ = Image.new("RGB", (1, 256))
    ramp_.putdata([(int(38 - 22 * y / 255), int(44 - 26 * y / 255), int(78 - 44 * y / 255)) for y in range(256)])
    im = ramp_.resize((s * k, s * k)).convert("RGBA")
    d = ImageDraw.Draw(im)

    def card_(x, y, w, h, colour, r=16):
        d.rounded_rectangle((x * k, y * k, (x + w) * k, (y + h) * k), r * k, fill=colour)

    card_(48, 60, 416, 168, "#2dd4bf", 22)
    d.polygon([(224 * k, 100 * k), (224 * k, 188 * k), (300 * k, 144 * k)], fill="#0f172a")
    card_(40, 262, 156, 206, "#ffffff", 24)
    for x, colour in ((48, "#ff8a4c"), (212, "#f43f6e"), (338, "#8b7bff")):
        card_(x, 270, 140 if x == 48 else 110, 190, colour)
    card_(464, 270, 60, 190, "#38bdf8")
    im.resize((s, s), Image.LANCZOS).convert("RGB").save(os.path.join(ADDON, "resources", "icon.png"))


# --- layout -------------------------------------------------------------
def label(x, y, w, h, font, color, text, extra=""):
    return (f'<control type="label"><left>{x}</left><top>{y}</top><width>{w}</width><height>{h}</height>'
            f'<font>{font}</font><textcolor>{color}</textcolor><aligny>center</aligny>{extra}<label>{text}</label></control>')


def image(x, y, w, h, tex, color="", extra="", aspect="stretch"):
    tint = f' colordiffuse="{color}"' if color else ""
    late = "" if tex.endswith(".png") else ' background="true"'  # own pictures load with the page, or they can stay away
    return (f'<control type="image"><left>{x}</left><top>{y}</top><width>{w}</width><height>{h}</height>'
            f'<aspectratio>{aspect}</aspectratio>{extra}<texture{late}{tint}>{tex}</texture></control>')


def card(shape, focus, cid):
    w, h = SHAPES[shape]
    x = y = 10
    started = "<visible>!String.IsEmpty(ListItem.Property(progress))</visible>"
    s = image(x, y, w, h, "white.png", "FF242424")
    s += image(x, y, w, h, "$INFO[ListItem.Art(thumb)]", "", "<visible>String.IsEmpty(ListItem.Property(fit))</visible>", "scale")
    s += image(x, y + 12, w, h - 24, "$INFO[ListItem.Art(thumb)]", "", "<visible>!String.IsEmpty(ListItem.Property(fit))</visible>", "keep")
    s += image(x, y + h - 12, w, 12, "white.png", "99000000", started)
    s += (f'<control type="progress"><left>{x}</left><top>{y + h - 12}</top><width>{w}</width><height>6</height>'
          f'<texturebg/><lefttexture/><midtexture colordiffuse="FFFF3344">white.png</midtexture><righttexture/>'
          f'<overlaytexture/><info>ListItem.PercentPlayed</info>{started}</control>')
    if shape == "landscape":
        has = "<visible>!String.IsEmpty(ListItem.Property(length))</visible>"
        s += image(x + w - 98, y + h - 48, 88, 34, "white.png", "CC000000", has)
        s += label(x + w - 98, y + h - 48, 88, 34, "Tiny", "FFFFFFFF", "$INFO[ListItem.Property(length)]", "<align>center</align>" + has)
    s += image(x, y, w, h, f"corners_{shape}.png", BG)
    if focus:
        s += image(x - 6, y - 6, w + 12, h + 12, f"frame_{shape}.png", "FFFFFFFF", "<visible>!Control.HasFocus(11) + !Control.HasFocus(12) + !Control.HasFocus(50)</visible>" if cid == 500
                   else f"<visible>Control.HasFocus({cid})</visible>")
    if shape == "landscape":
        font, color = ("SmallBold", "FFFFFFFF") if focus else ("Small", "FFDDDDDD")
        s += label(x + 2, y + h + 10, w - 4, 34, font, color, "$INFO[ListItem.Label]", "<scroll>false</scroll>")
        s += label(x + 2, y + h + 42, w - 4, 28, "Tiny", "FF9A9A9A", "$INFO[ListItem.Label2]")
    return s


def layouts(prop, cid, height):
    s = ""
    for shape, (w, _) in SHAPES.items():
        h = height or (330 if shape == "landscape" else 290)
        for tag, focus in (("itemlayout", False), ("focusedlayout", True)):
            s += (f'<{tag} width="{w + GAP}" height="{h}" condition="String.IsEqual(Window.Property({prop}),{shape})">'
                  f'{card(shape, focus, cid)}</{tag}>')
    return s


def on_row(numbers):
    return " | ".join(f"String.IsEqual(Window.Property(row),{j})" for j in numbers)


def button(cid, x, w, text, left, right, extra=""):
    return (f'<control type="button" id="{cid}"><left>{x}</left><top>46</top><width>{w}</width><height>60</height>'
            f'<font>Small</font><align>center</align><aligny>center</aligny><textcolor>FFEEEEEE</textcolor>'
            f'<focusedcolor>FF0F0F0F</focusedcolor><texturefocus border="30">pill.png</texturefocus>'
            f'<texturenofocus border="30" colordiffuse="B3202020">pill.png</texturenofocus><label>{text}</label>'
            f'<onleft>{left}</onleft><onright>{right}</onright>'
            f'<ondown condition="String.IsEqual(Window.Property(mode),rows)">SetFocus(100)</ondown>'
            f'<ondown condition="String.IsEqual(Window.Property(mode),grid)">SetFocus(500)</ondown>{extra}</control>')


def row(n):
    cid = 100 + n
    fade = ""
    if n < SLOTS - 1:
        fade = f'<animation effect="fade" start="100" end="0" time="180" condition="{on_row(range(n + 1, SLOTS))}">Conditional</animation>'
    return (f'<control type="group"><top>{n * PITCH}</top><height>{PITCH}</height>'
            f'<visible>!String.IsEmpty(Window.Property(row{n}.title))</visible>{fade}'
            + label(LEFT, 0, 1200, 44, "MediumBold", "FFF1F1F1", f"$INFO[Window.Property(row{n}.title)]")
            + f'<control type="fixedlist" id="{cid}"><left>{LEFT - 12}</left><top>46</top><width>{1932 - LEFT}</width><height>322</height>'
            + (f'<onup>{cid - 1}</onup>' if n else TOP_BAR) + f'<ondown>{cid + 1}</ondown>{TO_MENU}<onright>noop</onright>'
            f'<orientation>horizontal</orientation><scrolltime tween="cubic" easing="out">260</scrolltime>'
            f'<focusposition>0</focusposition><preloaditems>2</preloaditems>{layouts(f"row{n}.shape", cid, 322)}</control></control>')


def menu():
    """Icons down the left edge; with the remote on them the menu opens and shows its names."""
    is_open, w, h = "Control.HasFocus(50)", 420, 84
    show = f"<visible>{is_open}</visible>"
    fade = '<animation effect="fade" start="0" end="100" time="160">Visible</animation><animation effect="fade" start="100" end="0" time="160">Hidden</animation>'

    def line(focus):
        icon = "$INFO[ListItem.Art(icon)]"
        s = image(0, 20, 6, 44, "white.png", "$INFO[Window.Property(accent)]",
                  "<visible>String.IsEqual(ListItem.Property(path),Window.Property(section))</visible>")
        if not focus:
            return s + image(48, 21, 42, 42, icon, "FFC8C8C8", aspect="keep") + label(122, 0, 280, h, "Small", "FFE6E6E6", "$INFO[ListItem.Label]", show)
        return (s + image(22, 8, w - 44, h - 16, "pill.png", "FFFFFFFF", show).replace("<texture ", '<texture border="30" ')
                + image(48, 21, 42, 42, icon, "FFC8C8C8", f"<visible>!{is_open}</visible>", "keep")
                + image(48, 21, 42, 42, icon, BG, show, "keep")
                + label(122, 0, 280, h, "SmallBold", BG, "$INFO[ListItem.Label]", show))

    right = "".join(f'<onright condition="String.IsEqual(Window.Property(mode),rows) + String.IsEqual(Window.Property(row),{n}) + '
                    f'Integer.IsGreater(Container({100 + n}).NumItems,0)">SetFocus({100 + n})</onright>' for n in range(SLOTS))
    right += ('<onright condition="String.IsEqual(Window.Property(mode),grid) + Integer.IsGreater(Container(500).NumItems,0)">SetFocus(500)</onright>')
    return ('<control type="group"><visible>!String.IsEmpty(Window.Property(rail))</visible>'
            + image(0, 0, 1920, 1080, "white.png", "A6000000", show + fade)
            + image(0, 0, w, 1080, "white.png", "FF1A1A1A", show + fade)
            + f'<control type="list" id="50"><left>0</left><top>204</top><width>{w}</width><height>{h * 8}</height>'
            f'<onleft>noop</onleft>{right}<onup>noop</onup><ondown>noop</ondown><orientation>vertical</orientation>'
            f'<scrolltime>160</scrolltime><itemlayout width="{w}" height="{h}">{line(False)}</itemlayout>'
            f'<focusedlayout width="{w}" height="{h}">{line(True)}</focusedlayout></control></control>')


def page():
    slides = "".join(
        f'<animation effect="slide" end="0,-{PITCH}" time="260" tween="cubic" easing="out" condition="{on_row(range(k, SLOTS))}">Conditional</animation>'
        for k in range(1, SLOTS))
    x = '<?xml version="1.0" encoding="UTF-8"?>\n<window>\n<defaultcontrol always="true">12</defaultcontrol>\n<controls>\n'
    x += image(0, 0, 1920, 1080, "white.png", BG)
    # rows page
    x += '<control type="group"><visible>String.IsEqual(Window.Property(mode),rows)</visible>'
    x += ('<control type="image"><left>640</left><top>0</top><width>1280</width><height>640</height><aspectratio>scale</aspectratio>'
          '<fadetime>300</fadetime><texture background="true">$INFO[Window.Property(hero.art)]</texture></control>')
    x += image(640, 0, 900, 640, "fade_left.png", BG) + image(640, 200, 1280, 442, "fade_down.png", BG)
    x += label(LEFT, 190, 1040, 76, "LargeBold", "FFFFFFFF", "$INFO[Window.Property(hero.title)]", "<scroll>true</scroll>")
    x += label(LEFT, 268, 1040, 40, "Small", "FFBDBDBD", "$INFO[Window.Property(hero.meta)]")
    x += (f'<control type="textbox"><left>{LEFT}</left><top>322</top><width>860</width><height>190</height><font>Small</font>'
          '<textcolor>FFCFCFCF</textcolor><label>$INFO[Window.Property(hero.plot)]</label></control>')
    x += f'<control type="group"><top>{TOP}</top>{slides}{"".join(row(n) for n in range(SLOTS))}</control></control>'
    # grid page: folders and search results
    x += '<control type="group"><visible>String.IsEqual(Window.Property(mode),grid)</visible>'
    x += label(LEFT, 128, 1700, 60, "LargeBold", "FFFFFFFF", "$INFO[Window.Property(grid.title)]")
    x += (f'<control type="panel" id="500"><left>{LEFT - 12}</left><top>210</top><width>1720</width><height>870</height>' + TOP_BAR +
          f'{TO_MENU}<onright>noop</onright><ondown>noop</ondown><orientation>vertical</orientation>'
          f'<scrolltime tween="cubic" easing="out">260</scrolltime><preloaditems>1</preloaditems>{layouts("grid.shape", 500, 0)}</control></control>')
    # top bar
    x += image(LEFT, 44, 64, 64, "$INFO[Window.Property(logo)]", aspect="keep")
    x += label(LEFT + 82, 44, 700, 64, "MediumBold", "FFFFFFFF", "$INFO[Window.Property(name)]")
    x += button(11, 1660, 180, "Search", "12", "noop", "<visible>!String.IsEmpty(Window.Property(search))</visible>")
    x += button(12, 1400, 240, "Full menu", "noop", "11", "<visible>!String.IsEmpty(Window.Property(menu))</visible>")
    x += menu()
    x += label(80, 560, 1760, 60, "Medium", "FFBDBDBD", "$INFO[Window.Property(status)]", "<align>center</align>")
    x += "\n</controls>\n</window>\n"
    xml.dom.minidom.parseString(x.encode())
    with open(os.path.join(OUT, "1080i", "page.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(x)


def package():
    with open(os.path.join(ADDON, "addon.xml"), encoding="utf-8") as f:
        version = re.search(r'<addon [^>]*version="([^"]+)"', f.read()).group(1)
    os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
    path = os.path.join(HERE, "dist", "script.tvpages-%s.zip" % version)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, _, names in sorted(os.walk(ADDON)):
            for name in sorted(names):
                if "__pycache__" not in folder and not name.startswith("page_"):  # page_*: made on the box, per skin
                    full = os.path.join(folder, name)
                    z.write(full, os.path.relpath(full, HERE).replace(os.sep, "/"))
        z.write(os.path.join(HERE, "LICENSE"), "script.tvpages/LICENSE")
    print("made", os.path.relpath(path, HERE))


if __name__ == "__main__":
    for folder in ("1080i", "media"):
        os.makedirs(os.path.join(OUT, folder), exist_ok=True)
    textures()
    icons()
    app_icon()
    page()
    for name in ("default.py", "youtube_tv.py", "netflix_tv.py", "fonts.py"):
        with open(os.path.join(ADDON, name), encoding="utf-8") as f:
            ast.parse(f.read())
    print("textures, page.xml and scripts ok")
    if "zip" in sys.argv[1:]:
        package()
