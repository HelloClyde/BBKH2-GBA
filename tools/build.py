"""Build native H2 BDA with the H2 SDK packer and a GNU MIPS toolchain."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / "vendor/h2-sdk"
CORE = ROOT / "third_party/gpsp"
GB_CORE = ROOT / "third_party/gnuboy"
GB_COMMIT = "c367bb4ba96fb07cd62f72f5ecb43aeff7012564"
GB_SOURCES = ["cpu.c", "mem.c", "hw.c", "lcd.c", "lcdc.c", "sound.c", "refresh.c"]
CORE_COMMIT = "69e86ebe89f14c3f5f75b809c12c0a953b3d6ce4"
SDK_COMMIT = "e4ef27262d7ec4446b685845aca09a37553701cb"
CORE_SOURCES = ["bios_data.S", "video.cc", "cpu.cc", "main.c", "gba_memory.c",
                "savestate.c", "input.c", "sound.c", "cheats.c", "memmap.c",
                "serial.c", "gbp.c", "rfu.c", "serial_proto.c", "libretro/libretro.c",
                "gba_cc_lut.c", "libretro/libretro-common/compat/compat_strl.c"]
APP_SOURCES = ["src/runtime/entry.S", "src/runtime/startup.c", "src/libc/freestanding.c",
               "src/platform/file_stream.c", "src/platform/frontend.c", "src/platform/device.c", "src/platform/save.c",
               "src/platform/file_selector.c", "src/platform/diagnostics.c", "src/platform/audio.c", "src/platform/gba_rtc.c", "src/platform/loading.c", "src/platform/menu.c", "src/platform/state.c", "src/app.c"]

def run(args, **kw):
    return subprocess.run(list(map(str, args)), check=True, **kw)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--toolchain", type=Path, default=os.environ.get("H2_TOOLCHAIN"))
    p.add_argument("--test-frames", type=int, default=0, help="Exit after selected ROM runs N frames (test build only)")
    p.add_argument("--core", choices=["jit", "interpreter"], default="jit")
    p.add_argument("--benchmark", action="store_true", help="Disable audio and pacing in a bounded test build")
    p.add_argument("--verbose-log", action="store_true", help="Build detailed diagnostic logging (slower)")
    args = p.parse_args()
    if not args.toolchain:
        p.error("Set H2_TOOLCHAIN or supply --toolchain with mipsel-none-elf-gcc/g++/objcopy")
    if args.test_frames < 0 or args.test_frames > 600:
        p.error("--test-frames must be 0..600")
    if args.benchmark and not args.test_frames:
        p.error("--benchmark requires --test-frames")
    def tool(name):
        prefix = args.toolchain / ("mipsel-none-elf-" + name)
        path = prefix.with_suffix(".exe") if prefix.with_suffix(".exe").is_file() else prefix
        if not path.is_file(): p.error(f"Missing tool: {prefix}")
        return path.resolve()
    gcc, gxx, objcopy, nm = tool("gcc"), tool("g++"), tool("objcopy"), tool("nm")
    source_manifest = ROOT / 'SOURCE-REVISION.json'
    source_revisions = json.loads(source_manifest.read_text()) if source_manifest.is_file() and not (ROOT/'.git').exists() else None
    for repo, expected in [(SDK, SDK_COMMIT), (CORE, CORE_COMMIT), (GB_CORE, GB_COMMIT)]:
        if source_revisions is not None:
            if source_revisions.get(repo.relative_to(ROOT).as_posix()) != expected:
                p.error(f'Source bundle revision mismatch: {repo}')
            continue
        actual = run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if actual != expected:
            p.error(f"Dependency revision mismatch: {repo}: {actual}")
        if run(["git", "-C", repo, "status", "--porcelain"], capture_output=True, text=True).stdout:
            p.error(f"Dependency checkout is modified: {repo}")
    build_name = f"test-{args.test_frames}" if args.test_frames else "release"
    if args.core == "interpreter": build_name += "-interpreter"
    if args.benchmark: build_name += "-benchmark"
    if args.verbose_log: build_name += "-debug"
    build = ROOT / "build" / build_name
    build.mkdir(parents=True, exist_ok=True)
    from prepare_gpsp import prepare
    core = prepare(CORE, ROOT / ("build/gpsp-h2" if args.core == "jit" else "build/gpsp-h2-interpreter"), jit=args.core == "jit")
    core_sources = list(CORE_SOURCES)
    app_sources = list(APP_SOURCES) + [SDK / "src" / f"{name}.c" for name in ("runtime", "input", "graphics", "files", "audio", "clock")]
    if args.core == "jit":
        core_sources.remove("memmap.c")
        core_sources += ["cpu_threaded.c", "mips/mips_stub.S"]
        app_sources += ["src/platform/jit.c", "src/platform/jit_patch.S"]
    includes = [ROOT / "src", ROOT / "src/libc/include", SDK / "include", core,
                core / "libretro", core / "libretro/libretro-common/include"]
    flags = ["-EL", "-march=mips32", "-mabi=32", "-msoft-float", "-mno-abicalls", "-G0", "-fno-pic",
             "-O2", "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-ffunction-sections",
             "-fdata-sections", "-fno-strict-aliasing", "-g0", "-Wall", "-Wextra",
             "-DROM_BUFFER_SIZE=2", "-DHAVE_NO_LANGEXTRA", f"-DH1_TEST_FRAMES={args.test_frames}",
             f"-ffile-prefix-map={ROOT}=h2-gba"]
    flags += [f"-DH1_BENCHMARK={int(args.benchmark)}"]
    flags += [f"-DH1_TRACE={int(args.verbose_log)}", "-DH1_PROFILE=0"]
    if args.core == "jit":
        flags += ["-DH1_JIT", "-DHAVE_DYNAREC", "-DMIPS_ARCH", "-DMMAP_JIT_CACHE", "-DSMALL_TRANSLATION_CACHE"]
    flags += [v for folder in includes for v in ["-I", str(folder)]]
    headers = hashlib.sha256()
    for header in sorted([*(ROOT / 'src').rglob('*.h'), *(SDK / 'include').rglob('*.h'), *core.rglob('*.h'), *GB_CORE.rglob('*.h')]):
        headers.update(header.read_bytes())
    compiler_version = run([gcc, '--version'], capture_output=True, text=True).stdout.splitlines()[0]
    objects = []
    gb_objects = []
    from prepare_gnuboy import prepare as prepare_gb
    gb_patched = prepare_gb(GB_CORE, ROOT / "build/gnuboy-h2")
    for i, source in enumerate([*(ROOT / s for s in app_sources), *(core / s for s in core_sources), *(gb_patched.get(s, GB_CORE / s) for s in GB_SOURCES), ROOT / "src/platform/gb_core.c", ROOT / "src/platform/pad.c"]):
        obj = build / f"{i:02d}-{source.stem}.o"
        if source.suffix == ".cc":
            compiler = gxx
            language = ["-std=c++17", "-fno-exceptions", "-fno-rtti", "-fno-threadsafe-statics", "-fno-use-cxa-atexit"]
        elif source.suffix == ".S":
            compiler, language = gcc, ["-x", "assembler-with-cpp"]
        else:
            compiler, language = gcc, ["-std=c11"]
        print(f"Compile {source.relative_to(ROOT)}", flush=True)
        warnings = ["-Werror"] if source.is_relative_to(ROOT / "src") else []
        compile_flags = list(flags)
        # These macros only affect the frontend. Core objects are shared by
        # test/release builds, so cache their expensive translator compilation.
        if source == SDK / "src/runtime.c":
            # The emulator supplies optimized freestanding implementations.
            compile_flags.extend(f"-D{name}=sdk_{name}" for name in ("memcpy", "memset", "memmove", "memcmp", "strlen"))
        if source.name in ("file_selector.c","menu.c","loading.c","app.c"):
            compile_flags.append("-fexec-charset=GBK")
        is_core = source.is_relative_to(core)
        is_gb = source.is_relative_to(GB_CORE) or source in gb_patched.values() or source.name == "gb_core.c"
        if is_gb:
            compile_flags = ["-I", str(GB_CORE), "-I", str(ROOT / "tools/gb-include"), "-DIS_LITTLE_ENDIAN", *compile_flags]
        if is_core or is_gb:
            compile_flags = [f for f in compile_flags if not f.startswith(("-DH1_TEST_FRAMES=", "-DH1_BENCHMARK=", "-DH1_TRACE="))]
        command = [compiler, *compile_flags, *warnings, *language, "-c", source, "-o", obj]
        signature = hashlib.sha256()
        signature.update((str(compiler) + compiler_version).encode())
        signature.update(json.dumps([str(x).replace(str(core), "GPSP") for x in command[1:-2]]).encode())
        signature.update(source.read_bytes())
        signature.update(headers.digest())
        if is_gb:
            for header in sorted((ROOT / "tools/gb-include").rglob("*.h")):
                signature.update(header.read_bytes())
        cache = ROOT / 'build/object-cache' / (signature.hexdigest() + '.o')
        if cache.is_file():
            shutil.copyfile(cache, obj)
        else:
            run(command, cwd=core if source.name == "bios_data.S" else ROOT)
            cache.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(obj, cache)
        objects.append(obj)
        if is_gb: gb_objects.append(obj)
    # Prefix every GB-defined external, including its adapter helpers. libc and
    # Shared frontend imports keep their names; gpSP globals cannot collide with gnuboy.
    symbols = set()
    for obj in gb_objects:
        output = run([nm, "--defined-only", "--extern-only", obj], capture_output=True, text=True).stdout
        for line in output.splitlines():
            name = line.split()[-1]
            if not name.startswith("h1_"): symbols.add(name)
    renames = build / "gb-symbols.txt"
    renames.write_text("".join(f"{s} h1gb_{s}\n" for s in sorted(symbols)), encoding="ascii")
    for obj in gb_objects: run([objcopy, "--redefine-syms", renames, obj])
    elf, raw = build / "H2GBA.elf", build / "H2GBA.bin"
    run([gcc, *flags, "-nostdlib", "-Wl,--build-id=none", "-Wl,--gc-sections",
         f"-Wl,-T,{ROOT / 'src/runtime/h2.ld'}", f"-Wl,-Map,{build / 'H2GBA.map'}",
         "-o", elf, *objects, "-lgcc"])
    run([objcopy, "-O", "binary", elf, raw])
    sys.path.insert(0, str(SDK))
    from h2_bda import ENTRY, pack_native
    from icon_h2 import gameboy_icons
    icon = ROOT / "assets/gba-icon.png"
    payload = raw.read_bytes()
    data = pack_native(payload + bytes(-len(payload) % 4), title="GameBoy",
                       description="BBK H2 - GBA / GB / GBC", icons=gameboy_icons(icon))
    dest = build / "H2GBA.bda"
    dest.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    metadata = {"title": "GameBoy", "sha256": digest, "size": len(data),
                "sdk_commit": SDK_COMMIT,
                "gpsp_commit": CORE_COMMIT, "gnuboy_commit": GB_COMMIT,
                "entry_va": hex(ENTRY), "core": args.core, "audio": "H2 PCM 32000 Hz mono",
                "formats": ["gba", "gb", "gbc"], "compiler": compiler_version,
                "benchmark": args.benchmark, "verbose_log":args.verbose_log, "test_frames": args.test_frames}
    dest.with_suffix(".bda.sha256").write_text(f"{digest}  H2GBA.bda\n", encoding="ascii")
    dest.with_suffix(".build.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    if not args.test_frames:
        (ROOT / "dist").mkdir(exist_ok=True)
        for suffix in [".bda", ".bda.sha256", ".build.json"]:
            target = "H2GBA" if args.core == "jit" else "H2GBA-interpreter"
            if args.verbose_log: target += "-debug"
            output = ROOT / "dist" / (target + suffix)
            if suffix == ".bda.sha256":
                output.write_text(f"{digest}  {target}.bda\n", encoding="ascii")
            else:
                shutil.copyfile(build / ("H2GBA" + suffix), output)
    print(f"PASS: {dest} ({len(data)} bytes)\nSHA256 {digest}")

if __name__ == "__main__": main()
