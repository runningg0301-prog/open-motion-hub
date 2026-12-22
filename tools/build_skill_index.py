"""Reproduce the portable index from the public, immutable v1 data revision only."""
import gzip
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REV = "cc9432233b44984a527d205ae7be3cc32286c735"


def public(name):
    return subprocess.check_output(["git", "show", f"{REV}:{name}"], cwd=ROOT).decode("utf-8")


def build():
    data = json.loads(public("Data/catalog.js").removeprefix("window.rows="))
    sources = json.loads(public("Sources/sources.json"))
    fields = """id cn en key category rig keywords aliases format fps frames seconds bones pose
        axis scale file sha256 asset url licence attribution package zip_offset zip_size
        raw cut_in cut_out pair partner gaps note""".split()
    records = []
    for row in data:
        a = {k: row[k] for k in fields if k in row}
        assert a["key"] not in ("LOCAL", "Mixamo") and a["file"].startswith("Clips/")
        if a["format"] == "glb":
            a["attribution"] = sources[a["key"]]["credit"]
        if a["key"] == "CMU":
            a.update(scale=0.056, attribution="Carnegie Mellon University Graphics Lab Motion Capture Database, NSF EIA-0196217. BVH conversion by Bruce Hahne / cgspeed.")
        records.append(a)
    assert len(records) == 11273 and sum("package" in a for a in records) == 8940
    content = json.dumps({"revision": REV, "rows": records}, ensure_ascii=False, separators=(",", ":"))
    dest = ROOT / "skills/motion-hub/assets/index.json.gz"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(gzip.compress(content.encode("utf-8"), compresslevel=6, mtime=0))
    print(len(records), dest.stat().st_size)


if __name__ == "__main__":
    build()
