# Personal TV Library

A static GitHub Pages site for the generated TV playback pages.

## Layout

- `index.html`, `index.css`, `index.js`: library home page.
- `videos/*.html`: active generated playback pages.
- `playlists/*.m3u8`: saved 360zy and Liangzi playlists with injected ad blocks removed.
- `videos/archive/`: retired pages, excluded from the home page.
- `assets/player/`: shared native-video setup and responsive styles.
- `validate_site.py`: checks generated pages, links, URLs, and dependencies.
- `tests/player_state_test.js`: checks native-player episode transition states.
- `.github/workflows/static.yml`: deploys the repository as a static Pages site.

## Updating 360zy

Add a show to `shows.json` with its 360zy detail URL and `"source": "zy360"`.
Run `bash scripts/update_videos.sh --show "喜剧之王2026"` or use the
**Update TV videos** workflow with that show name. The update resolves each
episode's HLS media playlist, removes short clear-text ad blocks in a different
media directory, saves the filtered files in `playlists/`, and links the page
to those files. All segment and key URLs are absolute for native Safari and
AirPlay. Unrecognized playlist formats stop the update. The 360zy path skips
the separate site/player validation step after filtering.

For Liangzi, run `bash scripts/update_videos.sh --liangzi-id 28666` for a
one-off title. To include it in configured updates, add
`{"name": "狂飙支队", "id": 28666, "source": "liangzi"}` to `shows.json`
and use `--show "狂飙支队"`. Liangzi playlists use the explicit
`# ppvod-ad-injected v1` marker to remove the enclosed foreign segments.
Normal site/player validation still runs for Liangzi updates.

## TODO

The site currently favors browser-native HLS playback. Episode memory, manual
resume, and manual intro/outro skipping deliberately avoid automatic seeking.
Consider these only after they can be verified not to interfere with native
seeking or fullscreen:

- Provide playback-rate controls and keyboard shortcuts.
- Download the selected M3U8 playlist.
- Add a carefully tested fallback for browsers without native HLS support.
- Optionally skip intro/outro automatically without overriding native seeking.
