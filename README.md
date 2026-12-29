# Happy RockU

**A modern, side-scrolling poster menu for Kodi.**

![Happy RockU on a TV: large artwork on top, rows of films and series below](docs/hero.jpg)

Most Kodi video add-ons open as a list of text. Happy RockU opens them as a modern, side-scrolling poster menu instead, with large artwork, a side menu and search. The add-on you already use still does the signing in, the listings and the playback.

Pages are included for **YouTube, Netflix, Disney+ (with Hulu), Apple TV and Jellyfin**. Any other video add-on can be added by describing it in one JSON file.

*The films and series in these pictures are invented.*

## What it does

![Four screens: scrolling rows, the side menu, a poster grid and an episode list](docs/tour.jpg)

- **Rows and artwork.** The picture, title and description follow the highlighted card.
- **Side menu.** Search, home, lists, films and series, set per service.
- **Resume.** Continues where you stopped, also for add-ons that do not tell Kodi.
- **Opens quickly.** The last rows show at once while new ones load.
- **Gentle on services.** For most services, stored rows are reused for 45 minutes and lists are requested one at a time.
- **Made for a remote.** Arrows, OK and Back are all it needs.
- **No tracking.** It collects nothing. Stored rows and watch positions stay on your device.

## Works with your skin

![The same page in four different Kodi skins](docs/skins.jpg)

The page brings its own layout and icons, and picks matching text styles from the skin in use. Tested with Estuary, Arctic Zephyr Martian, Embuary, AppTV and FTV.

## Install

You need Kodi 22, and the add-on for each service you want, installed and signed in:

| Page | Add-on it uses |
|---|---|
| `youtube` | [plugin.video.youtube](https://github.com/anxdpanic/plugin.video.youtube) 7.4 or newer |
| `netflix` | [plugin.video.netflix](https://github.com/CastagnaIT/plugin.video.netflix) |
| `disney` | `slyguy.disney.plus` from the [SlyGuy repository](https://www.matthuisman.nz/) |
| `appletv` | `plugin.video.appletv` from [Breezyslasher's add-ons](https://github.com/Breezyslasher/Kodi-Addons) |
| `jellyfin` | [plugin.video.jellyfin](https://github.com/jellyfin/jellyfin-kodi) |

1. Download `script.happyrocku-0.7.0.zip` from [Releases](https://github.com/HappyRock616/happy-rocku/releases) and copy it to the Kodi device.
2. In Kodi: **Settings > Add-ons > Install from zip file**. Kodi asks you to allow unknown sources first.

To make the file yourself (Python 3 with Pillow):

```
pip install pillow
python build.py zip
```

## Open a page

Give a home menu item, favourite or remote button this action:

```
RunScript(script.happyrocku,youtube)
```

Use `netflix`, `disney`, `appletv` or `jellyfin` for the others. How to add a menu item differs per skin; look for "customize home menu" or "add shortcut" in its settings.

## Add another service

Each page is an entry in [`script.happyrocku/services.json`](script.happyrocku/services.json). A small one:

```json
"example": {
  "name": "Example",
  "addon": "plugin.video.example",
  "accent": "FF2DD4BF",
  "shape": "poster",
  "search": "plugin://plugin.video.example/?search={q}",
  "sections": [
    {"title": "Search", "icon": "search", "path": "search"},
    {"title": "Home", "icon": "home", "path": "home"},
    {"title": "Films", "icon": "movies", "path": "plugin://plugin.video.example/?list=films"}
  ],
  "rows": [
    {"title": "Continue watching", "path": "plugin://plugin.video.example/?list=continue", "shape": "landscape", "live": true},
    {"folder": "plugin://plugin.video.example/?list=home"}
  ]
}
```

| Key | Meaning |
|---|---|
| `shape` | `poster` or `landscape` cards; a row can have its own |
| `rows` | `title` and `path` for one row, or `folder` to turn every subfolder into a row |
| `live` | Refresh this row each time the page opens |
| `sections` | Side menu lines. Add `"rows": true` to open one as a page of rows, or `run` to run a Kodi command |
| `search` | `{q}` is replaced by the text. Without it, the add-on asks for the text itself |
| `rows_folders` | Folders whose address matches this pattern open as a page of rows |
| `first`, `skip` | Row names to put on top, and a pattern of names to leave out |
| `own_positions` | Keep watch positions on the device, for add-ons that do not report them |
| `smaller_art` | Text to replace in picture addresses, to request smaller pictures |
| `menu` | `false` hides the "Full menu" button that opens the add-on's own list |

Icon names are the `icon_*.png` files in the `media` folder. Icons and the layout are generated: change `build.py`, not `page.xml`.

## Good to know

- **Early version.** Tested on one type of device: an Amlogic S905W2 box with 2 GB of memory, CoreELEC 22 and a release candidate of Kodi 22.
- **Netflix.** When this was written (December 2026), signing in needed the changes from [pull request 1803](https://github.com/CastagnaIT/plugin.video.netflix/pull/1803) to the Netflix add-on. On the test device, stopping a 1080p Netflix video could freeze Kodi; limiting the add-on to 720p avoided that.
- **Apple TV.** Browsing works. Playback has not been tested.
- **YouTube.** This page reads YouTube's TV pages through the YouTube add-on's own code, so a change in either can break it.
- **Something missing?** Open the service's own add-on first. If it is empty there too, the problem is not in Happy RockU. Lines marked `[happyrocku]` in Kodi's log help with the rest.

## Credits and licence

Built on the work of the people behind Kodi, the add-ons listed above and InputStream Adaptive. None of their code is included here; the YouTube page loads the installed YouTube add-on's code while it runs.

Licensed under the [GNU General Public License, version 2](LICENSE) (GPL-2.0-only).

This is an unofficial project. It is not made, approved or supported by Kodi, YouTube, Netflix, Disney, Hulu, Apple or Jellyfin. Those names belong to their owners. You need your own accounts and subscriptions; nothing here gets around them.
