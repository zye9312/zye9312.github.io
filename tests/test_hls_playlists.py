import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from hls_playlists import (
    filter_liangzi_media_playlist,
    filter_zy360_media_playlist,
    media_playlist,
    prepare_page,
    same_episode_media,
)


MEDIA_URL = "https://vod.example/episode/hls/index.m3u8"
MEDIA = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-KEY:METHOD=AES-128,URI="/episode/hls/key.key"
#EXTINF:3.5,
one.ts
#EXT-X-DISCONTINUITY
#EXT-X-KEY:METHOD=NONE
#EXTINF:4,
https://vod.360zyx.vip/ads/a.ts
#EXTINF:4,
/ads/b.ts
#EXT-X-DISCONTINUITY
#EXT-X-KEY:METHOD=AES-128,URI="key.key"
#EXTINF:3,
two.ts
#EXT-X-DISCONTINUITY
#EXT-X-KEY:METHOD=NONE
#EXTINF:4,
/ads/a.ts
#EXT-X-ENDLIST
"""


class Zy360PlaylistTest(unittest.TestCase):
    def test_removes_internal_and_terminal_ads_and_resolves_urls(self):
        filtered, count = filter_zy360_media_playlist(MEDIA, MEDIA_URL)
        self.assertEqual(count, 2)
        self.assertNotIn("360zyx", filtered)
        self.assertNotIn("/ads/", filtered)
        self.assertNotIn("METHOD=NONE", filtered)
        self.assertIn("https://vod.example/episode/hls/one.ts", filtered)
        self.assertIn("https://vod.example/episode/hls/two.ts", filtered)
        self.assertIn('URI="https://vod.example/episode/hls/key.key"', filtered)
        self.assertEqual(filtered.count("#EXT-X-DISCONTINUITY"), 1)
        self.assertTrue(filtered.endswith("#EXT-X-ENDLIST\n"))

    def test_rejects_unknown_foreign_media_segment(self):
        unknown = MEDIA.replace("two.ts", "https://vod.360zyx.vip/ads/hidden.ts")
        with self.assertRaisesRegex(ValueError, "foreign media segment"):
            filter_zy360_media_playlist(unknown, MEDIA_URL)

    def test_resolves_master_playlist(self):
        master = "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\n/hls/index.m3u8\n"
        fetched = []

        def fetch(url):
            fetched.append(url)
            return master if len(fetched) == 1 else MEDIA

        url, content = media_playlist("https://vod.example/index.m3u8", fetch)
        self.assertEqual(url, "https://vod.example/hls/index.m3u8")
        self.assertEqual(content, MEDIA)

    def test_reuses_existing_playlist_name(self):
        original = f'var sources = [{{"src":"{MEDIA_URL}","title":"Show Ep 1"}}];'
        existing = 'var sources = [{"src":"../playlists/existing-ep01.m3u8","title":"Show Ep 1"}];'
        html, playlists = prepare_page(original, existing, "123", "zy360", lambda _: MEDIA)
        self.assertIn("../playlists/existing-ep01.m3u8", html)
        self.assertEqual(set(playlists), {"existing-ep01.m3u8"})

    def test_ignores_only_redundant_ad_boundaries(self):
        original = "#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI=\"key\"\n#EXTINF:2,\none.ts\n#EXT-X-DISCONTINUITY\n#EXT-X-KEY:METHOD=AES-128,URI=\"key\"\n#EXTINF:2,\ntwo.ts\n#EXT-X-ENDLIST\n"
        shifted = original.replace("#EXT-X-DISCONTINUITY\n#EXT-X-KEY:METHOD=AES-128,URI=\"key\"\n", "")
        changed = shifted.replace("two.ts", "replacement.ts")
        self.assertTrue(same_episode_media(original, shifted))
        self.assertFalse(same_episode_media(original, changed))


LIANGZI_URL = "https://vip1.lz-cdn5.com/20220728/38278_277b42c4/1200k/hls/mixed.m3u8"
LIANGZI_MEDIA = """#EXTM3U
#EXT-X-TARGETDURATION:8
#EXT-X-MEDIA-SEQUENCE:0
#EXTINF:4.4,
d3881e82364000000.ts
# ppvod-ad-injected v1
#EXT-X-DISCONTINUITY
#EXTINF:4,
/20261003/84_9109598f/2000k/hls/751808405d7000000.ts
#EXTINF:1.76,
/20261003/84_9109598f/2000k/hls/751808405d7000001.ts
#EXT-X-DISCONTINUITY
#EXTINF:3.92,
d3881e82364000001.ts
#EXT-X-ENDLIST
"""


class LiangziPlaylistTest(unittest.TestCase):
    def test_removes_explicitly_marked_ad_and_resolves_episode_uris(self):
        filtered, count = filter_liangzi_media_playlist(LIANGZI_MEDIA, LIANGZI_URL)
        self.assertEqual(count, 1)
        self.assertNotIn("ppvod-ad-injected", filtered)
        self.assertNotIn("20261003", filtered)
        self.assertIn("https://vip1.lz-cdn5.com/20220728/38278_277b42c4/1200k/hls/d3881e82364000000.ts", filtered)
        self.assertIn("https://vip1.lz-cdn5.com/20220728/38278_277b42c4/1200k/hls/d3881e82364000001.ts", filtered)
        self.assertEqual(filtered.count("#EXT-X-DISCONTINUITY"), 1)

    def test_rejects_unmarked_foreign_segment(self):
        unknown = LIANGZI_MEDIA.replace("d3881e82364000001.ts", "/20261003/84_9109598f/2000k/hls/hidden.ts")
        with self.assertRaisesRegex(ValueError, "Unmarked foreign media segment"):
            filter_liangzi_media_playlist(unknown, LIANGZI_URL)

    def test_rejects_malformed_marker(self):
        malformed = LIANGZI_MEDIA.replace("# ppvod-ad-injected v1\n#EXT-X-DISCONTINUITY", "# ppvod-ad-injected v1")
        with self.assertRaisesRegex(ValueError, "Malformed Liangzi ad marker"):
            filter_liangzi_media_playlist(malformed, LIANGZI_URL)

    def test_prepare_page_uses_liangzi_name(self):
        original = f'var sources = [{{"src":"{LIANGZI_URL}","title":"Show Ep 1"}}];'
        html, playlists = prepare_page(original, None, "28666", "liangzi", lambda _: LIANGZI_MEDIA)
        self.assertIn("../playlists/liangzi-28666-ep01.m3u8", html)
        self.assertEqual(set(playlists), {"liangzi-28666-ep01.m3u8"})


if __name__ == "__main__":
    unittest.main()
