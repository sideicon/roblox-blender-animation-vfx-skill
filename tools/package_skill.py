"""Build both install ZIPs from a Git tree or explicitly allowlisted working files."""

import argparse
import hashlib
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "roblox-blender"


# A new local file, even a tracked one, must never silently enter an installer.
COMMON = (
    "SKILL.md",
    "README.md",
    "LICENSE",
    "requirements.txt",
    "assets/Player.luau",
    "assets/Preview.client.luau",
    "assets/studio-use.md",
    "assets/template.json",
    "assets/replay.html",
    "assets/orbit.js",
    "assets/rigs/comparison.png",
    *(
        f"assets/rigs/{rig}.{ext}"
        for rig in ("R6", "R15")
        for ext in ("blend", "glb", "json")
    ),
    *(
        f"references/{name}.md"
        for name in (
            "build",
            "combat",
            "layers",
            "motion",
            "polish",
            "direction",
            "resonance",
            "kinetic",
            "orbit",
            "volley",
            "quality",
            "shadow",
            "showcase",
            "beam",
            "timeline",
        )
    ),
    *(
        f"scripts/{name}.py"
        for name in (
            "accents",
            "armory",
            "audit",
            "beam",
            "blades",
            "board",
            "build",
            "check",
            "combat",
            "combat_fx",
            "contact",
            "detail",
            "effects",
            "energy_sound",
            "exchange",
            "impact",
            "framing",
            "guard",
            "kinetic",
            "kinetic_mesh",
            "landmarks",
            "layers",
            "media",
            "motion",
            "moves",
            "orbit",
            "performance",
            "polish",
            "reel",
            "render",
            "replay",
            "resonance",
            "rigs",
            "scene",
            "secondary",
            "shadow",
            "shapes",
            "sound",
            "studio",
            "technique",
            "trace",
            "volley",
        )
    ),
)
EXTRA = ("agents/openai.yaml",)


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def read_tree(ref):
    tree = (
        git("rev-parse", "--verify", "--end-of-options", ref + "^{tree}")
        .decode()
        .strip()
    )
    files = {}
    for row in git("ls-tree", "-r", "-z", tree).split(b"\0"):
        if not row:
            continue
        info, raw = row.split(b"\t", 1)
        name = raw.decode()
        if name not in COMMON + EXTRA:
            continue
        mode, kind, blob = info.split()
        if (mode, kind) != (b"100644", b"blob"):
            raise ValueError(f"Expected a regular file at {name}")
        files[name] = git("cat-file", "blob", blob.decode())
    missing = set(COMMON + EXTRA) - files.keys()
    if missing:
        raise ValueError(f"Missing required files: {sorted(missing)}")
    return files


def working_files():
    files = {}
    for name in COMMON + EXTRA:
        path = ROOT / name
        if path.resolve(strict=True) != path or not path.is_file() or path.is_symlink():
            raise ValueError(f"Expected a regular file under the skill folder: {name}")
        files[name] = path.read_bytes()
    return files


def package(out, files, claude):
    names = COMMON if claude else COMMON + EXTRA
    target = out / ("roblox-blender-claude.zip" if claude else "roblox-blender.zip")
    with zipfile.ZipFile(target, "x") as archive:
        for name in names:
            content = files[name]
            entry = zipfile.ZipInfo(f"{SKILL}/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(
                entry, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6
            )
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(set(names)):
            raise ValueError(f"Invalid ZIP at {target}")
    print(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Output folder for the new ZIP files")
    src = parser.add_mutually_exclusive_group()
    src.add_argument(
        "--ref", default="HEAD", help="A reviewed Git revision, defaults to HEAD"
    )
    src.add_argument(
        "--working-tree",
        action="store_true",
        help="Read only named installer files from the local working tree",
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    source = working_files() if args.working_tree else read_tree(args.ref)
    for is_claude in (True, False):
        package(args.out, source, is_claude)
