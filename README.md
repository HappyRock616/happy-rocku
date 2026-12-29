# Happy RockU

**A modern, side-scrolling poster menu for Kodi video add-ons.**

![Happy RockU on a TV: large artwork on top, rows of films and series below](docs/hero.jpg)

Works in your own skin, with just the arrows, OK and Back. Collects nothing.

## Install

1. Download the zip from [Releases](https://github.com/HappyRock616/happy-rocku/releases).
2. In Kodi 22: **Settings > Add-ons > Install from zip file**.
3. Give a home menu item or favourite this action: `RunScript(script.happyrocku,youtube)`

| Page | Needs this add-on, signed in |
|---|---|
| `youtube` | [YouTube](https://github.com/anxdpanic/plugin.video.youtube) 7.4 or newer |
| `netflix` | [Netflix](https://github.com/CastagnaIT/plugin.video.netflix) |
| `disney` | Disney+ from [SlyGuy](https://www.matthuisman.nz/) |
| `appletv` | Apple TV from [Breezyslasher](https://github.com/Breezyslasher/Kodi-Addons) |
| `jellyfin` | [Jellyfin](https://github.com/jellyfin/jellyfin-kodi) |

[Add another service](docs/add-a-service.md)

## Known limits

- Beta, tested only on CoreELEC 22 with a Kodi 22 release candidate (Amlogic S905W2, 2 GB).
- **Netflix:** signing in needs [this open fix](https://github.com/CastagnaIT/plugin.video.netflix/pull/1803). Limit it to 720p if Kodi freezes when you stop a video.
- **Apple TV:** playback is untested.

The pictures show invented titles. Unofficial: not made or approved by Kodi or any of these services. [GPL-2.0](LICENSE).
