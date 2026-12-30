# FirmwareMerger（固件拼接工具）

将**固件1（bootloader）**与**固件2（app）**拼接为单个烧录 bin 的命令行 / GUI 工具。
源自 `E:\SVN\RTLS platform G3\UtilityTools\src\BinFileMerger_v1.0`（原图形版 `BinFileMergerV1.0.exe`），
本仓库保留原 GUI 源码，并新增**命令行版本**（Python 脚本 + 单文件 exe）。

## 拼接规则（与原 GUI 版完全一致）

```
输出 = 固件1 (bootloader) + 填充字节 × (偏移 - len(固件1)) + 固件2 (app)
```

- 偏移默认为 `0xC000`（即固件2 起始地址相对文件头的偏移），填充字节默认 `0xFF`。
- 固件1 大小必须 ≤ 偏移，否则报错。
- 输出文件总长度 = 偏移 + len(固件2)。
- 与历史 GUI 产物逐字节一致：用 `bootloader_for_efr32.bin` + `Locator_IR.bin`（偏移 0xC000）
  生成的文件，SHA256 与 SVN 中 `bootloader_for_efr32_Locator_IR_1632446006.bin` 完全相同。

## 目录结构

```
FirmwareMerger/
├── cli/
│   ├── firmware_merger.py          # 命令行版本（纯标准库，Python 3.6+，无第三方依赖）
│   └── test_firmware_merger.py     # 单元测试（unittest，19 个用例）
├── gui/
│   ├── Program.py                  # 原 GUI 源码（原样保留，tkinter）
│   ├── Program.spec                # 原 PyInstaller 打包配置（pathex 已修正为相对路径）
│   └── Readme.txt                  # 原打包说明
├── bin/
│   ├── FirmwareMergerCli.exe       # 命令行版本（PyInstaller 单文件打包）
│   └── BinFileMergerV1.0.exe       # 原 GUI 版（直接拷贝自 SVN UtilityTools\exe）
├── build_cli.bat                   # 重新打包命令行版本 exe
└── README.md
```

## 命令行版本用法

`cli\firmware_merger.py`（或 `bin\FirmwareMergerCli.exe`，两者参数完全相同）：

```
firmware_merger --fw1 <固件1> --fw2 <固件2> [-a 偏移] [-o 输出] [--fill 字节] [--verify] [--json] [-q]

参数:
  --fw1, --firmware1 FILE   固件1（bootloader）bin 文件路径，必填
  --fw2, --firmware2 FILE   固件2（app）bin 文件路径，必填
  -a, --offset HEX          固件2 相对偏移，十六进制，默认 0xC000（可写 0xC000 / C000 / 0000C000）
  -o, --output FILE         输出文件路径（或已存在的目录）；省略时在当前目录生成
                            <固件1>_<固件2>_<unix时间戳>.bin（与 GUI 默认命名一致）
  --fill HEX                间隙填充字节，十六进制，默认 FF（如 00）
  --verify                  写入后回读校验（头部=固件1、填充区、尾部=固件2、无多余数据）
  --json                    以 JSON 格式输出结果到 stdout（便于脚本调用）
  -q, --quiet               不输出成功信息（错误仍输出到 stderr）
  --version                 显示版本
```

退出码：`0` 成功 ｜ `1` 运行/校验失败（文件不存在、固件1 超过偏移、输出目录不存在等） ｜ `2` 命令行参数错误。

### 示例

```bat
:: 默认偏移 0xC000，输出自动命名到当前目录
FirmwareMergerCli.exe --fw1 bootloader_for_efr32.bin --fw2 Locator_IR.bin

:: 指定输出文件并回读校验
FirmwareMergerCli.exe --fw1 boot.bin --fw2 app.bin -o merged.bin --verify

:: 指定偏移 / 填充字节 / 输出 JSON（供 CI、脚本解析）
FirmwareMergerCli.exe --fw1 boot.bin --fw2 app.bin --offset 0xC000 --fill FF -o out.bin --json
```

输出示例：

```
[OK] 固件拼接成功
  固件1 (bootloader): ...\bootloader_for_efr32.bin | 40460 B (0x9E0C)
  固件2 (app)       : ...\Locator_IR.bin | 57264 B (0xDFB0)
  偏移              : 0xC000 | 填充字节 0xFF | 填充区 8692 B (0x21F4)
  输出              : ...\merged.bin | 106416 B (0x19FB0)
  SHA256            : f43ce693f89afcea20ff6264a27c73f1b22ffae58056807f2d75341cc366d1dc
  回读校验          : 通过
```

## 测试

```bat
cd cli
python -m unittest discover -s . -v
```

共 19 个用例，覆盖：核心拼接算法（默认 0xC000 / 0x200 偏移、偏移等于固件1大小、自定义填充字节、
不带 0x 前缀偏移）、默认输出命名规则、输出到目录、固件1 超过偏移、文件缺失、输出目录不存在、
参数错误退出码 2、`--json`、`-q`、`--verify` 通过/损坏检测、子进程端到端退出码。

## 重新打包 CLI exe

```bat
build_cli.bat
```

需要 Python 3.8+ 与 PyInstaller（`pip install pyinstaller`）。产物为 `bin\FirmwareMergerCli.exe`（带控制台窗口）。

## 原 GUI 版

- `bin\BinFileMergerV1.0.exe`：可直接双击使用，界面为「固件1 / 固件2 / 固件相对偏移(h)（默认 0000C000）/ 合并名称（留空自动命名）」。
- 原 GUI 源码在 `gui\Program.py`，未做任何修改。若要重新打包 GUI：`pyinstaller -F -w .\Program.py`
  （源码中 `import tqdm` 虽未使用，但打包/运行环境需安装 `tqdm`）。
