#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FirmwareMerger CLI —— bin 固件拼接命令行工具（BinFileMerger 的命令行版本）。

拼接规则与 GUI 版 BinFileMergerV1.0 完全一致：

    输出 = 固件1(bootloader) + 填充字节 * (偏移 - len(固件1)) + 固件2(app)

    默认偏移 0xC000，默认填充 0xFF。

退出码：
    0  成功
    1  运行或校验失败（文件不存在、固件1 超过偏移等）
    2  命令行参数错误（argparse 约定）
"""

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time

TOOL_NAME = "FirmwareMerger CLI"
TOOL_VERSION = "1.0.0"
DEFAULT_OFFSET = 0xC000
DEFAULT_FILL = 0xFF
CHUNK_SIZE = 1024 * 1024


class MergeError(Exception):
    """可预期的运行错误，对应退出码 1。"""


def _parse_offset(text):
    s = str(text).strip().replace("_", "")
    try:
        value = int(s, 16)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "偏移量必须是十六进制数（如 0xC000 或 C000），收到: %r" % (text,)
        )
    if value < 0:
        raise argparse.ArgumentTypeError("偏移量不能为负数")
    return value


def _parse_fill(text):
    s = str(text).strip().replace("_", "")
    try:
        value = int(s, 16)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "填充字节必须是十六进制数（如 FF 或 0x00），收到: %r" % (text,)
        )
    if not 0 <= value <= 0xFF:
        raise argparse.ArgumentTypeError("填充字节必须在 0x00 ~ 0xFF 之间")
    return value


def _fmt_size(size):
    return "%d B (0x%X)" % (size, size)


def _hex(value):
    return "0x%X" % value


def default_output_name(firmware1, firmware2, timestamp=None):
    """与 GUI 一致的默认命名：<固件1去后缀>_<固件2去后缀>_<unix时间戳>.bin。"""
    if timestamp is None:
        timestamp = int(time.time())
    name1 = os.path.splitext(os.path.basename(firmware1))[0]
    name2 = os.path.splitext(os.path.basename(firmware2))[0]
    return "%s_%s_%d.bin" % (name1, name2, timestamp)


def _write_padding(fp, count, fill):
    """写入 count 个填充字节（分块，避免超大偏移占内存）。"""
    if count <= 0:
        return
    block = bytes(bytearray([fill])) * min(CHUNK_SIZE, count)
    while count > 0:
        n = min(count, len(block))
        fp.write(block[:n])
        count -= n


def _copy_file(src, dst):
    with open(src, "rb") as f:
        while True:
            block = f.read(CHUNK_SIZE)
            if not block:
                break
            dst.write(block)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK_SIZE)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def _verify_output(output, firmware1, firmware2, offset, fill, expected_sha256):
    """回读输出文件：哈希一致 + 逐段结构检查（固件1 / 填充区 / 固件2）。"""
    actual = _sha256_file(output)
    if actual != expected_sha256:
        raise MergeError("回读校验失败：输出文件 SHA256 与写入内容不一致")

    with open(output, "rb") as f:
        # 1. 头部 == 固件1
        with open(firmware1, "rb") as f1:
            _assert_same(f, f1, os.path.getsize(firmware1), "固件1")
        # 2. 填充区
        remaining = offset - os.path.getsize(firmware1)
        while remaining > 0:
            n = min(CHUNK_SIZE, remaining)
            block = f.read(n)
            if len(block) != n or block.count(fill) != n:
                raise MergeError("回读校验失败：填充区内容不是 0x%02X" % fill)
            remaining -= n
        # 3. 尾部 == 固件2
        with open(firmware2, "rb") as f2:
            _assert_same(f, f2, os.path.getsize(firmware2), "固件2")
        # 4. 不能有多余数据
        if f.read(1):
            raise MergeError("回读校验失败：输出文件尾部存在多余数据")


def _assert_same(fp_a, fp_b, length, label):
    remaining = length
    while remaining > 0:
        n = min(CHUNK_SIZE, remaining)
        a = fp_a.read(n)
        b = fp_b.read(n)
        if a != b:
            raise MergeError("回读校验失败：%s 内容不一致" % label)
        remaining -= n


def merge_firmware(firmware1, firmware2, offset=DEFAULT_OFFSET, fill=DEFAULT_FILL,
                   output=None, verify=False):
    """执行拼接，成功返回结果 dict；失败抛 MergeError 或 OSError。"""
    for label, path in (("固件1", firmware1), ("固件2", firmware2)):
        if not os.path.isfile(path):
            raise MergeError("%s 文件不存在或不是文件: %s" % (label, path))

    size1 = os.path.getsize(firmware1)
    size2 = os.path.getsize(firmware2)

    if size1 == 0 or size2 == 0:
        raise MergeError("固件文件不能为空")

    if size1 > offset:
        raise MergeError(
            "固件相对偏移值小于固件1大小：固件1 = %s，偏移 = %s（请调大 --offset）"
            % (_fmt_size(size1), _hex(offset))
        )

    if output is None:
        output = default_output_name(firmware1, firmware2)
    elif os.path.isdir(output):
        output = os.path.join(output, default_output_name(firmware1, firmware2))

    out_dir = os.path.dirname(os.path.abspath(output))
    if not os.path.isdir(out_dir):
        raise MergeError("输出目录不存在: %s" % out_dir)

    output = os.path.abspath(output)
    for source in (firmware1, firmware2):
        try:
            if os.path.exists(output) and os.path.samefile(output, source):
                raise MergeError("输出文件不能与输入固件相同: %s" % output)
        except OSError as exc:
            raise MergeError("无法检查输出文件: %s" % exc)

    gap = offset - size1

    temp_path = None
    try:
        fd, temp_path = tempfile.mkstemp(prefix=".firmware_merger_", suffix=".tmp", dir=out_dir)
        with os.fdopen(fd, "wb") as fo:
            # 1. 先填满 [0, offset) 的填充区（与 GUI 一致：写 offset 个填充字节）
            _write_padding(fo, offset, fill)
            # 2. 固件1 覆写文件头部（不改变文件长度）
            fo.seek(0, 0)
            _copy_file(firmware1, fo)
            # 3. 固件2 追加到偏移 offset 之后
            fo.seek(0, 2)
            _copy_file(firmware2, fo)
        expected_total = offset + size2
        if os.path.getsize(temp_path) != expected_total:
            raise MergeError("输出文件长度异常")
        digest = _sha256_file(temp_path)
        if verify:
            _verify_output(temp_path, firmware1, firmware2, offset, fill, digest)
        os.replace(temp_path, output)
        temp_path = None
    except OSError as exc:
        raise MergeError("写入输出文件失败: %s (%s)" % (output, exc))
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

    total = size1 + gap + size2

    verified = None
    if verify:
        verified = True

    return {
        "ok": True,
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "firmware1": {
            "path": os.path.abspath(firmware1),
            "size": size1,
            "size_hex": _hex(size1),
        },
        "firmware2": {
            "path": os.path.abspath(firmware2),
            "size": size2,
            "size_hex": _hex(size2),
        },
        "offset": _hex(offset),
        "offset_dec": offset,
        "fill": "0x%02X" % fill,
        "pad_bytes": gap,
        "output": os.path.abspath(output),
        "output_size": total,
        "output_size_hex": _hex(total),
        "sha256": digest,
        "verified": verified,
    }


def build_parser():
    parser = argparse.ArgumentParser(
        prog="firmware_merger",
        description="bin 固件拼接命令行工具（BinFileMerger 命令行版本）："
                    "固件1(bootloader) + 填充 + 固件2(app)",
        epilog=("示例:\n"
                "  firmware_merger --fw1 boot.bin --fw2 app.bin\n"
                "  firmware_merger --fw1 boot.bin --fw2 app.bin --offset 0xC000 -o merged.bin\n"
                "  firmware_merger --fw1 boot.bin --fw2 app.bin --fill 00 --verify --json\n"
                "\n"
                "退出码: 0 成功, 1 运行/校验失败, 2 命令行参数错误"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--fw1", "--firmware1", dest="firmware1", metavar="FILE",
                        required=True, help="固件1（bootloader）bin 文件路径")
    parser.add_argument("--fw2", "--firmware2", dest="firmware2", metavar="FILE",
                        required=True, help="固件2（app）bin 文件路径")
    parser.add_argument("-a", "--offset", type=_parse_offset, default=DEFAULT_OFFSET,
                        metavar="HEX", help="固件2 的相对偏移，十六进制，默认 0xC000")
    parser.add_argument("-o", "--output", default=None, metavar="FILE",
                        help="输出文件路径（或已存在的目录）；省略时在当前目录生成"
                             " <固件1>_<固件2>_<时间戳>.bin")
    parser.add_argument("--fill", type=_parse_fill, default=DEFAULT_FILL, metavar="HEX",
                        help="固件1 与固件2 之间间隙的填充字节（十六进制），默认 FF")
    parser.add_argument("--verify", action="store_true",
                        help="写入后回读校验输出文件")
    parser.add_argument("--json", action="store_true",
                        help="以 JSON 输出结果到 stdout")
    parser.add_argument("-q", "--quiet", action="store_true",
                        help="不输出成功信息（错误仍输出到 stderr）")
    parser.add_argument("--version", action="version",
                        version="%s %s" % (TOOL_NAME, TOOL_VERSION))
    return parser


def _print_human(result):
    print("[OK] 固件拼接成功")
    print("  固件1 (bootloader): %s | %s" % (result["firmware1"]["path"], _fmt_size(result["firmware1"]["size"])))
    print("  固件2 (app)       : %s | %s" % (result["firmware2"]["path"], _fmt_size(result["firmware2"]["size"])))
    print("  偏移              : %s | 填充字节 %s | 填充区 %s"
          % (result["offset"], result["fill"], _fmt_size(result["pad_bytes"])))
    print("  输出              : %s | %s" % (result["output"], _fmt_size(result["output_size"])))
    print("  SHA256            : %s" % result["sha256"])
    if result["verified"] is not None:
        print("  回读校验          : 通过")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        result = merge_firmware(
            firmware1=args.firmware1,
            firmware2=args.firmware2,
            offset=args.offset,
            fill=args.fill,
            output=args.output,
            verify=args.verify,
        )
    except MergeError as exc:
        print("错误: %s" % exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print("错误: %s" % exc, file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif not args.quiet:
        _print_human(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
