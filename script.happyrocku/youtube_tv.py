"""YouTube rows from YouTube's own TV interface, through plugin.video.youtube's saved sign-in.

Needs no personal Google API key. Paths handled here:
  yt:browse:<id>   a channel, playlist or feed
  yt:search:<text> search results
"""
from urllib.parse import unquote_plus

import xbmc

PLAY = "plugin://plugin.video.youtube/play/?video_id="
_client = None


def client():
    global _client
    if _client is None:
        from youtube_plugin.kodion.context import XbmcContext
        from youtube_plugin.youtube.provider import Provider
        _client = Provider().get_client(context=XbmcContext())
    return _client


# --- reading YouTube's nested replies ---------------------------------------
def find(node, key):
    """Every value stored under key, in page order, without searching inside a match."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            else:
                yield from find(v, key)
    elif isinstance(node, list):
        for v in node:
            yield from find(v, key)


def first(node, key):
    return next(find(node, key), None)


def text(node):
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        return node.get("simpleText") or "".join(r.get("text", "") for r in node.get("runs", []))
    return ""


def tile(t):
    target = t.get("onSelectCommand") or {}
    video = (first(target, "watchEndpoint") or {}).get("videoId")
    browse = (first(target, "browseEndpoint") or {}).get("browseId")
    if not video and (not browse or browse.startswith("MV")):  # MV: a rented or bought film, not playable here
        return None
    head = first(t.get("header"), "tileHeaderRenderer") or {}
    data = first(t.get("metadata"), "tileMetadataRenderer") or {}
    title = text(data.get("title"))
    if not title:
        return None
    lines = []
    for line in data.get("lines", []):
        parts = [text(i.get("text")) for i in find(line, "lineItemRenderer")]
        lines.append(" ".join(p.strip() for p in parts if p.strip()))
    thumbs = (head.get("thumbnail") or {}).get("thumbnails") or []
    image = max(thumbs, key=lambda x: x.get("width", 0)).get("url", "") if thumbs else ""
    if image.startswith("//"):
        image = "https:" + image
    length = text((first(head, "thumbnailOverlayTimeStatusRenderer") or {}).get("text"))
    seen = (first(head, "thumbnailOverlayResumePlaybackRenderer") or {}).get("percentDurationWatched", 0)
    return card(title, image, lines, length, seen, video=video, target=browse)


def lockup(t):
    """The newer card format. Shorts are skipped: they are upright clips that do not fit a row."""
    kind, content = t.get("contentType", ""), t.get("contentId")
    title = ((first(t, "lockupMetadataViewModel") or {}).get("title") or {}).get("content", "")
    if not content or not title or kind.endswith("SHORT"):
        return None
    lines = []
    for row in first(t.get("metadata"), "metadataRows") or []:
        parts = [(m.get("text") or {}).get("content", "") for m in row.get("metadataParts", [])]
        lines.append(" \u2022 ".join(x for x in parts if x))
    sources = (first(t.get("contentImage"), "image") or {}).get("sources") or []
    image = max(sources, key=lambda x: int(x.get("width") or 0)).get("url", "") if sources else ""
    video = kind.endswith("VIDEO")
    return card(title, "https:" + image if image.startswith("//") else image, lines,
                (first(t.get("contentImage"), "thumbnailBadgeViewModel") or {}).get("text", "") if video else "",
                (first(t.get("contentImage"), "thumbnailOverlayProgressBarViewModel") or {}).get("startPercent", 0),
                video=content if video else "",
                target=("VL" if "PLAYLIST" in kind and not content.startswith("VL") else "") + content)


def card(title, image, lines, length, percent, video="", target=""):
    lines = [x for x in lines if x]
    item = {
        "title": title, "label": title, "art": {"thumb": image},
        "meta": "  \u2022  ".join(lines), "short": lines[0] if lines else "", "length": length.split(" video")[0], "percent": percent,
        "filetype": "file" if video else "directory", "file": PLAY + video if video else "yt:browse:" + target}
    if not video and target.startswith("UC"):  # a channel: its picture is square, so show all of it
        item["fit"] = "1"
    if video:
        item["art"]["fanart"] = "https://i.ytimg.com/vi/%s/hq720.jpg" % video
    return item


def cards(node):
    """Both card formats in page order. Ad slots are left out: they are not videos this page can play."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "tileRenderer":
                yield tile(v)
            elif k == "lockupViewModel":
                yield lockup(v)
            elif k != "adSlotRenderer":
                yield from cards(v)
    elif isinstance(node, list):
        for v in node:
            yield from cards(v)


