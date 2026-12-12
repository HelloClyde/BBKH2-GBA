"""Bundle a verified release with the exact sources of all three dependencies."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

from build import ROOT, SDK, SDK_COMMIT, CORE, CORE_COMMIT, GB_CORE, GB_COMMIT
from package_h2 import verify, BDA, DIST


def application_files():
    for name in (
        "README.md", "LICENSE", "NOTICE.md", "requirements.txt", ".gitattributes",
        "assets/gba-icon.png", "assets/README.md", "assets/licenses/gpSP-GPL-2.0.txt",
        "assets/licenses/gnuboy-GPL-2.0.txt", "docs/h2-validation.md",
        "tools/build.py", "tools/prepare_gpsp.py", "tools/prepare_gnuboy.py",
        "tools/icon_h2.py", "tools/package_h2.py", "tools/source_h2.py",
        "tests/h2_firmware.py", "tests/make_test_rom.py", "tests/make_gb_test_rom.py",
    ):
        yield ROOT / name
    yield from (ROOT / "assets/screenshots").glob("h2-*.png")
    yield from (ROOT / "tools/gb-include").rglob("*.h")
    for path in (ROOT / "src").rglob("*"):
        if path.suffix in (".c", ".h", ".S", ".ld") and path.name not in ("profile.c", "profile_clock.h"):
            yield path


def collect():
    verify(BDA.read_bytes())
    metadata = json.loads((DIST / "H2GBA.build.json").read_bytes())
    sources = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in application_files()}
    revisions = {}
    # Export tracked blobs only. Local toolchains, ROMs and test files stay out.
    for repo, revision, key in [(SDK, SDK_COMMIT, "sdk_commit"), (CORE, CORE_COMMIT, "gpsp_commit"),
                                (GB_CORE, GB_COMMIT, "gnuboy_commit")]:
        if metadata[key] != revision:
            raise ValueError(f"Rebuild with the pinned dependency: {repo}")
        name = repo.relative_to(ROOT).as_posix()
        revisions[name] = revision
        archive = subprocess.check_output(["git", "-C", repo, "archive", "--format=zip", revision])
        with zipfile.ZipFile(io.BytesIO(archive)) as deps:
            for entry in deps.infolist():
                if not entry.is_dir() and not entry.filename.startswith(".github/"):
                    sources[f"{name}/{entry.filename}"] = deps.read(entry)
    sources["SOURCE-REVISION.json"] = (json.dumps(revisions, indent=2) + "\n").encode("ascii")
    target = DIST / "BBKH2-GBA-source.zip"
    with zipfile.ZipFile(target, "w") as z:
        for name, data in sorted(sources.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 13, 0, 0, 0))
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None or set(z.namelist()) != sources.keys():
            raise ValueError("Invalid source archive")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    print("PASS", target, digest)


if __name__ == "__main__":
    collect()
