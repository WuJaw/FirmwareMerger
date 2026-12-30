#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""firmware_merger.py 单元测试（标准库 unittest，无第三方依赖）。

运行:  python -m unittest discover -s cli -v
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import firmware_merger as fm  # noqa: E402

SCRIPT = os.path.join(HERE, "firmware_merger.py")


def _run(argv):
    """在进程内运行 main()，返回 (exit_code, stdout, stderr)。"""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = fm.main(argv)
        except SystemExit as exc:  # argparse：--help / 参数错误
            code = exc.code if isinstance(exc.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class FirmwareMergerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fwmerge_")
        self.fw1 = self._make("boot.bin", bytes(range(256)) * 1)          # 256 B
        self.fw2 = self._make("app.bin", bytes([0xA5, 0x5A]) * 500)        # 1000 B

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make(self, name, data):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def _read(self, path):
        with open(path, "rb") as f:
            return f.read()

    # ---- 核心算法 ----
    def test_basic_merge_default_fill(self):
        out = os.path.join(self.tmp, "merged.bin")
        code, stdout, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2,
                                     "--offset", "0x200", "-o", out])
        self.assertEqual(code, 0, stderr)
        data = self._read(out)
        self.assertEqual(len(data), 0x200 + 1000)
        self.assertEqual(data[:256], self._read(self.fw1))
        self.assertEqual(data[256:0x200], b"\xFF" * (0x200 - 256))
        self.assertEqual(data[0x200:], self._read(self.fw2))
        self.assertIn("固件拼接成功", stdout)
        self.assertEqual(stderr, "")

    def test_default_offset_is_c000(self):
        out = os.path.join(self.tmp, "merged.bin")
        code, _, err = _run(["--fw1", self.fw1, "--fw2", self.fw2, "-o", out])
        self.assertEqual(code, 0, err)
        data = self._read(out)
        self.assertEqual(len(data), 0xC000 + 1000)
        self.assertEqual(data[256:0xC000], b"\xFF" * (0xC000 - 256))
        self.assertEqual(data[0xC000:], self._read(self.fw2))

    def test_offset_equals_fw1_size_no_padding(self):
        fw1 = self._make("boot_exact.bin", b"\x11" * 0x100)
        out = os.path.join(self.tmp, "merged.bin")
        code, _, err = _run(["--fw1", fw1, "--fw2", self.fw2, "--offset", "0x100", "-o", out])
        self.assertEqual(code, 0, err)
        self.assertEqual(self._read(out), b"\x11" * 0x100 + self._read(self.fw2))

    def test_custom_fill_byte(self):
        out = os.path.join(self.tmp, "merged.bin")
        code, _, err = _run(["--fw1", self.fw1, "--fw2", self.fw2, "--offset", "0x200",
                             "--fill", "00", "-o", out])
        self.assertEqual(code, 0, err)
        data = self._read(out)
        self.assertEqual(data[256:0x200], b"\x00" * (0x200 - 256))

    def test_offset_without_0x_prefix(self):
        out = os.path.join(self.tmp, "merged.bin")
        code, _, err = _run(["--fw1", self.fw1, "--fw2", self.fw2, "--offset", "0000C000", "-o", out])
        self.assertEqual(code, 0, err)
        self.assertEqual(os.path.getsize(out), 0xC000 + 1000)

    # ---- 默认输出命名 ----
    def test_default_output_name_format(self):
        name = fm.default_output_name(r"C:\fw\boot.bin", "/x/app.v2.bin", 1793675922)
        self.assertEqual(name, "boot_app.v2_1793675922.bin")

    def test_output_omitted_writes_to_cwd_with_timestamp(self):
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            code, stdout, err = _run(["--fw1", self.fw1, "--fw2", self.fw2, "--offset", "0x200"])
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 0, err)
        expected_prefix = "boot_app_"
        candidates = [n for n in os.listdir(self.tmp) if n.startswith(expected_prefix) and n.endswith(".bin")]
        self.assertEqual(len(candidates), 1, stdout)
        self.assertRegex(candidates[0], r"^boot_app_\d{10}\.bin$")
        self.assertEqual(os.path.getsize(os.path.join(self.tmp, candidates[0])), 0x200 + 1000)

    def test_output_is_existing_directory(self):
        outdir = os.path.join(self.tmp, "out")
        os.mkdir(outdir)
        code, _, err = _run(["--fw1", self.fw1, "--fw2", self.fw2, "--offset", "0x200", "-o", outdir])
        self.assertEqual(code, 0, err)
        files = os.listdir(outdir)
        self.assertEqual(len(files), 1)
        self.assertRegex(files[0], r"^boot_app_\d{10}\.bin$")

    # ---- 错误处理与退出码 ----
    def test_fw1_larger_than_offset_returns_1(self):
        code, stdout, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2,
                                     "--offset", "0x10", "-o", os.path.join(self.tmp, "x.bin")])
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("偏移", stderr)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x.bin")))

    def test_missing_input_returns_1(self):
        code, _, stderr = _run(["--fw1", os.path.join(self.tmp, "nope.bin"), "--fw2", self.fw2,
                                "-o", os.path.join(self.tmp, "x.bin")])
        self.assertEqual(code, 1)
        self.assertIn("固件1", stderr)

    def test_output_dir_missing_returns_1(self):
        code, _, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2,
                                "-o", os.path.join(self.tmp, "no_such_dir", "x.bin")])
        self.assertEqual(code, 1)
        self.assertIn("输出目录不存在", stderr)

    def test_missing_required_args_exit_2(self):
        code, _, stderr = _run([])
        self.assertEqual(code, 2)
        self.assertIn("usage", stderr.lower())

    def test_invalid_offset_exit_2(self):
        code, _, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2, "--offset", "ZZZZ"])
        self.assertEqual(code, 2)
        self.assertIn("十六进制", stderr)

    def test_invalid_fill_exit_2(self):
        code, _, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2, "--fill", "1FF"])
        self.assertEqual(code, 2)
        self.assertIn("0x00", stderr)

    # ---- 输出模式 ----
    def test_json_output(self):
        out = os.path.join(self.tmp, "merged.bin")
        code, stdout, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2,
                                     "--offset", "0x200", "-o", out, "--json"])
        self.assertEqual(code, 0, stderr)
        self.assertEqual(stderr, "")
        obj = json.loads(stdout)
        self.assertTrue(obj["ok"])
        self.assertEqual(obj["offset"], "0x200")
        self.assertEqual(obj["firmware1"]["size"], 256)
        self.assertEqual(obj["firmware2"]["size"], 1000)
        self.assertEqual(obj["pad_bytes"], 0x200 - 256)
        self.assertEqual(obj["output_size"], 0x200 + 1000)
        self.assertEqual(obj["output"], os.path.abspath(out))
        self.assertEqual(len(obj["sha256"]), 64)

    def test_quiet_suppresses_success_output(self):
        out = os.path.join(self.tmp, "merged.bin")
        code, stdout, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2,
                                     "--offset", "0x200", "-o", out, "-q"])
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "")

    def test_verify_passes(self):
        out = os.path.join(self.tmp, "merged.bin")
        code, stdout, stderr = _run(["--fw1", self.fw1, "--fw2", self.fw2,
                                     "--offset", "0x200", "-o", out, "--verify"])
        self.assertEqual(code, 0, stderr)
        self.assertIn("回读校验", stdout)
        code, stdout, _ = _run(["--fw1", self.fw1, "--fw2", self.fw2,
                                "--offset", "0x200", "-o", out, "--verify", "--json"])
        self.assertEqual(code, 0)
        self.assertIs(json.loads(stdout)["verified"], True)

    def test_verify_detects_corruption(self):
        # 故意用错误的期望哈希调用内部校验，应抛 MergeError
        out = os.path.join(self.tmp, "merged.bin")
        code, _, err = _run(["--fw1", self.fw1, "--fw2", self.fw2, "--offset", "0x200", "-o", out])
        self.assertEqual(code, 0, err)
        with self.assertRaises(fm.MergeError):
            fm._verify_output(out, self.fw1, self.fw2, 0x200, 0xFF, "0" * 64)

    def test_output_cannot_overwrite_input(self):
        original = self._read(self.fw1)
        with self.assertRaises(fm.MergeError):
            fm.merge_firmware(self.fw1, self.fw2, 0x200, output=self.fw1)
        self.assertEqual(self._read(self.fw1), original)

    def test_empty_input_rejected(self):
        empty = self._make("empty.bin", b"")
        with self.assertRaises(fm.MergeError):
            fm.merge_firmware(empty, self.fw2, 0x200,
                              output=os.path.join(self.tmp, "out.bin"))

    def test_existing_output_preserved_on_write_failure(self):
        out = os.path.join(self.tmp, "existing.bin")
        with open(out, "wb") as f:
            f.write(b"previous")
        original_copy = fm._copy_file
        def fail_on_app(source, target):
            if source == self.fw2:
                raise OSError("simulated read failure")
            return original_copy(source, target)
        with mock.patch.object(fm, "_copy_file", side_effect=fail_on_app):
            with self.assertRaises(fm.MergeError):
                fm.merge_firmware(self.fw1, self.fw2, 0x200, output=out)
        self.assertEqual(self._read(out), b"previous")

    # ---- 子进程端到端（真实退出码 + UTF-8 输出）----
    def test_subprocess_end_to_end(self):
        out = os.path.join(self.tmp, "sub.bin")
        proc = subprocess.run(
            [sys.executable, SCRIPT, "--fw1", self.fw1, "--fw2", self.fw2,
             "--offset", "0x200", "-o", out, "--verify"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(os.path.getsize(out), 0x200 + 1000)
        self.assertIn("固件拼接成功", proc.stdout.decode("utf-8", "replace"))

        proc2 = subprocess.run(
            [sys.executable, SCRIPT, "--fw1", self.fw1, "--fw2", self.fw2, "--offset", "0x10"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(proc2.returncode, 1)
        self.assertEqual(proc2.stdout, b"")
        self.assertIn("偏移", proc2.stderr.decode("utf-8", "replace"))

        proc3 = subprocess.run([sys.executable, SCRIPT], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(proc3.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