def tiles(node, limit=300, known=None):
    out, known = [], set() if known is None else known
    for item in cards(node):
        if item and item["file"] not in known:
            known.add(item["file"])
            out.append(item)
    return out[:limit]


# --- requests ---------------------------------------------------------------
def browse(browse_id, token=None):
    return client().get_browse_items(browse_id=browse_id, client="tv", do_auth=True, page_token=token) or {}


def search(query):
    c = client()
    return c.api_request("tv", "POST", path="search", url=c.V1_API_URL,
                         post_data={"query": query}, do_auth=True, cache=False) or {}


def next_token(reply):
    section = first(reply, "sectionListRenderer") or first(reply, "sectionListContinuation") or {}
    return (first(section.get("continuations"), "nextContinuationData") or {}).get("continuation")


def shelves(reply):
    for shelf in find(reply, "shelfRenderer"):
        videos = [v for v in tiles(shelf.get("content"), 25) if v["filetype"] == "file"]
        header = shelf.get("headerRenderer") or shelf.get("header") or {}
        title = text(first(header, "title")) or text(shelf.get("title"))
        if videos:
            yield title, videos


def videos_of(browse_id):
    return [v for v in tiles(browse(browse_id), 25) if v["filetype"] == "file"]


# --- what the page asks for -------------------------------------------------
def rows(most):
    """Yields (title, items): YouTube's home rows, with Subscriptions second and History last."""
    reply = browse("FEwhat_to_watch")
    home = list(shelves(reply))
    if home:
        yield home[0][0] or "Recommended", home[0][1]
    yield "Subscriptions", videos_of("FEsubscriptions")
    shown, titles = 2, {home[0][0]} if home else set()
    token, pages = next_token(reply), 0
    pending = home[1:]
    while shown < most - 1:
        for title, videos in pending:
            if shown < most - 1 and title and title not in titles:
                titles.add(title)
                shown += 1
                yield title, videos
        if not token or pages >= 2:
            break
        reply, pages = browse("FEwhat_to_watch", token), pages + 1
        pending, token = list(shelves(reply)), next_token(reply)
    yield "Watch again", videos_of("FEhistory")


def pages(path, most=8):
    """Yields a list or search a page at a time, so the first videos show without waiting for the rest."""
    kind, _, value = path[3:].partition(":")
    known = set()
    if kind == "search":
        yield tiles(search(unquote_plus(value)), known=known)
        return
    token = None
    for _ in range(most):
        reply = browse(value, token)
        yield tiles(reply, known=known)
        token = next_token(reply)
        if not token and first(reply, "shelfRenderer") is None:  # plain lists keep it elsewhere
            token = (first(reply, "nextContinuationData") or {}).get("continuation")
        if not token:
            return


def check():
    """Logs what every row returns; draws nothing."""
    for title, found in rows(8):
        xbmc.log("[happyrocku] row '%s': %d videos; first: %s" % (
            title, len(found), {k: found[0][k] for k in ("title", "meta", "length", "percent")} if found else None), xbmc.LOGINFO)
    for path in ("search:coffee+grinder", "browse:FEsubscriptions", "browse:FEchannels", "browse:FEhistory",
                 "browse:VLWL", "browse:VLLL", "browse:FEplaylist_aggregation"):
        found = list(pages("yt:" + path))
        xbmc.log("[happyrocku] %s: %s cards per page, %d folders" % (
            path, [len(p) for p in found], sum(f["filetype"] == "directory" for p in found for f in p)), xbmc.LOGINFO)
    xbmc.log("[happyrocku] check finished", xbmc.LOGINFO)
