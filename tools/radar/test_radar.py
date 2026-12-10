import tempfile
import unittest
from pathlib import Path

import radar


def mk(root, rel, text):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


class RadarTests(unittest.TestCase):
    def test_classification(self):
        with tempfile.TemporaryDirectory() as r:
            mk(r, "commit/qa/t/same/service.yml", "a")
            mk(r, "commit/prod/t/same/service.yml", "a")
            mk(r, "commit/qa/t/diff/service.yml", "a")
            mk(r, "commit/prod/t/diff/service.yml", "b")
            mk(r, "commit/qa/t/new/service.yml", "a")
            mk(r, "commit/prod/t/old/service.yml", "a")
            mk(r, "commit/qa/t/half/service.yml", "a")
            mk(r, "commit/qa/t/half/properties.yml", "a")
            mk(r, "commit/prod/t/half/service.yml", "a")
            got = {a["api"]: a["status"] for a in radar.build(r)["apis"]}
            self.assertEqual(got, {"same": "synced", "diff": "drifted", "new": "qa-only",
                                   "old": "prod-only", "half": "drifted"})

    def test_render_embeds_data(self):
        with tempfile.TemporaryDirectory() as r:
            mk(r, "commit/qa/t/x/service.yml", "</script>")
            html = radar.render(radar.build(r))
            self.assertIn('"api": "x"', html)
            self.assertNotIn("/*__DATA__*/", html)

    def test_blip_in_unit_square(self):
        for s in ("synced", "drifted", "qa-only", "prod-only"):
            x, y, _ = radar.blip("team", "api", s)
            self.assertTrue(0 <= x <= 1 and 0 <= y <= 1)


if __name__ == "__main__":
    unittest.main()
