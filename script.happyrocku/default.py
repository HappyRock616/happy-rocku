"""App-style page: artwork on top, side-scrolling rows below. Usage: RunScript(script.happyrocku,<service>)"""
import hashlib
import importlib
import json
import os
import re
import sys
import threading
import time
from urllib.parse import quote_plus

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON = xbmcaddon.Addon()
ROOT = xbmcvfs.translatePath(ADDON.getAddonInfo("path"))
CACHE = os.path.join(xbmcvfs.translatePath(ADDON.getAddonInfo("profile")), "cache")
SLOTS, ROW_ITEMS, GRID_ITEMS = 8, 20, 100
ROW0, GRID, SEARCH, MORE, MENU = 100, 500, 11, 12, 50
BACK = (9, 10, 92, 216)
FRESH = 45 * 60  # seconds that stored rows are used without asking the service again
FIELDS = ["title", "art", "plot", "runtime", "year", "studio", "showtitle", "season", "episode", "resume"]


def rpc(method, **params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})))
    if "error" in reply:
        xbmc.log("[happyrocku] %s failed: %s" % (method, reply["error"].get("message")), xbmc.LOGWARNING)
    return reply.get("result") or {}


class Queue:
    """One folder request at a time: the Netflix add-on fails when two overlap. What the user opens
    goes first; the rows of a page wait for that, and while a video is starting or playing."""
    def __init__(self):
        self.lock, self.urgent, self.count = threading.Lock(), 0, threading.Lock()

    def wait_turn(self, closing):
        monitor = xbmc.Monitor()
        while not closing() and (self.urgent or xbmc.getCondVisibility(
                "Player.HasVideo | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)")):
            if monitor.waitForAbort(0.2):
                return

    def __enter__(self):
        with self.count:
            self.urgent += 1

    def __exit__(self, *_):
        with self.count:
            self.urgent -= 1


QUEUE = Queue()


def fetch(path, limit):
    with QUEUE.lock:
        return read_folder(path, limit)


class Positions:
    """Where the user stopped, kept on the box for services that do not tell"""
    PATH = os.path.join(os.path.dirname(CACHE), "positions.json")

    def __init__(self):
        self.on, self.data = False, {}

    def start(self):
        self.on = True
        try:
            with open(self.PATH, encoding="utf-8") as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            pass

    def save(self, path, resume):
        self.data.pop(path, None)
        if resume["position"]:
            self.data[path] = resume
        while len(self.data) > 300:
            self.data.pop(next(iter(self.data)))
        os.makedirs(os.path.dirname(self.PATH), exist_ok=True)
        with open(self.PATH, "w", encoding="utf-8") as f:
            json.dump(self.data, f)


POSITIONS = Positions()


SMALLER = {}  # what to change in picture addresses, so a service does not send far bigger ones than the cards


def read_folder(path, limit):
    files = rpc("Files.GetDirectory", directory=path, media="video", properties=FIELDS,
                limits={"start": 0, "end": limit}).get("files") or []
    for f in files:  # names can hold [COLOR ...] marks and invisible characters
        for key in ("label", "title"):
            f[key] = re.sub(r"\[/?(?:COLOR|B|I|LIGHT|UPPERCASE|CAPITALIZE)[^\]]*\]|[\u200b\u2060\ufeff]", "",
                            f.get(key) or "")
        for kind, address in (f.get("art") or {}).items():
            for old, new in SMALLER.get("backdrop" if kind.endswith("fanart") else "card", ()):
                f["art"][kind] = address = address.replace(old, new)
        if POSITIONS.on and f.get("file") in POSITIONS.data:
            f["resume"] = POSITIONS.data[f["file"]]
    return [f for f in files if f.get("file") and not f["label"].lower().startswith("next page")]


def is_season(f):
    return f.get("type") == "season" or f.get("filetype") == "directory" and (
        f.get("type") != "tvshow" and f.get("season", -1) > 0 or "?_=season&" in f["file"])


