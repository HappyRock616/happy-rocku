# Add another service

Each page is an entry in [`script.happyrocku/services.json`](../script.happyrocku/services.json). A small one:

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

To build the install file yourself (Python 3 with Pillow): `python build.py zip`
