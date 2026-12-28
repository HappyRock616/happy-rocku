"""Netflix: makes sure the profile set as the start-up profile in the add-on is the one in use.
The add-on only does that when its own start screen is opened."""
import json

import xbmc
import xbmcgui

ROOT = "plugin://plugin.video.netflix/directory/root/"


def listing(path):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "Files.GetDirectory",
        "params": {"directory": path, "media": "video", "properties": ["plot"]}})))
    return (reply.get("result") or {}).get("files") or []


def setup():
    """Opening a profile's link switches to it; the add-on skips that when it is already in use"""
    chosen = [p["file"] for p in listing(ROOT)
              if "switch_profile_guid=" in p.get("file", "") and "\u25cf" in (p.get("plot") or "")]
    if not chosen:  # no start-up profile set: the one used last stays
        return
    if len(chosen) > 1 or not listing(chosen[0]):
        xbmc.log("[happyrocku] the Netflix start-up profile could not be opened", xbmc.LOGERROR)
        xbmcgui.Dialog().notification("Netflix", "Could not switch to the start-up profile", xbmcgui.NOTIFICATION_WARNING)
