"""Portable Motion Hub client. Python 3.10+, no pip dependencies."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import zlib

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
RELEASE = "https://github.com/runningg0301-prog/open-motion-hub/releases/download/v1.0.0/"
RAW = "https://raw.githubusercontent.com/runningg0301-prog/open-motion-hub/"
MAX_BYTES = 256 * 1024 * 1024


def read_index():
    with gzip.open(HERE.parent / "assets/index.json.gz", "rt", encoding="utf-8") as src:
        return json.load(src)


def words(s):
    return re.sub(r"[_·/\s]+", " ", s.casefold()).strip()


def matches(rows, query, *, source="", fmt="", pair=False, poses=False, minimum=0, maximum=None):
    text = query.strip().casefold()
    if not text:
        raise ValueError("请提供动作关键词或编号")
    q = words(text)
    q = re.sub("捡起东西|捡东西|拿东西|捡起", " 拾取 ", q)
    q = re.sub("拿箱子|抱箱子|抱着箱子|搬着箱子", " 箱 ", q)
    tokens = re.sub("弯腰|走路|起身|跳跃|说话|跑步|向前|向后|转身|挥手", r" \g<0> ", q).split()
    if not tokens:
        raise ValueError("请提供有效关键词")
    result = []
    for a in rows:
        if source and a["key"].casefold() != source.casefold():
            continue
        if fmt and a["format"] != fmt or pair and not a.get("partner"):
            continue
        if a["pose"] and not poses:
            continue
        if a["seconds"] < minimum or maximum is not None and a["seconds"] > maximum:
            continue
        aliases = [a["id"], *a.get("aliases", [])]
        direct = text in (s.casefold() for s in aliases)
        title = words(a["cn"])
        english = words(a["en"])
        if direct:
            return [a]
        corpus = " ".join((title, english, words(" ".join(aliases)), words(a["keywords"]),
                           words(a["rig"]), words(a["category"]), a["key"].casefold(), a["format"]))
        natural_walk = text in ("走路", "行走", "步行", "walk", "walking", "natural walk") and a["id"] == "Q046"
        if not natural_walk and not all(t in corpus for t in tokens):
            continue
        rank = (-1 if natural_walk else 0 if text == a.get("pair", "").casefold() or words(text) in (title, english)
                else 1 if q.strip() in title or q.strip() in english
                else 2 if all(t in title for t in tokens) else 3)
        result.append(((rank, a["seconds"] < .25, bool(a.get("gaps"))), a))
    seen = set()
    out = []
    for _, a in sorted(result, key=lambda x: x[0]):
        k = a["pair"] if pair else a["id"]
        if k not in seen:
            out.append(a)
            seen.add(k)
    return out


def download(url, byte_range=None):
    if not url.startswith((RELEASE, RAW, "https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/")):
        raise ValueError("未知下载来源")
    cmd = ["curl", "-q", "-fsSL", "--proto", "=https", "--connect-timeout", "20",
           "--max-time", "300", "--retry", "2", "--max-filesize", str(MAX_BYTES)]
    if byte_range:
        start, size = byte_range
        cmd += ["--range", f"{start}-{start + size - 1}"]
    proc = subprocess.run(cmd + [url], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[-300:])
    return proc.stdout


def extract(data, a):
    start, size = a["zip_offset"], a["zip_size"]
    # A server may ignore Range and return the entire archive.
    if len(data) != size:
        data = data[start:start + size]
    stream = zlib.decompressobj(-15)
    b = stream.decompress(data, MAX_BYTES)
    if len(data) != size or not stream.eof or stream.unused_data:
        raise ValueError("分包成员不完整")
    return b


def acquire(a, revision):
    local = REPO / a["file"]
    if (REPO / "motion_hub/catalog.py").is_file() and local.is_file():
        return local.read_bytes()
    if a.get("package"):
        url = RELEASE + a["package"]
        return extract(download(url, (a["zip_offset"], a["zip_size"])), a)
    if a["format"] == "glb":
        return download(RAW + revision + "/" + urllib.parse.quote(a["file"]))
    return download(a["raw"])


def save_new(path, data):
    # Never replace another project, even if two agents chose the same name.
    with path.open("xb") as f:
        f.write(data)


def fetch(a, revision, folder):
    name = a["id"] + "." + a["format"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+\.(bvh|fbx|glb)", name):
        raise ValueError("非法动作编号")
    dest = folder / name
    cached = dest.exists()
    raw = dest.read_bytes() if cached else acquire(a, revision)
    if hashlib.sha256(raw).hexdigest() != a["sha256"]:
        raise ValueError(f"{name} SHA-256 不匹配，未覆盖或导入文件")
    if not cached:
        save_new(dest, raw)
    item = {k: v for k, v in a.items() if k not in ("keywords", "aliases", "zip_size", "zip_offset", "raw")}
    item["file"] = name
    return item


def blender_path(explicit):
    if explicit or os.environ.get("BLENDER_PATH"):
        locations = [explicit or os.environ["BLENDER_PATH"]]
    else:
        locations = [shutil.which("blender"), "/Applications/Blender.app/Contents/MacOS/Blender"]
        if os.name == "nt":
            base = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
            locations += sorted(base.glob("Blender */blender.exe"), reverse=True)
    for loc in locations:
        if loc and Path(loc).is_file():
            return str(Path(loc).resolve())
    raise FileNotFoundError("找不到 Blender，请用 --blender 指定可执行文件。已下载的动作仍可使用。")


def run_blender(args, manifest, output):
    exe = blender_path(args.blender)
    with tempfile.TemporaryDirectory(prefix="motion-hub-") as tmp:
        report = Path(tmp) / "result.json"
        cmd = [exe, "--background", "--factory-startup", "--disable-autoexec",
               "--python-exit-code", "1", "--python", str(HERE / "blender_import.py"),
               "--", str(manifest), str(output), str(report)]
        if args.project:
            cmd.append(str(args.project.resolve()))
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if proc.returncode or not report.exists():
            raise RuntimeError(proc.stdout.decode(errors="replace")[-1800:] or "Blender 未生成报告")
        return json.loads(report.read_text(encoding="utf-8"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["search", "fetch", "import"])
    p.add_argument("query", help="中文、英文、动作 ID 或配对场次")
    p.add_argument("--source", default="")
    p.add_argument("--format", choices=("bvh", "fbx", "glb"), default=None)
    p.add_argument("--pair", action="store_true", help="仅完整双人配对，同时取用两条")
    p.add_argument("--poses", action="store_true")
    p.add_argument("--min-seconds", type=float, default=0)
    p.add_argument("--max-seconds", type=float)
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--dir", type=Path, default=Path("motion-hub-files"))
    p.add_argument("--out", type=Path, help="生成的新 .blend 路径")
    p.add_argument("--project", type=Path, help="可选的源 .blend，仅在副本里导入")
    p.add_argument("--blender")
    args = p.parse_args()
    if args.mode != "import" and (args.out or args.project or args.blender):
        p.error("--out, --project and --blender require import")
    data = read_index()
    rows = data["rows"]
    hits = matches(rows, args.query, source=args.source, fmt=args.format, pair=args.pair,
                   poses=args.poses, minimum=args.min_seconds, maximum=args.max_seconds)
    if args.mode == "search":
        keys = "id cn en key format seconds pose licence rig pair partner cut_in cut_out note package".split()
        return {"count": len(hits), "results": [{k: a[k] for k in keys if k in a and a[k] != ""}
                                                for a in hits[:max(1, min(args.limit, 100))]]}
    if not hits:
        raise ValueError("没有匹配项，请先用 search 调整关键词或筛选条件")
    chosen = [hits[0]]
    if args.pair:
        partner = next(a for a in rows if a["id"] == hits[0]["partner"])
        if partner.get("partner") != hits[0]["id"] or partner.get("pair") != hits[0]["pair"]:
            raise ValueError("配对不一致")
        chosen.append(partner)
    stem = hits[0]["pair"] if args.pair else hits[0]["id"]
    folder = args.dir.resolve()
    output = (args.out or Path(stem + ".blend")).absolute()
    if args.mode == "import":
        if output.suffix.lower() != ".blend" or output.exists() or output.is_symlink():
            raise ValueError("输出必须是尚不存在的 .blend 文件")
        if args.project and (not args.project.is_file() or args.project.suffix.lower() != ".blend"):
            raise ValueError("输入工程不存在或不是 .blend 文件")
        output.parent.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    items = [fetch(a, data["revision"], folder) for a in chosen]
    manifest = folder / (stem + ".motion.json")
    payload = json.dumps({"version": 1, "clips": items}, ensure_ascii=False, indent=2).encode()
    if manifest.exists():
        if manifest.read_bytes() != payload:
            raise ValueError(f"另有同名清单，请使用新的 --dir 目录，已保留 {manifest}")
    else:
        save_new(manifest, payload)
    result = {"manifest": str(manifest), "files": [str(folder / a["file"]) for a in items],
              "ids": [a["id"] for a in items], "sha256_verified": True}
    if args.mode == "import":
        result.update(run_blender(args, manifest, output))
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, zlib.error, subprocess.SubprocessError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