def open_folder(path, art=None):
    """A folder's contents. A show with a single season opens straight on its episodes."""
    files = fetch(path, GRID_ITEMS)
    seasons = [f for f in files if is_season(f)]
    if len(seasons) == 1:
        files = fetch(seasons[0]["file"], GRID_ITEMS) or files
    for f in files:
        if is_season(f) and not f.get("art"):  # seasons without a picture get the one of the show
            f["art"] = art or {}
    if len({f.get("showtitle") for f in files if f.get("type") == "episode"}) == 1:
        for f in files:  # all of one show: its name is above the list already
            if f.get("type") == "episode" and f.get("showtitle") and f.get("episode", -1) > 0:
                f["short"] = meta(f)[len(f["showtitle"]):].strip()
    return files


def cache_file(path):
    return os.path.join(CACHE, hashlib.md5(path.encode()).hexdigest() + ".json")


def cache_read(path):
    try:
        with open(cache_file(path), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def cache_age(path):
    try:
        return time.time() - os.path.getmtime(cache_file(path))
    except OSError:
        return FRESH * 100


def cache_write(path, files):
    os.makedirs(CACHE, exist_ok=True)
    with open(cache_file(path), "w", encoding="utf-8") as f:
        json.dump(files, f)


def meta(f):
    if "meta" in f:
        return f["meta"]
    bits = []
    if f.get("type") == "tvshow":
        count = f.get("season", 0)
        if count > 0:
            bits.append("%d season%s" % (count, "" if count == 1 else "s"))
    elif is_season(f):
        if f.get("episode", -1) > 0:
            bits.append("%d episode%s" % (f["episode"], "" if f["episode"] == 1 else "s"))
    elif f.get("type") == "episode" and f.get("episode", -1) > 0:
        bits.append("%s  S%d E%d" % (f["showtitle"], f.get("season", 0), f["episode"]))
    elif f.get("studio"):
        bits.append(f["studio"][0])
    if f.get("year", 0) > 1900:
        bits.append(str(f["year"]))
    secs = f.get("runtime") or 0
    if secs >= 3600:
        bits.append("%dh %02dm" % (secs // 3600, secs % 3600 // 60))
    elif secs >= 60:
        bits.append("%d min" % (secs // 60))
    return "  \u2022  ".join(bits)


def pictures(f):
    """(wide, tall, backdrop) artwork for a video or folder"""
    art = f.get("art") or {}
    if art.get("landscape") and art["landscape"] == art.get("poster"):  # a poster passed off as a wide picture
        art = dict(art, landscape=art.get("fanart"))
    wide = art.get("landscape") or art.get("thumb") or art.get("fanart") or art.get("icon") or art.get("poster", "")
    tall = (art.get("poster") or art.get("tvshow.poster") or art.get("season.poster")
            or art.get("thumb") or art.get("icon", ""))
    return wide, tall, art.get("fanart") or art.get("tvshow.fanart") or wide


def to_item(f, shape):
    wide, tall, _ = pictures(f)
    li = xbmcgui.ListItem(f.get("title") or f.get("label") or "", f.get("short") or meta(f), offscreen=True)
    li.setArt({"thumb": tall if shape == "poster" else wide})
    li.setProperty("length", f.get("length", ""))
    li.setProperty("fit", f.get("fit", ""))
    resume = {"position": f["percent"], "total": 100} if f.get("percent") else f.get("resume") or {}
    if resume.get("total") and resume.get("position"):
        li.getVideoInfoTag().setResumePoint(resume["position"], resume["total"])
        li.setProperty("progress", "1")
    return li


class Page(xbmcgui.WindowXML):
    def __new__(cls, *args, **kwargs):
        return super().__new__(cls, *args)

    def __init__(self, *args, **kwargs):
        super().__init__()
        self.svc = kwargs["svc"]
        self.provider = importlib.import_module(self.svc["provider"]) if self.svc.get("provider") else None
        self.direct = kwargs.get("direct")
        self.token = str(id(self))
        self.started = self.closing = False
        self.slots, self.shown, self.last = [], None, (ROW0, 0)
        self.sections = self.svc.get("sections") or []
        SMALLER.update(self.svc.get("smaller_art", {}))
        if self.svc.get("own_positions"):
            POSITIONS.start()
        # Pages of rows: home, and the sections that have "rows". "rows" holds what is loaded so far
        self.home = {"section": "home", "key": self.svc["name"], "folder": None, "rows": [], "done": False}
        self.pages, self.page = {"home": self.home}, self.home
        self.trouble = False  # the service showed an error: stop asking until something is opened again
        self.ready = threading.Event()  # set once the service is prepared, e.g. on the right profile
        # The open list (None on the rows page) and the ones Back returns to
        self.grid, self.stack = None, []
        # What each list holds. Cards are never read back from Kodi: doing so while a row
        # is being replaced crashes it. The lock keeps reading and replacing apart.
        self.data, self.lock = {}, threading.RLock()

    def onInit(self):
        if self.started:  # back from a video: highlight the same card again
            xbmc.sleep(60)
            self.getControl(self.last[0]).selectItem(self.last[1])
            self.setFocusId(self.last[0])
            return
        self.started = True
        for key, value in {
                "token": self.token, "mode": "rows", "row": "0", "name": self.svc["name"], "accent": self.svc["accent"],
                "search": "1" if self.svc.get("search") else "",
                "menu": "" if self.svc.get("menu") is False else "1", "rail": "1" if self.sections else "", "status": "Loading\u2026",
                "logo": xbmcaddon.Addon(self.svc["addon"]).getAddonInfo("icon")}.items():
            self.setProperty(key, value)
        self.fill_menu()
        threading.Thread(target=self.prepare, daemon=True).start()
        if self.direct:
            self.open_grid(self.svc["name"], self.direct)
        else:
            threading.Thread(target=self.load_rows, args=(self.home,), daemon=True).start()
        threading.Thread(target=self.follow_focus, daemon=True).start()

    # --- rows -----------------------------------------------------------
    def prepare(self):
        try:
            if self.svc.get("setup"):
                importlib.import_module(self.svc["setup"]).setup()
        except Exception as err:
            xbmc.log("[happyrocku] %s setup failed: %r" % (self.svc["name"], err), xbmc.LOGERROR)
        self.ready.set()

    def subfolders(self, path):
        """The folders inside a folder, each to be shown as a row"""
        files, first = fetch(path, GRID_ITEMS), self.svc.get("first", [])
        files.sort(key=lambda f: f["label"] not in first)  # the favourites go on top, the rest keeps its order
        for f in files:
            if re.search(self.svc.get("skip", "$^"), f["label"]):
                continue
            title = re.sub(r"\s*\(\d+\+?\)$", "", f["label"])
            if f.get("filetype") == "directory" and not title.lower().startswith(("continue watching", "my list")):
                yield {"title": title, "path": f["file"]}

    def row_list(self, page):
        if page["folder"]:
            yield from self.subfolders(page["folder"])
            return
        for row in self.svc["rows"]:
            if row.get("folder"):
                yield from self.subfolders(row["folder"])
            else:
                yield row

    def sources(self, page, live=False):
        """Yields (row, videos). With `live` only the rows that change while watching"""
        if self.provider:
            for title, files in self.provider.rows(SLOTS):
                yield {"title": title}, files[:ROW_ITEMS]
            return
        rows = self.row_list(page)
        while True:
            while not self.closing and self.page is not page:  # left again: carry on when the user comes back
                xbmc.sleep(200)
            QUEUE.wait_turn(lambda: self.closing)
            if self.closing or self.trouble:
                return
            row = next(rows, None)
            if row is None:
                return
            if live and not row.get("live"):
                if row.get("path") is None or page["folder"]:
                    return
                continue
            yield row, fetch(row["path"], ROW_ITEMS)

    def load_rows(self, page):
        cached = cache_read(page["key"])
        if cached:
            self.show_rows(page, cached)
        live = bool(cached) and not self.provider and cache_age(page["key"]) < FRESH
        if live and (page["folder"] or not any(r.get("live") for r in self.svc["rows"])):
            page["done"] = True
            return
        fresh = []
        self.ready.wait(40)
        try:
            for row, files in self.sources(page, live):
                if self.closing:
                    return
                if live:  # only this row is new, the others stay as they are
                    if files:
                        rest = [r for r in cached if r[0]["title"] != row["title"]]
                        self.show_rows(page, [[row, files]] + rest)
                        for f in files:  # it may have been watched elsewhere since
                            if (f.get("resume") or {}).get("position"):
                                self.remember(f["file"], f["resume"])
                    break
                if files:
                    fresh.append([row, files])
                    if not cached:
                        self.show_rows(page, fresh)
                    if len(fresh) == SLOTS:
                        break
        except Exception as err:  # a changed add-on must not leave a blank page
            xbmc.log("[happyrocku] %s rows failed: %r" % (page["key"], err), xbmc.LOGERROR)
        if fresh and not self.trouble:
            cache_write(page["key"], fresh)
            if cached:
                self.show_rows(page, fresh)
        page["done"] = True
        if not self.grid and self.page is page:
            self.rows_status()

    def rows_status(self):
        self.setProperty("status", "" if self.page["rows"] else "Loading\u2026" if not self.page["done"] else
                         self.no_answer() if self.trouble else
                         self.svc.get("empty") or "Nothing to show yet. Check that %s is signed in." % self.svc["name"])

        if self.page["done"] and not self.page["rows"] and self.getFocusId() not in (MENU, SEARCH):
            self.setFocusId(MENU if self.sections else SEARCH)  # without cards the remote would have nothing to move

    def no_answer(self):
        return "%s is not answering right now. Please try again in a few minutes." % self.svc["name"]

    def close_error_box(self):
        """An add-on that fails puts up a box, and everything waits behind it. Say it on the page instead."""
        if QUEUE.lock.locked() and xbmc.getCondVisibility("Window.IsActive(okdialog)"):
            xbmc.log("[happyrocku] %s showed an error, closed: %s" % (
                self.svc["name"], xbmc.getInfoLabel("Control.GetLabel(9)")[:200]), xbmc.LOGWARNING)
            self.trouble = True
            xbmc.executebuiltin("Dialog.Close(okdialog,true)", True)

    def selected(self, cid):
        """(position, video) highlighted in a list, or (0, None)"""
        with self.lock:
            files = self.data.get(cid) or []
            pos = self.getControl(cid).getSelectedPosition() if files else -1
            return (pos, files[pos]) if 0 <= pos < len(files) else (0, None)

    def fill(self, cid, files, shape, at=None):
        """Replaces a list. Goes to position `at`, or stays on the same video when it is still there."""
        with self.lock:
            focused = self.getFocusId() == cid
            pos, current = self.selected(cid) if at is None else (at, None)
            if current:
                pos = next((i for i, f in enumerate(files) if f["file"] == current["file"]), pos)
            box = self.getControl(cid)
            self.data[cid] = []
            box.reset()
            box.addItems([to_item(f, shape) for f in files])
            if files:
                box.selectItem(min(pos, len(files) - 1))
            self.data[cid] = files
            if focused and files:  # an emptied list silently drops the remote, so hand it back
                self.setFocusId(cid)

    def show_rows(self, page, rows):
        if self.closing:
            return
        with self.lock:
            first = not page["rows"]
            page["rows"] = [(r, f) for r, f in rows if f][:SLOTS]
            if self.page is not page:
                return
            self.draw_rows()
        if first and page["rows"] and not self.grid:
            self.setProperty("status", "")
            xbmc.sleep(100)
            focus = self.getFocusId()
            # Opened from the menu: go to the cards, unless the user has moved on to another line
            if self.page is page and not self.grid and (focus != MENU or page is not self.home and self.sections[
                    self.getControl(MENU).getSelectedPosition()]["path"] == page["section"]):
                self.setFocusId(ROW0)

    def draw_rows(self, start=None):
        """Puts the rows of the current page on screen, changing only the ones that differ"""
        rows = self.page["rows"]
        for n, (row, files) in enumerate(rows):
            if n < len(self.slots) and self.slots[n] == (row["title"], files):
                continue
            shape = row.get("shape", self.svc["shape"])
            self.setProperty("row%d.shape" % n, shape)
            self.setProperty("row%d.title" % n, row["title"])
            self.fill(ROW0 + n, files, shape, start)
        for n in range(len(rows), len(self.slots)):
            self.setProperty("row%d.title" % n, "")
            self.fill(ROW0 + n, [], self.svc["shape"], 0)
        self.slots = [(r["title"], f) for r, f in rows]

    def focus_lost(self):
        return (self.data.get(self.last[0]) and not self.getProperty("status")
                and xbmc.getInfoLabel("Window.Property(token)") == self.token
                and not xbmc.getInfoLabel("System.CurrentControl")
                and not xbmc.getCondVisibility("System.HasActiveModalDialog | Player.HasVideo"))

    # --- hero follows the highlighted card ------------------------------
    def follow_focus(self):
        monitor, lost = xbmc.Monitor(), 0
        while not self.closing and not monitor.waitForAbort(0.12):
            if xbmc.getCondVisibility("Window.IsActive(home)"):  # Home was pressed: do not linger behind it
                self.closing = True
                self.close()
                return
            self.close_error_box()
            lost = lost + 1 if self.focus_lost() else 0
            if lost >= 3:
                lost = 0
                xbmc.log("[happyrocku] focus was lost, restoring", xbmc.LOGINFO)
                self.setFocusId(self.last[0])
            try:
                cid = self.getFocusId()
                if ROW0 <= cid < ROW0 + SLOTS:
                    self.setProperty("row", str(cid - ROW0))
                elif cid != GRID:
                    continue
                pos, video = self.selected(cid)
            except RuntimeError:
                continue
            if not video:
                continue
            self.last = (cid, pos)
            if (cid, video["file"]) != self.shown:
                self.shown = (cid, video["file"])
                self.setProperty("hero.title", video.get("title") or video.get("label") or "")
                self.setProperty("hero.meta", meta(video))
                self.setProperty("hero.plot", (video.get("plot") or "").strip())
                self.setProperty("hero.art", pictures(video)[2])

    # --- side menu ------------------------------------------------------
    def fill_menu(self):
        items = []
        for s in self.sections:
            li = xbmcgui.ListItem(s["title"], offscreen=True)
            li.setArt({"icon": os.path.join(ROOT, "resources", "skins", "Default", "media", "icon_%s.png" % s["icon"])})
            li.setProperty("path", s["path"])
            items.append(li)
        if items:
            self.getControl(MENU).addItems(items)
            self.mark_section("home")

    def mark_section(self, path):
        """Marks where the user is, and has the menu open on that line"""
        self.setProperty("section", path)
        for n, s in enumerate(self.sections):
            if s["path"] == path:
                self.getControl(MENU).selectItem(n)

    def open_section(self, n):
        if not 0 <= n < len(self.sections):
            return
        section = self.sections[n]
        if section["path"] == "search":
            self.ask_search()
        elif section["path"] == "home":
            self.stack = []
            self.show_rows_page(self.home)
        elif section.get("rows"):
            self.stack = [self.home]
            self.open_rows(section["path"], section["path"])
        elif section.get("run"):
            xbmc.executebuiltin(section["run"])
        else:
            self.stack = [self.home]  # Back goes to the home rows
            self.load_grid(section["title"], section["path"], section["path"])

    def open_rows(self, path, section):
        page = self.pages.get(path)
        if not page or page["done"] and not page["rows"]:  # new, or it failed before
            self.trouble = False
            page = self.pages[path] = {"section": section, "key": self.svc["name"] + path, "folder": path,
                                       "rows": [], "done": False}
            threading.Thread(target=self.load_rows, args=(page,), daemon=True).start()
        self.show_rows_page(page)

    def ask_search(self):
        if "{q}" not in self.svc["search"]:  # the add-on asks for the text itself
            self.open_grid("Search results", self.svc["search"], "search")
            return
        text = xbmcgui.Dialog().input("Search " + self.svc["name"])
        if text:
            self.open_grid("Results for \u201c%s\u201d" % text,
                           self.svc["search"].replace("{q}", quote_plus(text)), "search")

    # --- folders, search, playback --------------------------------------
    def open_grid(self, title, path, section=None, art=None):
        if self.grid:
            self.grid["at"] = self.selected(GRID)[0]
        self.stack.append(self.grid or self.page)
        self.load_grid(title, path, section or self.getProperty("section"), art)

    def load_grid(self, title, path, section, art=None):
        grid = {"art": art, "title": title, "path": path, "section": section, "files": [], "at": 0, "shape": "landscape", "done": False}
        self.show_grid(grid)
        threading.Thread(target=self.read_grid, args=(grid,), daemon=True).start()

    def show_grid(self, grid):
        with self.lock:
            self.grid = grid
            self.setProperty("grid.shape", grid["shape"])
            self.fill(GRID, grid["files"], grid["shape"], grid["at"])
        self.setProperty("grid.title", grid["title"])
        self.setProperty("status", "" if grid["files"] else "Nothing here yet." if grid["done"] else "Loading\u2026")
        self.setProperty("mode", "grid")
        self.mark_section(grid["section"])
        if grid["files"]:
            xbmc.sleep(80)
            self.setFocusId(GRID)

    def show_rows_page(self, page):
        with self.lock:
            self.grid = None
            if self.page is not page:
                self.page, self.last = page, (ROW0, 0)
                self.setProperty("row", "0")
                self.draw_rows(0)
        self.setProperty("mode", "rows")
        self.rows_status()
        self.mark_section(page["section"])
        if self.slots:
            xbmc.sleep(60)
            self.setFocusId(ROW0 + int(self.getProperty("row") or 0))

    def read_grid(self, grid):
        """Shows the first page at once and the rest together. Keeps going when a folder is opened on top,
        so Back finds the list complete."""
        rest = []
        self.trouble = False
        self.ready.wait(40)
        try:
            if self.provider:
                pages = self.provider.pages(grid["path"])
            else:
                with QUEUE:
                    pages = [open_folder(grid["path"], grid["art"])]
            for files in pages:
                if self.closing:
                    return
                if grid["files"]:
                    rest.extend(files)
                elif files:
                    self.add_page(grid, files)
        except Exception as err:
            xbmc.log("[happyrocku] %s failed: %r" % (grid["path"], err), xbmc.LOGERROR)
        if rest and not self.closing:
            self.add_page(grid, rest)
        grid["done"] = True
        if self.grid is grid and not grid["files"] and not self.closing:
            self.setProperty("status", self.no_answer() if self.trouble else "Nothing here yet.")
            if self.getFocusId() != MENU:
                self.setFocusId(SEARCH)

    def add_page(self, grid, files):
        with self.lock:
            opening = not grid["files"]
            # seasons stay wide cards: those have a name under them, their pictures are often all the same
            if opening and files[0].get("type") in ("movie", "tvshow") and not is_season(files[0]):
                grid["shape"] = "poster"
            if self.grid is not grid:
                grid["files"].extend(files)
                return
            if not opening:
                box = self.getControl(GRID)
                new, focused = [to_item(f, grid["shape"]) for f in files], self.getFocusId() == GRID
                pos = box.getSelectedPosition()
                box.addItems(new)  # this sends Kodi back to the first card
                box.selectItem(pos)
                grid["files"].extend(files)
                if focused:
                    self.setFocusId(GRID)
                return
            grid["files"].extend(files)
            self.setProperty("grid.shape", grid["shape"])
            self.fill(GRID, grid["files"], grid["shape"], 0)
        self.setProperty("status", "")
        xbmc.sleep(80)
        # Do not pull the user out of the menu when they have already moved on to another line
        if self.grid is grid and not (self.getFocusId() == MENU and self.sections[
                self.getControl(MENU).getSelectedPosition()]["path"] != grid["section"]):
            self.setFocusId(GRID)

    def go_back(self):
        if self.getFocusId() == MENU and (self.grid["files"] if self.grid else self.slots):  # just close the menu
            self.mark_section(self.getProperty("section"))
            self.setFocusId(GRID if self.grid else ROW0 + int(self.getProperty("row") or 0))
        elif not self.stack or (self.direct and len(self.stack) == 1):
            self.closing = True
            self.close()
        else:
            grid = self.stack.pop()
            if "rows" in grid:
                self.show_rows_page(grid)
            else:
                self.show_grid(grid)

    def onAction(self, action):
        # Back while a video is still loading should not also close the page
        if action.getId() in BACK and not xbmc.getCondVisibility(
                "Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)"):
            self.go_back()

    def onClick(self, cid):
        if cid == SEARCH:
            self.ask_search()
        elif cid == MENU:
            self.open_section(self.getControl(MENU).getSelectedPosition())
        elif cid == MORE:
            xbmc.executebuiltin("ActivateWindow(10025,plugin://%s/,return)" % self.svc["addon"])
        elif cid == GRID or ROW0 <= cid < ROW0 + SLOTS:
            _, video = self.selected(cid)
            if not video:
                return
            if re.search(self.svc.get("rows_folders", "$^"), video["file"]):  # a folder of rows
                self.stack.append(self.grid or self.page)
                self.open_rows(video["file"], self.getProperty("section"))
                return
            if video.get("filetype") == "directory":
                self.open_grid(video.get("title") or video.get("label") or "", video["file"], art=video.get("art"))
                return
            kind, dbid = video.get("type"), video.get("id")
            item = {kind + "id": dbid} if dbid and kind in ("movie", "episode") else {"file": video["file"]}
            threading.Thread(target=self.play, args=(item, video), daemon=True).start()

    def play(self, item, video):
        """Starts at the saved position, and remembers where the user stops. Kodi does not know the position
        of an add-on's video by itself, so it is given along."""
        self.ready.wait(40)
        start = int((video.get("resume") or {}).get("position") or 0)
        rpc("Player.Open", item=item, options={"resume": {
            "hours": start // 3600, "minutes": start % 3600 // 60, "seconds": start % 60, "milliseconds": 0} if start else True})
        if self.provider:
            return
        player, monitor, at, total = xbmc.Player(), xbmc.Monitor(), 0, 0
        for _ in range(80):  # wait for the picture
            if monitor.waitForAbort(0.5):
                return
            if player.isPlayingVideo():
                break
        checked, playing = False, None
        while player.isPlayingVideo():
            try:
                if playing is None and at > 0:
                    playing = player.getPlayingFile()
                elif playing and player.getPlayingFile() != playing:  # the next episode began by itself
                    at = total
                    break
                at, total = player.getTime(), player.getTotalTime()
                if at > 0 and total > 0 and not checked:
                    checked = True
                    if start and at < start - 30:  # it began at the beginning anyway
                        player.seekTime(start)
            except RuntimeError:  # stopped in between
                break
            if monitor.waitForAbort(1):
                return
        if total:
            self.remember(video["file"], {"position": at if at < total * 0.95 else 0.0, "total": total})

    def remember(self, path, resume):
        """Gives a video its new position in every list, so opening it again goes on from there"""
        if POSITIONS.on:
            POSITIONS.save(path, resume)
        with self.lock:
            lists = [files for page in self.pages.values() for _, files in page["rows"]]
            lists += [g["files"] for g in [self.grid] + self.stack if g and "files" in g]
            for files in lists:
                for f in files:
                    if f["file"] == path:
                        f["resume"] = resume
        for page in self.pages.values():
            if page["rows"] and page["done"]:
                age = os.path.getmtime(cache_file(page["key"])) if os.path.exists(cache_file(page["key"])) else 0
                cache_write(page["key"], page["rows"])
                os.utime(cache_file(page["key"]), (age, age))  # still as old as it was


def page_name():
    """The layout file, with fonts the skin in use has"""
    try:
        import fonts
        fontset = rpc("Settings.GetSettingValue", setting="lookandfeel.font").get("value") or "Default"
        return fonts.page_file(os.path.join(ROOT, "resources", "skins", "Default", "1080i"),
                               xbmcvfs.translatePath("special://skin/"), xbmc.getSkinDir(), fontset)
    except Exception as err:  # the page still works then, with Kodi's standard font
        xbmc.log("[happyrocku] fonts of this skin not read: %r" % err, xbmc.LOGWARNING)
        return "page.xml"


def main():
    with open(os.path.join(ROOT, "services.json"), encoding="utf-8") as f:
        services = json.load(f)
    name = sys.argv[1] if len(sys.argv) > 1 else "youtube"
    if name == "check":
        importlib.import_module(services["youtube"]["provider"]).check()
        return
    if name not in services:
        xbmcgui.Dialog().notification("Happy RockU", "No page called " + name)
        return
    page = Page(page_name(), ROOT, "Default", "1080i", svc=services[name],
                direct=sys.argv[2] if len(sys.argv) > 2 else None)
    page.doModal()
    page.closing = True
    xbmc.log("[happyrocku] page closed", xbmc.LOGINFO)


if __name__ == "__main__":
    main()
