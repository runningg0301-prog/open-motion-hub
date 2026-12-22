"""Exercise the portable skill without requiring network access or Blender."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import struct
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "skills/motion-hub/scripts/motion.py"))


class SkillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = M["read_index"]()
        cls.rows = cls.data["rows"]
        cls.ids = {a["id"]: a for a in cls.rows}

    def test_public_index_and_ranges(self):
        self.assertEqual(len(self.ids), 11273)
        packages = json.loads((ROOT / "catalogs/packs.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(len(p["members"]) for p in packages.values()), 8940)
        for a in self.rows:
            self.assertNotIn(a["key"], ("Mixamo", "LOCAL"))
            self.assertNotIn("..", Path(a["file"]).parts)
            self.assertTrue(a["file"].startswith("Clips/"))
            if a.get("package"):
                pack = packages[a["package"]]
                self.assertEqual([a["zip_offset"], a["zip_size"]], pack["members"][a["id"]])
                self.assertLess(a["zip_offset"] + a["zip_size"], pack["size"])
            if a.get("partner"):
                other = self.ids[a["partner"]]
                self.assertEqual((other["partner"], other["pair"], other["frames"]),
                                 (a["id"], a["pair"], a["frames"]))

    def test_search_and_alias(self):
        search = M["matches"]
        self.assertEqual(search(self.rows, "走路")[0]["id"], "Q046")
        self.assertEqual(search(self.rows, "拾取箱子", source="accad")[0]["id"], "A-599b93708b")
        self.assertEqual(search(self.rows, "CMU-14_36")[0]["id"], "CMU-14_31")
        self.assertEqual(len(search(self.rows, "HH01_001", pair=True)), 1)
        self.assertFalse(search(self.rows, "Q001"))
        self.assertTrue(search(self.rows, "Q001", poses=True))
        self.assertFalse(search(self.rows, "unknown_not_an_action_8943849"))
        self.assertFalse(search(self.rows, "Q046", maximum=.25))

    def test_range_and_whole_zip(self):
        stream = io.BytesIO()
        raw = b"motion data" * 50
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("clip.bvh", raw)
            size = z.getinfo("clip.bvh").compress_size
        data = stream.getvalue()
        start = 30 + sum(struct.unpack("<HH", data[26:30]))
        a = dict(zip_offset=start, zip_size=size)
        for payload in (data, data[start:start+size]):
            self.assertEqual(M["extract"](payload, a), raw)

    def test_cached_and_corrupt_clip(self):
        a = self.ids["Q046"]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with patch("subprocess.run", side_effect=AssertionError("unexpected download")):
                item = M["fetch"](a, self.data["revision"], folder)
                path = folder / item["file"]
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), a["sha256"])
                path.write_bytes(b"corrupt")
                with self.assertRaises(ValueError):
                    M["fetch"](a, self.data["revision"], folder)
                self.assertEqual(path.read_bytes(), b"corrupt")


if __name__ == "__main__":
    unittest.main()
