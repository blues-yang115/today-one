#!/usr/bin/env python3
"""Contract checks for the desktop generator, plus runtime checks when pwsh exists."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "today_one_gen.ps1"


class ScriptContractTests(unittest.TestCase):
    def test_defaults_and_error_codes(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('StatsUrl = "http://127.0.0.1:8188/system_stats"', text)
        self.assertIn("[int]$ReadyTimeoutSec = 90", text)
        self.assertIn("[int]$GenerateTimeoutSec = 1800", text)
        self.assertIn("D:\\ComfyUI\\qwen_gen.py", text)
        self.assertIn('"--size", "1024x1024"', text)
        self.assertIn('"--steps", "25"', text)
        self.assertIn("/workspace/team/projects/今日一条/inbox/YYYY-MM-DD.json", text)
        for code in (
            "MACHINE_UNREACHABLE",
            "SERVICE_NOT_READY",
            "GENERATION_ERROR",
            "GENERATION_TIMEOUT",
            "SYNC_FAILED",
        ):
            self.assertIn(code, text)
        self.assertIn("缺少提示词", text)


@unittest.skipUnless(shutil.which("pwsh"), "pwsh is not installed")
class ScriptRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="today-one-ps-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, inbox, out, **params):
        cmd = [
            "pwsh", "-NoProfile", "-File", str(SCRIPT),
            "-Inbox", str(inbox),
            "-OutDir", str(out),
        ]
        for key, value in params.items():
            cmd.extend(["-" + key, str(value)])
        return subprocess.run(cmd, capture_output=True, text=True, check=False)

    def write_inbox(self, prompt="a quiet blank card", day="2026-12-02"):
        path = self.tmp / "inbox.json"
        path.write_text(json.dumps({
            "date": day,
            "title": "t",
            "summary": "s",
            "source_url": "https://example.com/a",
            "image_prompt": prompt,
        }, ensure_ascii=False), encoding="utf-8")
        return path

    def status(self, out):
        return json.loads((out / "status.json").read_text(encoding="utf-8"))

    def test_missing_prompt(self):
        inbox = self.write_inbox(prompt="   ")
        out = self.tmp / "out"
        completed = self.run_script(inbox, out, ReadyTimeoutSec=2, GenerateTimeoutSec=5, QwenGen=self.tmp / "missing.py")
        self.assertEqual(completed.returncode, 3, completed.stderr)
        payload = self.status(out)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error_code"], "GENERATION_ERROR")
        self.assertEqual(payload["error_detail"], "缺少提示词")

    def test_service_not_ready(self):
        inbox = self.write_inbox()
        qwen = self.tmp / "qwen_gen.py"
        qwen.write_text("print('should not run')\n", encoding="utf-8")
        out = self.tmp / "out"
        completed = self.run_script(
            inbox,
            out,
            ReadyTimeoutSec=2,
            GenerateTimeoutSec=5,
            QwenGen=qwen,
            StatsUrl="http://127.0.0.1:9/system_stats".replace(":9/", ":59999/"),
        )
        self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
        payload = self.status(out)
        self.assertEqual(payload["error_code"], "SERVICE_NOT_READY")
        self.assertGreaterEqual(payload["elapsed_seconds"], 1)
        self.assertLess(payload["elapsed_seconds"], 30)
        self.assertFalse(qwen.with_name("ran").exists())

    def test_generation_error_and_timeout(self):
        qwen = self.tmp / "qwen_gen.py"
        qwen.write_text("import sys\nsys.stderr.write('boom\\n')\nraise SystemExit(1)\n", encoding="utf-8")
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *_args):
                return

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(httpd.shutdown)
        self.addCleanup(httpd.server_close)
        inbox = self.write_inbox()
        out = self.tmp / "err"
        completed = self.run_script(
            inbox,
            out,
            ReadyTimeoutSec=5,
            GenerateTimeoutSec=30,
            QwenGen=qwen,
            StatsUrl=f"http://127.0.0.1:{port}/system_stats",
            Python="python3",
        )
        self.assertEqual(completed.returncode, 3, completed.stdout + completed.stderr)
        payload = self.status(out)
        self.assertEqual(payload["error_code"], "GENERATION_ERROR")
        self.assertIn("boom", payload["error_detail"])

        slow = self.tmp / "slow.py"
        slow.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
        out2 = self.tmp / "timeout"
        completed = self.run_script(
            inbox,
            out2,
            ReadyTimeoutSec=5,
            GenerateTimeoutSec=2,
            QwenGen=slow,
            StatsUrl=f"http://127.0.0.1:{port}/system_stats",
            Python="python3",
        )
        self.assertEqual(completed.returncode, 4, completed.stdout + completed.stderr)
        payload = self.status(out2)
        self.assertEqual(payload["error_code"], "GENERATION_TIMEOUT")
        self.assertGreaterEqual(payload["elapsed_seconds"], 2)

        png = self.tmp / "tiny.png"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0xf4b85a:s=64x64", "-frames:v", "1", str(png)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        good = self.tmp / "good.py"
        good.write_text(
            "import shutil, sys\n"
            "print('seed: 42')\n"
            f"shutil.copyfile({str(png)!r}, sys.argv[sys.argv.index('--out') + 1])\n",
            encoding="utf-8",
        )
        out3 = self.tmp / "ok"
        completed = self.run_script(
            inbox,
            out3,
            ReadyTimeoutSec=5,
            GenerateTimeoutSec=30,
            QwenGen=good,
            StatsUrl=f"http://127.0.0.1:{port}/system_stats",
            Python="python3",
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        payload = self.status(out3)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["image_file"], "cover.webp")
        self.assertEqual(payload["seed"], 42)
        self.assertTrue((out3 / "cover.webp").is_file())
        self.assertFalse((out3 / ".image_prompt.txt").exists())


if __name__ == "__main__":
    unittest.main()
