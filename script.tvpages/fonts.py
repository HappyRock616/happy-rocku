"""Fits the page's text to the skin in use.

A Kodi window can only use fonts the running skin defines, and every skin has its own names for them. page.xml is
written with the names in WANTED. When the skin has those, it is used as it is; otherwise a copy is
made in which each name is replaced by the skin's font of the nearest size.
"""
import glob
import os
import re
import xml.etree.ElementTree as ET

# name in page.xml: (size on a 1080-line screen, bold)
WANTED = {"Tiny": (25, False), "Small": (28, False), "SmallBold": (28, True), "Medium": (36, False),
          "MediumBold": (36, True), "LargeBold": (46, True)}
FITS = 5  # a skin's own font of the same name is kept when its size is at most this far off
NO_TEXT = re.compile(r"icon|symbol|awesome|weather|clock|teletext|glyph", re.I)  # these may hold no letters at all
ODD = re.compile(r"narrow|condensed|italic|lyrics|debug", re.I)
BOLD = re.compile(r"bold|black|heavy|semibd", re.I)


def read(path, fontset, scale=1.0):
    """{name: (size, bold, how unsuitable)} of a fontset in a Font.xml, or of its first one when that is missing"""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        root = ET.fromstring(re.sub(r"<!--.*?-->", "", f.read(), flags=re.S).strip())
    sets = root.findall("fontset")
    chosen = next((s for s in sets if s.get("id") == fontset), sets[0])
    fonts = {}
    for font in chosen.findall("font"):
        name, size = (font.findtext("name") or "").strip(), (font.findtext("size") or "").strip()
        if not name or not size.replace(".", "", 1).isdigit():
            continue
        file, style = font.findtext("filename") or "", (font.findtext("style") or "").lower()
        fonts.setdefault(name, (float(size) * scale, bool(BOLD.search(name + " " + file + " " + style)),
                                50 if NO_TEXT.search(name + " " + file) else 3 if ODD.search(name + " " + file) or "case" in style
                                else 6 if "italic" in style or "mono" in (name + file).lower() else 0))
    return fonts


def match(fonts):
    """{name in page.xml: name in the skin}"""
    chosen = {}
    for name, (size, bold) in WANTED.items():
        own = fonts.get(name)
        if own and abs(own[0] - size) <= FITS:
            chosen[name] = name
            continue
        if fonts:  # too small reads worse than too big; the right weight is worth 4 points of size
            chosen[name] = min(fonts, key=lambda n: (
                abs(fonts[n][0] - size) * (1 if fonts[n][0] >= size else 1.3)
                + (4 if fonts[n][1] != bold else 0) + fonts[n][2], n))
    return chosen


def skin_fonts(skin_path, fontset):
    """The fonts of the skin in this folder, with sizes as they are on a 1080-line page"""
    root = ET.parse(os.path.join(skin_path, "addon.xml")).getroot()
    sizes = [r for r in root.iter("res") if r.get("folder")]
    sizes.sort(key=lambda r: (r.get("default") != "true", r.get("aspect") != "16:9"))
    for res in sizes:
        for path in glob.glob(os.path.join(skin_path, res.get("folder"), "[Ff]ont.xml")):
            return read(path, fontset, 1080 / float(res.get("height") or 1080))
    return {}


def page_file(folder, skin_path, skin_id, fontset):
    """Name of the page file to open in `folder` for this skin"""
    names = match(skin_fonts(skin_path, fontset))
    if not names or all(k == v for k, v in names.items()):
        return "page.xml"
    with open(os.path.join(folder, "page.xml"), encoding="utf-8") as f:
        page = f.read()
    page = re.sub(r"<font>(\w+)</font>", lambda m: "<font>%s</font>" % names.get(m.group(1), m.group(1))
                  .replace("&", "&amp;").replace("<", "&lt;"), page)
    name = "page_%s.xml" % re.sub(r"\W+", "_", skin_id)
    path = os.path.join(folder, name)
    try:
        with open(path, encoding="utf-8") as f:
            same = f.read() == page
    except OSError:
        same = False
    if not same:
        with open(path, "w", encoding="utf-8") as f:
            f.write(page)
    return name
