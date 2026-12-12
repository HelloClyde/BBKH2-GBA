"""Check the H2 BDA, then build a two-drive install archive."""
import hashlib
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BDA = DIST / "H2GBA.bda"


def verify(data):
    header = bytearray(data[:0x88])
    for i, key in enumerate(b"DWRD"*11):
        header[i] ^= key
    fields = struct.unpack_from("<11I", header)
    if fields != (0x4b4242,0x5d245562,0x1000102,0x46,len(data)-4,0x9880,0x88,0x4bfc,0x4bfc,0,0):
        raise ValueError(f"Invalid H2 header {fields}")
    checksum, = struct.unpack_from("<I", header, 0x84)
    if checksum != sum(header[:0x84]) ^ 0x322d464b or header[44:52] != b"GameBoy\0":
        raise ValueError("Bad title or checksum")
    for i in (0x88,0x88+0x4bfc):
        if struct.unpack_from("<6H", data, i) != (72,90,24,1,72,90):
            raise ValueError("Bad icon")
    if data[fields[5]:] != (ROOT/"build/release/H2GBA.bin").read_bytes():
        raise ValueError("Installed payload differs from the release binary")
    digest = hashlib.sha256(data).hexdigest()
    if digest != BDA.with_suffix(".bda.sha256").read_text().split()[0]:
        raise ValueError("BDA hash mismatch")


if __name__ == "__main__":
    data = BDA.read_bytes()
    verify(data)
    archive = DIST / "BBKH2-GBA-install.zip"
    entries = {"A/应用/程序/GameBoy.bda":data, "B/GBA/":b""}
    entries["安装说明.txt"]=(
        "把 A 文件夹内的“应用”复制到 H2 的 A 盘根目录。\r\n"
        "把 B 文件夹内的“GBA”复制到 H2 的 B 盘根目录，把自己的 ROM 放在 B:\\GBA\\。\r\n"
        "从桌面启动 GameBoy，在 H2 系统文件选择器中选中游戏并确定，取消则返回桌面。\r\n"
        "默认目录为 B:\\GBA\\。若系统已勾选「自动检索」，可取消勾选后按文件夹浏览。\r\n"
        "游戏中用左侧十字键移动，左下可按 SELECT 和 START。\r\n"
        "默认实体右键为 A，确定键为 B。右侧也可点按 A、B。\r\n"
        "点右上角的双竖线按钮并松手暂停，滑出按钮可取消。按 P 也能暂停。\r\n"
        "进入「按键映射」可全局开关右侧虚拟 A/B，所有游戏共用，重启后保留。暂停键始终显示。\r\n"
        "请从暂停菜单退出并保存。\r\n"
    ).encode("utf-8-sig")
    for source, name in [("LICENSE","LICENSE.txt"),("NOTICE.md","NOTICE.md"),
                         ("vendor/h2-sdk/LICENSE","H2-SDK-LICENSE.txt"),
                         ("vendor/h2-sdk/NOTICE","H2-SDK-NOTICE.txt"),
                         ("assets/licenses/gnuboy-GPL-2.0.txt","gnuboy-GPL-2.0.txt"),
                         ("assets/licenses/gpSP-GPL-2.0.txt","gpSP-GPL-2.0.txt")]:
        entries["B/GBA/.licenses/"+name]=(ROOT/source).read_bytes()
    with zipfile.ZipFile(archive,"w") as z:
        for path, content in entries.items():
            z.writestr(zipfile.ZipInfo(path,(2026,12,12,0,0,0)),content,zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and z.read("A/应用/程序/GameBoy.bda")==data
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n",encoding="ascii")
    print("PASS",archive,digest)
