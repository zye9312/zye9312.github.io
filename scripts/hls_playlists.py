"""Save 360zy and Liangzi episodes as local, ad-filtered HLS playlists."""

import json
import re
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen


SOURCES = re.compile(r"(var\s+sources\s*=\s*)(\[.*?\])(\s*;)", re.DOTALL)
KEY_URI = re.compile(r'(URI=")([^"]+)(")')


def fetch_playlist(url: str) -> str:
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=25) as response:
        return response.read().decode("utf-8-sig")


def media_playlist(url: str, fetch=fetch_playlist) -> tuple[str, str]:
    for _ in range(3):
        content = fetch(url)
        lines = [line.strip() for line in content.splitlines() if line.strip()]
        if not lines or lines[0] != "#EXTM3U":
            raise ValueError(f"Invalid HLS playlist: {url}")
        variants = [i for i, line in enumerate(lines) if line.startswith("#EXT-X-STREAM-INF:")]
        if not variants:
            return url, content
        if len(variants) != 1 or variants[0] + 1 >= len(lines):
            raise ValueError(f"Unsupported master playlist: {url}")
        url = urljoin(url, lines[variants[0] + 1])
    raise ValueError(f"Too many nested playlists: {url}")


def filter_zy360_media_playlist(content: str, url: str) -> tuple[str, int]:
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if not lines or lines[0] != "#EXTM3U" or lines[-1] != "#EXT-X-ENDLIST":
        raise ValueError(f"Expected a complete VOD media playlist: {url}")
    if any(line.startswith("#EXT-X-STREAM-INF") for line in lines):
        raise ValueError(f"Expected a media playlist: {url}")
    if any(line.startswith("#EXTINF:") and (i + 1 >= len(lines) or lines[i + 1].startswith("#"))
           for i, line in enumerate(lines)):
        raise ValueError(f"Media segment is missing a URI: {url}")

    segments = [line for i, line in enumerate(lines) if i and lines[i - 1].startswith("#EXTINF:")]
    if not segments:
        raise ValueError(f"No media segments: {url}")
    # The first segment establishes the episode's media directory. 360zy's
    # injected clear-text blocks use a different directory from its AES video.
    episode_dir = urljoin(url, segments[0]).rsplit("/", 1)[0] + "/"
    result = []
    removed = 0
    i = 0
    while i < len(lines):
        if (lines[i] == "#EXT-X-DISCONTINUITY" and i + 1 < len(lines)
                and lines[i + 1] == "#EXT-X-KEY:METHOD=NONE"):
            end = i + 2
            ad_uris = []
            duration = 0.0
            while end < len(lines) and lines[end].startswith("#EXTINF:"):
                if end + 1 >= len(lines) or lines[end + 1].startswith("#"):
                    raise ValueError(f"Malformed ad block: {url}")
                duration += float(lines[end].split(":", 1)[1].split(",", 1)[0])
                ad_uris.append(urljoin(url, lines[end + 1]))
                end += 2
            if (not ad_uris or len(ad_uris) > 12 or duration > 90
                    or end >= len(lines)
                    or lines[end] not in {"#EXT-X-DISCONTINUITY", "#EXT-X-ENDLIST"}
                    or any(uri.startswith(episode_dir) for uri in ad_uris)):
                raise ValueError(f"Unrecognized clear-text block: {url}")
            removed += 1
            i = end
            continue
        line = lines[i]
        if line == "#EXT-X-KEY:METHOD=NONE":
            raise ValueError(f"Unexpected clear-text segment: {url}")
        if line.startswith("#EXT-X-KEY:"):
            line = KEY_URI.sub(lambda match: match[1] + urljoin(url, match[2]) + match[3], line)
        elif not line.startswith("#"):
            if i == 0 or not lines[i - 1].startswith("#EXTINF:"):
                raise ValueError(f"Unexpected URI in media playlist: {url}")
            line = urljoin(url, line)
            if not line.startswith(episode_dir):
                raise ValueError(f"Unrecognized foreign media segment: {line}")
        result.append(line)
        i += 1
    return "\n".join(result) + "\n", removed


