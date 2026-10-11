#!/usr/bin/env python3
"""Update configured TV pages using the sibling tv2html checkout."""

import json
import os
import subprocess
import argparse
import tempfile
from pathlib import Path

from hls_playlists import prepare_page, same_episode_media


SITE_DIR = Path(__file__).resolve().parents[1]
TV2HTML_DIR = Path(os.environ.get("TV2HTML_DIR", SITE_DIR.parent / "tv2html"))
CONFIG_PATH = SITE_DIR / "shows.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--show", help="Only update the configured show with this name")
    selection.add_argument("--liangzi-id", help="Add or update one Liangzi video by API ID")
    args = parser.parse_args()

    shows = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if not isinstance(shows, list) or not shows:
        raise ValueError("shows.json must contain at least one show")

    if args.liangzi_id:
        shows = [{"name": f"Liangzi {args.liangzi_id}", "id": args.liangzi_id, "source": "liangzi"}]
    elif args.show:
        shows = [show for show in shows if show.get("name") == args.show]
        if not shows:
            raise ValueError(f"Show not found in shows.json: {args.show}")

    export_path = SITE_DIR / "videos"
    export_path.mkdir(parents=True, exist_ok=True)

    rebuild_index = False
    for show in shows:
        name = show["name"]
        source = show.get("source")
        if source == "liangzi" and "id" in show:
            video_id = str(show["id"])
            if not video_id.isdigit():
                raise ValueError(f"Invalid Liangzi video ID: {video_id}")
            # The Liangzi adapter extracts this ID and fetches the API record.
            url = f"https://lzizy.net/{video_id}.html"
        else:
            url = show["url"]
        print(f"Updating {name}: {url}")
        env = os.environ.copy()
        if source in {"zy360", "liangzi"}:
            with tempfile.TemporaryDirectory(prefix=f"{source}-") as temporary:
                env["TV2HTML_EXPORT_PATH"] = temporary
                subprocess.run(
                    ["python3", str(TV2HTML_DIR / "tv2html.py"), url],
                    cwd=TV2HTML_DIR, env=env, check=True,
                )
                pages = list(Path(temporary).glob("*.html"))
                if len(pages) != 1:
                    raise ValueError(f"Expected one generated {source} page, found {len(pages)}")
                page = pages[0]
                destination = export_path / page.name
                existing = destination.read_text(encoding="utf-8") if destination.exists() else None
                rebuild_index |= existing is None
                video_id = page.stem.rsplit(" ", 1)[-1]
                filtered_html, playlists = prepare_page(
                    page.read_text(encoding="utf-8"), existing, video_id, source,
                )
                playlist_dir = SITE_DIR / "playlists"
                playlist_dir.mkdir(exist_ok=True)
                for filename, content in playlists.items():
                    target = playlist_dir / filename
                    if not target.exists() or not same_episode_media(target.read_text(encoding="utf-8"), content):
                        target.write_text(content, encoding="utf-8")
                if existing != filtered_html:
                    destination.write_text(filtered_html, encoding="utf-8")
        else:
            rebuild_index = True
            env["TV2HTML_EXPORT_PATH"] = str(export_path)
            subprocess.run(
                ["python3", str(TV2HTML_DIR / "tv2html.py"), url],
                cwd=TV2HTML_DIR, env=env, check=True,
            )

    if rebuild_index:
        subprocess.run(["python3", str(SITE_DIR / "index.py")], cwd=SITE_DIR, check=True)


if __name__ == "__main__":
    main()
