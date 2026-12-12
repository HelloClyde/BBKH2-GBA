# 步步高 H2 GameBoy

适配 @ibox H2 V3.20 的 GBA、GB、GBC 模拟器，从 [BBKH1-GBA](https://github.com/HelloClyde/BBKH1-GBA/tree/3d2b6d4d047e33fb68a72b61d3da13ec8444e427) 移植，使用 [BBKH2-bda-sdk](https://github.com/HelloClyde/BBKH2-bda-sdk/tree/e4ef27262d7ec4446b685845aca09a37553701cb)。支持 JZ4720 NAND 和 JZ4750L eMMC 两版。下图来自原厂固件指令级测试。

| H2 系统文件选择器 | 暂停菜单 |
| --- | --- |
| ![文件列表](assets/screenshots/h2-picker.png) | ![暂停菜单](assets/screenshots/h2-menu.png) |

| 按键映射 | 显示设置 | 声音设置 |
| --- | --- | --- |
| ![按键映射](assets/screenshots/h2-keys.png) | ![显示设置](assets/screenshots/h2-display.png) | ![声音设置](assets/screenshots/h2-volume.png) |

| 右侧 A/B 开启（GBA 测试程序） | 全局关闭后重新启动（GB 测试程序） |
| --- | --- |
| ![右侧 A/B 开启](assets/screenshots/h2-pad.png) | ![右侧 A/B 隐藏，保留暂停键](assets/screenshots/h2-pad-hidden.png) |

## 安装和操作

1. 从 [Releases](https://github.com/HelloClyde/BBKH2-GBA/releases) 下载并解压 `BBKH2-GBA-install.zip`，将包内 A 文件夹里的「应用」合并到 H2 的 A 盘根目录，将 B 文件夹里的「GBA」合并到 B 盘根目录。升级时只需用发布页的 GameBoy.bda 覆盖 A:\应用\程序\GameBoy.bda。
2. 将自己的 .gba、.gb、.gbc 文件放进 B:\GBA\，在桌面打开 GameBoy。启动时默认进入 B:\GBA\，目录不存在时会尝试创建。GBA 使用 gpSP 开放 BIOS，安装包不含游戏或固件。
3. 在 H2 系统文件选择器中点一下文件名选中，再点一下打开，也可以用实体键选择并按确定。选中后才初始化模拟器内核。关闭选择器会返回桌面。游戏中可通过暂停菜单的「更换游戏」重新打开系统选择器。

选择器沿用 H2 的「自动检索」设置。勾选时会检索内置盘及已插入的 SD 卡，文件较多时可能需要等待。取消勾选后可按目录浏览，默认起点为 B:\GBA\，C 盘为 SD 卡。含盘符和文件名的完整路径最多 252 个 GBK 字节。

| 游戏中 | 功能 |
| --- | --- |
| 左侧虚拟十字键 | 上、下、左、右，支持按住、滑动和斜向 |
| 实体右键、确定键 | 默认分别为 A、B |
| 右侧虚拟 A、B | 默认显示，可全局关闭 |
| 左下角 SELECT、START | 选择、开始 |
| 实体上、下、左键 | 上、下、左 |
| Z、X | 也可输入 A、B |
| A、S | L、R，仅 GBA |
| 空格 | Select |
| 点右上角「Ⅱ」或按 P | 暂停，设置，存读档，换游戏或退出 |
| Esc | 默认暂停，可以重新绑定 |
| V、F | 切换显示比例和跳帧 |
| M | 保存并回到文件列表 |

**全局开关**　点右上角「Ⅱ」暂停，进入「按键映射」，点底部的「右侧 A/B」。关闭会同时隐藏右侧 A、B 并取消这两个触摸区域，右上角的暂停键始终显示，左侧键和实体键照常使用。开关立即写入 B:\GBA\controls.cfg.s0 或 .s1，所有游戏共用，换游戏、切换磁盘和重启后都保留。音量、显示和自定义实体键位仍按游戏保存。

游戏内直接读取 H2 触摸屏的校准坐标，按单点处理。按住十字键可以连续改变方向，滑到键外会松开方向，滑到暂停键也不会打开菜单。要暂停，请在右上角「Ⅱ」按钮内按下并松开。按住后滑出按钮会取消这次操作。点游戏画面其他位置不会暂停。需要一边移动一边按 A 或 B 时，用左手按住虚拟十字键，右手按实体右键或确定键。在文件选择器中按键由 H2 系统处理。

暂停菜单支持触摸或方向键选择，回车或 Z 确认，P 返回。默认按原始大小居中显示，GBA 为 240×160，GB 和 GBC 为 160×144，跳帧 1。已有游戏沿用保存的画面设置，可在「显示设置」中选「恢复默认显示」切回原始大小。也可选保持比例、全屏拉伸或保持比例线性平滑。声音使用 32 kHz 单声道 PCM，拖动音量条按 5% 调节游戏音量。加载进度、暂停菜单和所有设置页统一使用 H2 原厂 16 像素 GBK 点阵。桌面图标的 GameBoy 标签使用固定 7×12 点阵。游戏内文字由 ROM 自己绘制。

存档写在 ROM 旁边，请确保目录可写。电池存档用 .s0 和 .s1 轮换，三个即时槽用 .st1 至 .st3，设置用 .cfg，GBA 时钟用 .rtc，各自也有双份后缀。备份时一起复制，请勿直接改成其他模拟器的 .sav。建议通过暂停菜单「退出游戏」结束。故障日志在 B:\GBA\h2gba.log，下次启动时会覆盖。

## 构建

使用 Windows、Python 3.11 或 3.12、GNU MIPS GCC 15.2.0。在仓库根目录运行以下 PowerShell 命令。发布页的 BBKH2-GBA-source.zip 已含固定版本的 H2 SDK、gpSP 和 gnuboy，解压后跳过第一行。GitHub 自动生成的源码压缩包不含子模块。

~~~powershell
git submodule update --init
python -m pip install -r requirements.txt
$bin = ./vendor/h2-sdk/scripts/setup-toolchain.ps1
python tools/build.py --toolchain "$bin"
python tools/package_h2.py
~~~

已有工具链可直接将 $bin 设为包含 mipsel-none-elf-gcc 的目录。构建产物为 dist/H2GBA.bda 和 dist/BBKH2-GBA-install.zip。独立安装时将 H2GBA.bda 改名为 GameBoy.bda。在 Git 检出中运行 python tools/source_h2.py 可生成完整源码包。

默认启用 MIPS JIT，缓存内存不足时尝试解释器。可用 --core interpreter 或 --verbose-log 调试。平台接口见 [SDK 文档](vendor/h2-sdk/docs/api.md) 和 [H2 开发技能](vendor/h2-sdk/skills/bbkh2-bda-dev/SKILL.md)。

## 验证与来源

详见 [H2 测试记录](docs/h2-validation.md)。测试包含原厂加载器、系统文件选择器、FAT、按两版固件显存地址建模的 LCD、按键与触摸、PCM DMA 和定时器。尚未进行 H2 真机测试。真实设备的运行速度、发声、键位和长时间稳定性仍需实测。

基于 [gpSP](https://github.com/libretro/gpsp) 和 [gnuboy](https://github.com/rofl0r/gnuboy)。保留上游作者、开放 BIOS、字体和 SDK 的许可与署名，见 [NOTICE](NOTICE.md) 和 [LICENSE](LICENSE)。