def filter_liangzi_media_playlist(content: str, url: str) -> tuple[str, int]:
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if not lines or lines[0] != "#EXTM3U" or lines[-1] != "#EXT-X-ENDLIST":
        raise ValueError(f"Expected a complete VOD media playlist: {url}")
    if any(line.startswith("#EXT-X-STREAM-INF") for line in lines):
        raise ValueError(f"Expected a media playlist: {url}")
    segments = [line for i, line in enumerate(lines) if i and lines[i - 1].startswith("#EXTINF:")]
    if not segments:
        raise ValueError(f"No media segments: {url}")
    episode_dir = urljoin(url, segments[0]).rsplit("/", 1)[0] + "/"

    result = []
    removed = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        if line == "# ppvod-ad-injected v1":
            if i + 1 >= len(lines) or lines[i + 1] != "#EXT-X-DISCONTINUITY":
                raise ValueError(f"Malformed Liangzi ad marker: {url}")
            end = i + 2
            ad_uris = []
            duration = 0.0
            while end < len(lines) and lines[end].startswith("#EXTINF:"):
                if end + 1 >= len(lines) or lines[end + 1].startswith("#"):
                    raise ValueError(f"Malformed Liangzi ad block: {url}")
                duration += float(lines[end].split(":", 1)[1].split(",", 1)[0])
                ad_uris.append(urljoin(url, lines[end + 1]))
                end += 2
            if (not ad_uris or len(ad_uris) > 24 or duration > 120
                    or end >= len(lines)
                    or lines[end] not in {"#EXT-X-DISCONTINUITY", "#EXT-X-ENDLIST"}
                    or any(uri.startswith(episode_dir) for uri in ad_uris)):
                raise ValueError(f"Unrecognized Liangzi ad block: {url}")
            removed += 1
            i = end
            continue
        if line.startswith("#EXTINF:") and (i + 1 >= len(lines) or lines[i + 1].startswith("#")):
            raise ValueError(f"Media segment is missing a URI: {url}")
        if line.startswith("#EXT-X-KEY:"):
            line = KEY_URI.sub(lambda match: match[1] + urljoin(url, match[2]) + match[3], line)
        elif not line.startswith("#"):
            if i == 0 or not lines[i - 1].startswith("#EXTINF:"):
                raise ValueError(f"Unexpected URI in media playlist: {url}")
            line = urljoin(url, line)
            if not line.startswith(episode_dir):
                raise ValueError(f"Unmarked foreign media segment: {line}")
        result.append(line)
        i += 1
    return "\n".join(result) + "\n", removed


def same_episode_media(old: str, new: str) -> bool:
    """Ignore shifting ad boundaries when the actual episode media is unchanged."""
    def essential_lines(content):
        output = []
        current_key = None
        for line in content.splitlines():
            if line == "#EXT-X-DISCONTINUITY":
                continue
            if line.startswith("#EXT-X-KEY:"):
                if line != current_key:
                    output.append(line)
                    current_key = line
            else:
                output.append(line)
        return output

    return essential_lines(old) == essential_lines(new)


def _sources(html: str) -> tuple[re.Match, list[dict]]:
    match = SOURCES.search(html)
    if not match:
        raise ValueError("Generated page has no episode sources")
    return match, json.loads(match[2])


def prepare_page(generated_html: str, existing_html: str | None, video_id: str,
                 source_name: str, fetch=fetch_playlist) -> tuple[str, dict[str, str]]:
    filters = {
        "zy360": filter_zy360_media_playlist,
        "liangzi": filter_liangzi_media_playlist,
    }
    filter_playlist = filters[source_name]
    match, sources = _sources(generated_html)
    old_sources = _sources(existing_html)[1] if existing_html else []
    old_paths = {item["title"]: item["src"] for item in old_sources}
    playlists = {}
    for index, source in enumerate(sources, 1):
        old_path = old_paths.get(source["title"], "")
        if re.fullmatch(r"\.\./playlists/[A-Za-z0-9_-]+\.m3u8", old_path):
            filename = Path(old_path).name
        else:
            filename = f"{source_name}-{video_id}-ep{index:02d}.m3u8"
        url, content = media_playlist(source["src"], fetch)
        filtered, removed = filter_playlist(content, url)
        playlists[filename] = filtered
        source["src"] = f"../playlists/{filename}"
        print(f"{source_name} episode {index}: removed {removed} ad block(s)")
    encoded = ",\n".join("            " + json.dumps(item, ensure_ascii=False) for item in sources)
    html = generated_html[:match.start(2)] + "[\n" + encoded + "\n        ]" + generated_html[match.end(2):]
    html = html.rstrip("\n") + "\n"
    return html, playlists
