#!/usr/bin/env python3
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import publish  # noqa: E402

TZ = publish.TZ
DAY = "2026-12-02"
ORIGIN = "https://blues-yang115.github.io/today-one"
SAMPLE_SOURCE = "https://example.com/sample/today-one-demo"
PREVIOUS_TITLE = "Cursor 正式更名为 Grok Build"
PREVIOUS_SUMMARY = (
    "官方宣布桌面端改名为 Grok Build；Agents Window 已重写，官方称整体更快、更省内存，"
    "约 3 到 10 倍；12 月 7 日起在 Slack、GitHub 等应用里用 @Build 代替 @Cursor。"
)
PREVIOUS_SOURCE = "https://grok.com/news/cursor-is-now-grok-build"
OFFICIAL_DAY = "2027-01-01"
OFFICIAL_TITLE = "Grok 5 开放小范围 beta"
OFFICIAL_SUMMARY = (
    "马斯克说新模型在部分 Tesla/SpaceX 工程基准上超过所有已公开的前沿模型，因此改名 Grok 5，1M 上下文版几天内发布。"
)
OFFICIAL_SOURCE = "https://x.com/elonmusk/status/2138440381725319215"
OFFICIAL_DATE_LABEL = "2027年1月1日 星期五"
RETAINED_DAY = "2026-12-03"
RETAINED_TITLE = "Google 发布 Gemini 4 Live 与 Gemini 4 Live Translate"
RETAINED_SUMMARY = (
    "官方称 Gemini 4 Live 首次出声约 0.39 秒，比 Gemini 3.8 Live 快 3 倍以上，已在 Gemini 应用和 Antigravity 提供；"
    "Gemini 4 Live Translate 同传覆盖 70 多种语言，正在 Google 翻译和 Google Meet 上线。"
)
RETAINED_SOURCE = "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-live-gemini-4-live-translate/"
RETAINED_DATE_LABEL = "2026年12月3日 星期四"
RETAINED_DAY_04 = "2026-12-04"
RETAINED_TITLE_04 = "MiniMax 发布 M4"
RETAINED_SUMMARY_04 = (
    "官方称 MiniMax M4 原生多模态，总参 2.74T、每 token 激活 66B，上下文 100 万 token；"
    "权重将在完成内部和第三方安全评估后开源，官方希望未来几周内完成。"
)
RETAINED_SOURCE_04 = "https://www.minimax.io/blog/m4"
RETAINED_DATE_LABEL_04 = "2026年12月4日 星期五"
RETAINED_DAY_07 = "2026-12-07"
RETAINED_TITLE_07 = "阿里开源 Qwen4-35B-A3B"
RETAINED_SUMMARY_07 = (
    "原生多模态 MoE，总参 35B、激活 3B，100 万上下文，Apache 2.0；官方称量化后可单卡运行。"
)
RETAINED_SOURCE_07 = "https://huggingface.co/Qwen/Qwen4-35B-A3B"
RETAINED_DATE_LABEL_07 = "2026年12月7日 星期一"
RETAINED_DAY_09 = "2026-12-09"
RETAINED_TITLE_09 = "Google DeepMind 发布 Nano Banana 3"
RETAINED_SUMMARY_09 = (
    "主打精确的分步图像编辑，可以只改一个对象、把画面拆成图层、导出透明背景；已进入 Gemini 应用、Search 和 Antigravity。"
)
RETAINED_SOURCE_09 = "https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/"
RETAINED_DATE_LABEL_09 = "2026年12月9日 星期三"
RETAINED_DAY_10 = "2026-12-10"
RETAINED_TITLE_10 = "Claude 推出 Explore"
RETAINED_SUMMARY_10 = (
    "可浏览别人分享的 artifacts 并做成自己的版本；Team/Enterprise 有专属页。"
)
RETAINED_SOURCE_10 = "https://claude.com/resources/articles/explore-artifacts"
RETAINED_DATE_LABEL_10 = "2026年12月10日 星期四"
RETAINED_DAY_11 = "2026-12-11"
RETAINED_TITLE_11 = "Claude Duet 结束研究预览，正式开放"
RETAINED_SUMMARY_11 = (
    "面向 150 多个国家的 Pro、Max、Ultra、Team 开放，不用排队；它会查看邮箱和日历，主动接手任务，还能新建或指挥 Claude Code 会话。"
)
RETAINED_SOURCE_11 = "https://x.com/claudeai/status/2131090969177334183"
RETAINED_DATE_LABEL_11 = "2026年12月11日 星期五"
RETAINED_DAY_14 = "2026-12-14"
RETAINED_TITLE_14 = "OpenAI 发布 GPT-6.3 Astra"
RETAINED_SUMMARY_14 = (
    "新旗舰模型，首次原生理解音频和视频，新增可对一个请求连续工作数小时的 Persistent mode；Plus、Pro、Business 的用量是 GPT-6.2 Astra 的 3 倍，API 价格不变。"
)
RETAINED_SOURCE_14 = "https://openai.com/index/introducing-gpt-6-3-astra"
RETAINED_DATE_LABEL_14 = "2026年12月14日 星期一"
RETAINED_DAY_15 = "2026-12-15"
RETAINED_TITLE_15 = "OpenAI 推出 Skydive"
RETAINED_SUMMARY_15 = (
    "用语音或文字实时操控 Mac，官方称比原有 computer use 快 10 倍以上；先在 macOS 向 Pro 和 Business Premium 用户推出。"
)
RETAINED_SOURCE_15 = "https://openai.com/index/meet-skydive/"
RETAINED_DATE_LABEL_15 = "2026年12月15日 星期二"
RETAINED_DAY_16 = "2026-12-16"
RETAINED_TITLE_16 = "国行 Apple 智能上线，接入千问"
RETAINED_SUMMARY_16 = (
    "随 iOS 27.3 等更新推出，可在 Siri、写作工具和视觉智能中使用千问。"
)
RETAINED_SOURCE_16 = "https://www.apple.com.cn/newsroom/2026/12/apple-intelligence-features-are-available-to-users-in-china/"
RETAINED_DATE_LABEL_16 = "2026年12月16日 星期三"
RETAINED_DAY_17 = "2026-12-17"
RETAINED_TITLE_17 = "Google 发布 Gemini Titanium"
RETAINED_SUMMARY_17 = (
    "网络安全专用前沿模型，官方称在 Chromium 中发现的已验证漏洞是同类竞品的 5 倍（含 140 个未知漏洞），只向经审查的伙伴开放。"
)
RETAINED_SOURCE_17 = "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-titanium-frontier-cyber-defense/"
RETAINED_DATE_LABEL_17 = "2026年12月17日 星期四"
RETAINED_DAY_18 = "2026-12-18"
RETAINED_TITLE_18 = "Anthropic 发布 Claude Conjectures"
RETAINED_SUMMARY_18 = (
    "Anthropic 公开数百条由 Claude agent 提出的生物学猜想，并提供最高 1 亿美元资助供科学家验证。"
)
RETAINED_SOURCE_18 = "https://x.com/AnthropicAI/status/2133613460378243115"
RETAINED_DATE_LABEL_18 = "2026年12月18日 星期五"
RETAINED_DAY_21 = "2026-12-21"
RETAINED_TITLE_21 = "OpenAI 发布 GPT-Live-1.2"
RETAINED_SUMMARY_21 = (
    "语音模型可同时听、说、看，支持实时视频和手机屏幕共享；付费档的 ChatGPT 和 Codex 语音默认改用它。"
)
RETAINED_SOURCE_21 = "https://x.com/OpenAI/status/2133960979360985268"
RETAINED_DATE_LABEL_21 = "2026年12月21日 星期一"
RETAINED_DAY_22 = "2026-12-22"
RETAINED_TITLE_22 = "Anthropic 发布 Claude Opus 5.6 与 Sonnet 5.6"
RETAINED_SUMMARY_22 = (
    "两款新模型在编程、分析和设计上更强，并加强了高风险领域的防护；到太平洋时间 1 月 3 日 16:00 前，符合条件的付费订阅用户自动获得最高 2 倍用量。"
)
RETAINED_SOURCE_22 = "https://x.com/claudeai/status/2135097185549070631"
RETAINED_DATE_LABEL_22 = "2026年12月22日 星期二"
RETAINED_DAY_23 = "2026-12-23"
RETAINED_TITLE_23 = "Mistral 成立 Mistral Discovery 开放科研团队"
RETAINED_SUMMARY_23 = (
    "Mistral 新团队主打用开放方式做加速科学研究的 AI，并指出少数公司垄断了科学家获取前沿模型的渠道。"
)
RETAINED_SOURCE_23 = "https://x.com/MistralAI/status/2135411818650534072"
RETAINED_DATE_LABEL_23 = "2026年12月23日 星期三"
RETAINED_DAY_24 = "2026-12-24"
RETAINED_TITLE_24 = "Boris Cherny 分享 12 条 Claude Code 工作流"
RETAINED_SUMMARY_24 = (
    "Claude Code 作者说他 95% 的任务在 Projects 云端运行，全部开启 Auto Mode，用 Routines 定时维护并由 Claude 自动审 PR，还建议删掉多余的 CLAUDE.md 脚手架。"
)
RETAINED_SOURCE_24 = "https://x.com/bcherny/status/2135821781680509089"
RETAINED_DATE_LABEL_24 = "2026年12月24日 星期四"
RETAINED_DAY_25 = "2026-12-25"
RETAINED_TITLE_25 = "Mistral 升级 Vibe Harness"
RETAINED_SUMMARY_25 = (
    "Mistral 5 发布一周后，只改进编码 Agent 的运行框架，Coding Agent Index 跑分就从 Nano 的 31 分升到 42 分，Flash 从 43 分升到 47 分。"
)
RETAINED_SOURCE_25 = "https://x.com/MistralAI/status/2136113685974421903"
RETAINED_DATE_LABEL_25 = "2026年12月25日 星期五"
RETAINED_DAY_28 = "2026-12-28"
RETAINED_TITLE_28 = "Google AI Studio 可以从任意编码 Agent 部署"
RETAINED_SUMMARY_28 = (
    "Logan Kilpatrick 预告，很快可以从 Antigravity、Codex、Claude Code、Open Code 等编码 Agent 免费直接部署到 AI Studio，目前还在早期测试。"
)
RETAINED_SOURCE_28 = "https://x.com/OfficialLoganK/status/2137237622418530322"
RETAINED_DATE_LABEL_28 = "2026年12月28日 星期一"
RETAINED_DAY_29 = "2026-12-29"
RETAINED_TITLE_29 = "Codex Cloud 能在 iPhone 上开发 iOS 应用"
RETAINED_SUMMARY_29 = (
    "用户描述想要的 App，聊天旁边就有实时预览，预览无需配置 Xcode，Plus、Pro、Business 都能用。"
)
RETAINED_SOURCE_29 = "https://x.com/OpenAIDevs/status/2137619257206976604"
RETAINED_DATE_LABEL_29 = "2026年12月29日 星期二"
RETAINED_DAY_30 = "2026-12-30"
RETAINED_TITLE_30 = "面壁智能开源 MiniCPM-o 5.5"
RETAINED_SUMMARY_30 = (
    "这是一个 35B-A3B 全双工模型，可以同时听、看、说，还能调用工具。"
)
RETAINED_SOURCE_30 = "https://x.com/OpenBMB/status/2137930266375340216"
RETAINED_DATE_LABEL_30 = "2026年12月30日 星期三"
RETAINED_DAY_31 = "2026-12-31"
RETAINED_TITLE_31 = "阿里发布 Qwen-Image-3.5"
RETAINED_SUMMARY_31 = (
    "这是一款图像生成和编辑模型，阿里称连续改图 100 多轮细节不变，一次最多可用 10 张参考图。"
)
RETAINED_SOURCE_31 = "https://x.com/Alibaba_Qwen/status/2138184689110405281"
RETAINED_DATE_LABEL_31 = "2026年12月31日 星期四"
SHARE = f"{ORIGIN}/cards/{DAY}/"
OFFICIAL_SHARE = f"{ORIGIN}/cards/{OFFICIAL_DAY}/"
FORBIDDEN = (
    "8188",
    "127.0.0.1",
    "DESKTOP-H24FF1A",
    "ComfyUI",
    "qwen_gen",
    "D:\\",
    "D:/",
    "/workspace/team",
    "MACHINE_UNREACHABLE",
    "SERVICE_NOT_READY",
    "GENERATION_ERROR",
    "GENERATION_TIMEOUT",
    "SYNC_FAILED",
    "缺少提示词",
    "role=\"alert\"",
    "preview-note",
)


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_startendtag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


def parse(html):
    page = Page()
    page.feed(html)
    return page


def meta_map(page):
    found = {}
    for tag, attrs in page.tags:
        if tag != "meta":
            continue
        key = attrs.get("property") or attrs.get("name")
        if key:
            found[key] = attrs.get("content")
    return found


class FixtureTransport:
    def __init__(self, status=None, image=None, sync_error=None, online=True, unreachable=None, detail="fixture"):
        self.status = status
        self.image = image
        self.sync_error = sync_error
        self.online = online
        self.unreachable = unreachable
        self.detail = detail
        self.generate_calls = 0

    def probe(self):
        return publish.ProbeResult(self.online, self.detail)

    def generate(self, inbox_path, out_dir):
        self.generate_calls += 1
        if self.unreachable:
            raise publish.UnreachableError(self.unreachable)
        if self.sync_error:
            raise publish.SyncError(self.sync_error)
        out_dir.mkdir(parents=True, exist_ok=True)
        if self.status is not None:
            (out_dir / "status.json").write_text(
                json.dumps(self.status, ensure_ascii=False),
                encoding="utf-8",
            )
        if self.image is not None and self.status and self.status.get("image_file"):
            shutil.copyfile(self.image, out_dir / self.status["image_file"])


class PublishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image_dir = Path(tempfile.mkdtemp(prefix="today-one-img-"))
        cls.image = cls.image_dir / "dot.jpg"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0xf4b85a:s=8x8",
                "-frames:v", "1", str(cls.image),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.image_dir, ignore_errors=True)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="today-one-test-"))
        self.inbox = self.tmp / "inbox.json"
        self.site = self.tmp / "site"
        self.data = self.tmp / "data"
        self.logs = self.tmp / "logs"
        self.write_inbox()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_inbox(self, **overrides):
        payload = {
            "date": DAY,
            "title": "示例：小模型也能把长纪要收成一页要点",
            "summary": "示例文案，并非真实报道。它把「先压缩再提问」讲清楚了，适合先花两分钟看方法。",
            "source_url": SAMPLE_SOURCE,
            "image_prompt": "A quiet desk with blank paper.",
        }
        payload.update(overrides)
        self.inbox.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return payload

    def publish(self, transport=None, **kwargs):
        kwargs.setdefault("now", datetime(2026, 12, 2, 9, 15, tzinfo=TZ))
        kwargs.setdefault("write_team_log", False)
        return publish.publish_one(
            self.inbox,
            transport=transport,
            site_dir=self.site,
            data_dir=self.data,
            logs_dir=self.logs,
            template_dir=ROOT / "template",
            **kwargs,
        )

    def pages(self):
        index = (self.site / "index.html").read_text(encoding="utf-8")
        dated = (self.site / "cards" / DAY / "index.html").read_text(encoding="utf-8")
        return index, dated

    def assert_public_clean(self, html, share=SHARE):
        for token in FORBIDDEN:
            self.assertNotIn(token, html, token)
        self.assertIn(share, html)
        self.assertNotIn('href="/"', html)

    def assert_share_targets_dated_card(self, html, source_url=SAMPLE_SOURCE, share=SHARE):
        page = parse(html)
        root = next(attrs for tag, attrs in page.tags if tag == "html")
        self.assertEqual(root["data-share-url"], share)
        self.assertTrue(root["data-share-title"].endswith("· 今日一条"))
        metas = meta_map(page)
        self.assertEqual(metas["og:url"], share)
        self.assertEqual(metas["og:type"], "article")
        self.assertEqual(metas["twitter:card"], "summary_large_image")
        self.assertEqual(metas["theme-color"], "#FFF8F1")
        canonical = next(attrs["href"] for tag, attrs in page.tags if tag == "link" and attrs.get("rel") == "canonical")
        self.assertEqual(canonical, share)
        self.assertNotEqual(root["data-share-url"], ORIGIN + "/")
        headings = [tag for tag, _attrs in page.tags if tag == "h1"]
        self.assertEqual(headings, ["h1"])
        link = next(attrs for tag, attrs in page.tags if tag == "a")
        self.assertEqual(link["target"], "_blank")
        self.assertIn("noopener", link["rel"])
        self.assertIn("noreferrer", link["rel"])
        self.assertEqual(link["href"], source_url)
        buttons = [attrs for tag, attrs in page.tags if tag == "button"]
        self.assertTrue(any("data-share" in attrs for attrs in buttons))
        self.assertTrue(any("data-copy" in attrs for attrs in buttons))
        self.assertTrue(all(attrs.get("type") == "button" for attrs in buttons))

    def test_weekday_uses_shanghai_calendar(self):
        self.assertEqual(publish.format_date_label(datetime(2026, 12, 2).date()), "2026年12月2日 星期三")
        self.assertEqual(publish.format_date_label(datetime(2026, 12, 1).date()), "2026年12月1日 星期二")
        self.assertEqual(publish.format_date_label(datetime(2026, 12, 3).date()), "2026年12月3日 星期四")

    def test_offline_publishes_immediately(self):
        class Sleepy:
            def probe(self):
                return publish.ProbeResult(False, "电脑离线")

            def generate(self, inbox_path, out_dir):
                time.sleep(30)
                raise AssertionError("offline publish must not generate")

        started = time.monotonic()
        log = self.publish(Sleepy())
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(log["error_code"], "MACHINE_UNREACHABLE")
        self.assertEqual(log["machine_online"], False)
        self.assertEqual(log["elapsed_seconds"], 0)
        self.assertEqual(log["card_url"], SHARE)
        self.assertEqual(log["inbox_path"], f"inbox/{DAY}.json")
        index, dated = self.pages()
        for html in (index, dated):
            self.assertIn("今日暂无配图：电脑未开机", html)
            self.assertIn("card--degraded", html)
            self.assertIn("card__cover--degraded", html)
            self.assert_public_clean(html)
            self.assert_share_targets_dated_card(html)
            self.assertIn("2026年12月2日 星期三", html)
        self.assertIn('src="assets/degraded-placeholder.svg"', index)
        self.assertIn('src="../../assets/degraded-placeholder.svg"', dated)
        self.assertIn(f"{ORIGIN}/og-default.webp", index)
        data = json.loads((self.data / f"{DAY}.json").read_text(encoding="utf-8"))
        self.assertEqual(data["image_status"], "degraded")
        self.assertEqual(data["degraded_reason"], "电脑未开机")
        self.assertIsNone(data["image"])
        self.assertFalse((self.site / "cards" / DAY / "cover.jpg").exists())
        self.assertFalse((self.site / "cards" / DAY / "cover.webp").exists())

    def test_each_degraded_reason(self):
        cases = [
            ("SERVICE_NOT_READY", "生图服务未就绪", 90, "status_str=error"),
            ("GENERATION_ERROR", "配图生成失败", 3, "sampler exploded"),
            ("GENERATION_TIMEOUT", "配图生成超时", 1800, "waited"),
            ("SYNC_FAILED", "图片同步失败", None, "copy failed: disk full"),
        ]
        for code, reason, elapsed, detail in cases:
            with self.subTest(code=code):
                shutil.rmtree(self.site, ignore_errors=True)
                shutil.rmtree(self.data, ignore_errors=True)
                shutil.rmtree(self.logs, ignore_errors=True)
                if code == "SYNC_FAILED":
                    transport = FixtureTransport(sync_error=detail)
                else:
                    transport = FixtureTransport(status={
                        "date": DAY,
                        "ok": False,
                        "image_file": None,
                        "elapsed_seconds": elapsed,
                        "seed": 7,
                        "error_code": code,
                        "error_detail": detail,
                    })
                log = self.publish(transport)
                self.assertEqual(log["error_code"], code)
                self.assertEqual(log["error_detail"], detail)
                self.assertEqual(log["machine_online"], True)
                self.assertEqual(transport.generate_calls, 1)
                html = (self.site / "cards" / DAY / "index.html").read_text(encoding="utf-8")
                self.assertIn(f"今日暂无配图：{reason}", html)
                self.assertNotIn(detail, html)
                self.assert_public_clean(html)
                self.assert_share_targets_dated_card(html)
                data = json.loads((self.data / f"{DAY}.json").read_text(encoding="utf-8"))
                self.assertEqual(data["degraded_reason"], reason)
                self.assertEqual(data["image_status"], "degraded")

    def test_success_copies_image_and_keeps_square_markup(self):
        transport = FixtureTransport(
            status={
                "date": DAY,
                "ok": True,
                "image_file": "cover.jpg",
                "elapsed_seconds": 24,
                "seed": 12345,
                "error_code": None,
                "error_detail": None,
            },
            image=self.image,
        )
        log = self.publish(transport)
        self.assertEqual(log["image_status"], "ok")
        self.assertIsNone(log["error_code"])
        self.assertEqual(log["seed"], 12345)
        self.assertEqual(log["elapsed_seconds"], 24)
        cover = self.site / "cards" / DAY / "cover.jpg"
        self.assertTrue(cover.is_file())
        index, dated = self.pages()
        self.assertIn("card--ok", dated)
        self.assertNotIn("今日暂无配图", dated)
        self.assertIn('alt="当日配图：示例：小模型也能把长纪要收成一页要点"', dated)
        self.assertIn('src="cover.jpg"', dated)
        self.assertIn(f'src="cards/{DAY}/cover.jpg"', index)
        self.assertIn(f"{ORIGIN}/cards/{DAY}/cover.jpg", dated)
        self.assert_share_targets_dated_card(index)
        self.assert_share_targets_dated_card(dated)
        self.assertEqual(
            parse(index).tags[0][1]["data-share-url"],
            parse(dated).tags[0][1]["data-share-url"],
        )
        css = (self.site / "card.css").read_text(encoding="utf-8")
        self.assertEqual(css.count("aspect-ratio:"), 1)
        self.assertIn("aspect-ratio: 1 / 1", css)
        self.assertIn("--accent-deep: #B5521F", css)
        self.assertIn("--card-max: 420px", css)

    def test_ok_status_without_image_is_sync_failed(self):
        transport = FixtureTransport(status={
            "date": DAY,
            "ok": True,
            "image_file": "cover.webp",
            "elapsed_seconds": 10,
            "seed": None,
            "error_code": None,
            "error_detail": None,
        })
        log = self.publish(transport)
        self.assertEqual(log["error_code"], "SYNC_FAILED")
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertIn("今日暂无配图：图片同步失败", html)

    def test_missing_prompt_does_not_call_machine(self):
        self.write_inbox(image_prompt="  ")
        transport = FixtureTransport(online=True)
        log = self.publish(transport)
        self.assertEqual(transport.generate_calls, 0)
        self.assertEqual(log["error_code"], "GENERATION_ERROR")
        self.assertEqual(log["error_detail"], "缺少提示词")
        self.assertIsNone(log["machine_online"])
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertIn("今日暂无配图：配图生成失败", html)
        self.assertNotIn("缺少提示词", html)
        self.assertNotIn("A quiet desk", html)

    def test_prompt_is_not_published(self):
        secret = "Absolutely no text, letters, numbers"
        self.write_inbox(image_prompt=secret)
        self.publish(FixtureTransport(online=False, detail="离线"))
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertNotIn(secret, html)
        data = (self.data / f"{DAY}.json").read_text(encoding="utf-8")
        self.assertNotIn(secret, data)

    def test_html_is_escaped(self):
        self.write_inbox(title='<img src=x onerror="alert(1)">')
        self.publish(FixtureTransport(online=False, detail="离线"))
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<img src=x", html)
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", html)

    def test_rejects_non_http_source(self):
        self.write_inbox(source_url="javascript:alert(1)")
        with self.assertRaises(publish.PublishError):
            self.publish(FixtureTransport(online=False))
        self.assertFalse((self.site / "index.html").exists())

    def test_bridge_ping_timeout_is_short(self):
        bridge = self.tmp / "bridge.sh"
        bridge.write_text("#!/bin/sh\nsleep 30\n", encoding="utf-8")
        bridge.chmod(bridge.stat().st_mode | stat.S_IEXEC)
        transport = publish.BridgeTransport(bridge, probe_timeout=1)
        started = time.monotonic()
        result = transport.probe()
        self.assertLess(time.monotonic() - started, 5)
        self.assertFalse(result.online)
        started = time.monotonic()
        log = self.publish(transport)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(log["error_code"], "MACHINE_UNREACHABLE")
        self.assertEqual(log["elapsed_seconds"], 0)

    def test_local_transport_without_script_is_offline(self):
        transport = publish.LocalScriptTransport(
            script=self.tmp / "missing.ps1",
            powershell="no-such-powershell",
        )
        result = transport.probe()
        self.assertFalse(result.online)
        log = self.publish(transport)
        self.assertEqual(log["error_code"], "MACHINE_UNREACHABLE")
        self.assertEqual(log["elapsed_seconds"], 0)

    def test_publish_script_does_not_call_the_image_service(self):
        source = (ROOT / "scripts" / "publish.py").read_text(encoding="utf-8")
        self.assertNotIn("8188", source)
        self.assertNotIn("127.0.0.1", source)
        self.assertNotIn("urlopen", source)
        self.assertNotIn("requests", source)

    def test_square_cover_rule_is_shared(self):
        css = (ROOT / "template" / "card.css").read_text(encoding="utf-8")
        self.assertEqual(css.count("aspect-ratio:"), 1)
        self.assertNotIn(".preview-note", css)
        self.assertNotIn("fonts.googleapis", css)
        js = (ROOT / "template" / "card.js").read_text(encoding="utf-8")
        self.assertNotIn("fonts.googleapis", js)

    def test_share_script(self):
        completed = subprocess.run(
            ["node", str(ROOT / "tests" / "test_share.js")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_design_sample_fixtures(self):
        inbox = json.loads((ROOT / "examples" / "inbox" / f"{DAY}.json").read_text(encoding="utf-8"))
        self.assertEqual(inbox["source_url"], SAMPLE_SOURCE)
        self.assertIn("示例", inbox["title"])
        degraded = (ROOT / "examples" / "preview-degraded" / "index.html").read_text(encoding="utf-8")
        degraded_dated = (ROOT / "examples" / "preview-degraded" / "cards" / DAY / "index.html").read_text(encoding="utf-8")
        for html in (degraded, degraded_dated):
            self.assertIn("今日暂无配图：电脑未开机", html)
            self.assertIn("card--degraded", html)
            self.assertIn("示例：小模型也能把长纪要收成一页要点", html)
            self.assert_share_targets_dated_card(html, SAMPLE_SOURCE)
            self.assert_public_clean(html)

    def test_published_official_card(self):
        index = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        dated = (ROOT / "site" / "cards" / OFFICIAL_DAY / "index.html").read_text(encoding="utf-8")
        previous = (ROOT / "site" / "cards" / DAY / "index.html").read_text(encoding="utf-8")
        data = json.loads((ROOT / "data" / f"{OFFICIAL_DAY}.json").read_text(encoding="utf-8"))
        previous_data = json.loads((ROOT / "data" / f"{DAY}.json").read_text(encoding="utf-8"))
        self.assertEqual(data["title"], OFFICIAL_TITLE)
        self.assertEqual(data["summary"], OFFICIAL_SUMMARY)
        self.assertEqual(data["source_url"], OFFICIAL_SOURCE)
        self.assertEqual(data["image"], "cover.webp")
        self.assertEqual(data["image_status"], "ok")
        self.assertIsNone(data["degraded_reason"])
        self.assertNotIn("image_prompt", data)
        self.assertNotEqual(data["source_url"], SAMPLE_SOURCE)
        self.assertNotIn("100 万上下文，官方称开放权重随后放出", data["summary"])
        for html in (index, dated):
            self.assertIn("card--ok", html)
            self.assertIn(OFFICIAL_DATE_LABEL, html)
            self.assertIn(OFFICIAL_TITLE, html)
            self.assertIn(OFFICIAL_SUMMARY, html)
            self.assertNotIn(SAMPLE_SOURCE, html)
            self.assert_share_targets_dated_card(html, OFFICIAL_SOURCE, share=OFFICIAL_SHARE)
            self.assert_public_clean(html, share=OFFICIAL_SHARE)
        self.assertIn(PREVIOUS_TITLE, previous)
        self.assertIn("2026年12月2日 星期三", previous)
        self.assertEqual(previous_data["title"], PREVIOUS_TITLE)
        self.assertEqual(previous_data["summary"], PREVIOUS_SUMMARY)
        self.assertEqual(previous_data["source_url"], PREVIOUS_SOURCE)
        retained = (ROOT / "site" / "cards" / RETAINED_DAY / "index.html").read_text(encoding="utf-8")
        retained_data = json.loads((ROOT / "data" / f"{RETAINED_DAY}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE, retained)
        self.assertIn(RETAINED_DATE_LABEL, retained)
        self.assertEqual(retained_data["title"], RETAINED_TITLE)
        self.assertEqual(retained_data["summary"], RETAINED_SUMMARY)
        self.assertEqual(retained_data["source_url"], RETAINED_SOURCE)
        retained04 = (ROOT / "site" / "cards" / RETAINED_DAY_04 / "index.html").read_text(encoding="utf-8")
        retained04_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_04}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_04, retained04)
        self.assertIn(RETAINED_DATE_LABEL_04, retained04)
        self.assertEqual(retained04_data["title"], RETAINED_TITLE_04)
        self.assertEqual(retained04_data["summary"], RETAINED_SUMMARY_04)
        self.assertEqual(retained04_data["source_url"], RETAINED_SOURCE_04)
        retained07 = (ROOT / "site" / "cards" / RETAINED_DAY_07 / "index.html").read_text(encoding="utf-8")
        retained07_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_07}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_07, retained07)
        self.assertIn(RETAINED_DATE_LABEL_07, retained07)
        self.assertEqual(retained07_data["title"], RETAINED_TITLE_07)
        self.assertEqual(retained07_data["summary"], RETAINED_SUMMARY_07)
        self.assertEqual(retained07_data["source_url"], RETAINED_SOURCE_07)
        retained09 = (ROOT / "site" / "cards" / RETAINED_DAY_09 / "index.html").read_text(encoding="utf-8")
        retained09_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_09}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_09, retained09)
        self.assertIn(RETAINED_DATE_LABEL_09, retained09)
        self.assertEqual(retained09_data["title"], RETAINED_TITLE_09)
        self.assertEqual(retained09_data["summary"], RETAINED_SUMMARY_09)
        self.assertEqual(retained09_data["source_url"], RETAINED_SOURCE_09)
        retained10 = (ROOT / "site" / "cards" / RETAINED_DAY_10 / "index.html").read_text(encoding="utf-8")
        retained10_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_10}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_10, retained10)
        self.assertIn(RETAINED_DATE_LABEL_10, retained10)
        self.assertEqual(retained10_data["title"], RETAINED_TITLE_10)
        self.assertEqual(retained10_data["summary"], RETAINED_SUMMARY_10)
        self.assertEqual(retained10_data["source_url"], RETAINED_SOURCE_10)
        retained11 = (ROOT / "site" / "cards" / RETAINED_DAY_11 / "index.html").read_text(encoding="utf-8")
        retained11_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_11}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_11, retained11)
        self.assertIn(RETAINED_DATE_LABEL_11, retained11)
        self.assertEqual(retained11_data["title"], RETAINED_TITLE_11)
        self.assertEqual(retained11_data["summary"], RETAINED_SUMMARY_11)
        self.assertEqual(retained11_data["source_url"], RETAINED_SOURCE_11)
        retained14 = (ROOT / "site" / "cards" / RETAINED_DAY_14 / "index.html").read_text(encoding="utf-8")
        retained14_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_14}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_14, retained14)
        self.assertIn(RETAINED_DATE_LABEL_14, retained14)
        self.assertEqual(retained14_data["title"], RETAINED_TITLE_14)
        self.assertEqual(retained14_data["summary"], RETAINED_SUMMARY_14)
        self.assertEqual(retained14_data["source_url"], RETAINED_SOURCE_14)
        retained15 = (ROOT / "site" / "cards" / RETAINED_DAY_15 / "index.html").read_text(encoding="utf-8")
        retained15_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_15}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_15, retained15)
        self.assertIn(RETAINED_DATE_LABEL_15, retained15)
        self.assertEqual(retained15_data["title"], RETAINED_TITLE_15)
        self.assertEqual(retained15_data["summary"], RETAINED_SUMMARY_15)
        self.assertEqual(retained15_data["source_url"], RETAINED_SOURCE_15)
        retained16 = (ROOT / "site" / "cards" / RETAINED_DAY_16 / "index.html").read_text(encoding="utf-8")
        retained16_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_16}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_16, retained16)
        self.assertIn(RETAINED_DATE_LABEL_16, retained16)
        self.assertEqual(retained16_data["title"], RETAINED_TITLE_16)
        self.assertEqual(retained16_data["summary"], RETAINED_SUMMARY_16)
        self.assertEqual(retained16_data["source_url"], RETAINED_SOURCE_16)
        retained17 = (ROOT / "site" / "cards" / RETAINED_DAY_17 / "index.html").read_text(encoding="utf-8")
        retained17_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_17}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_17, retained17)
        self.assertIn(RETAINED_DATE_LABEL_17, retained17)
        self.assertEqual(retained17_data["title"], RETAINED_TITLE_17)
        self.assertEqual(retained17_data["summary"], RETAINED_SUMMARY_17)
        self.assertEqual(retained17_data["source_url"], RETAINED_SOURCE_17)
        retained18 = (ROOT / "site" / "cards" / RETAINED_DAY_18 / "index.html").read_text(encoding="utf-8")
        retained18_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_18}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_18, retained18)
        self.assertIn(RETAINED_DATE_LABEL_18, retained18)
        self.assertEqual(retained18_data["title"], RETAINED_TITLE_18)
        self.assertEqual(retained18_data["summary"], RETAINED_SUMMARY_18)
        self.assertEqual(retained18_data["source_url"], RETAINED_SOURCE_18)
        retained21 = (ROOT / "site" / "cards" / RETAINED_DAY_21 / "index.html").read_text(encoding="utf-8")
        retained21_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_21}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_21, retained21)
        self.assertIn(RETAINED_DATE_LABEL_21, retained21)
        self.assertEqual(retained21_data["title"], RETAINED_TITLE_21)
        self.assertEqual(retained21_data["summary"], RETAINED_SUMMARY_21)
        self.assertEqual(retained21_data["source_url"], RETAINED_SOURCE_21)
        retained22 = (ROOT / "site" / "cards" / RETAINED_DAY_22 / "index.html").read_text(encoding="utf-8")
        retained22_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_22}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_22, retained22)
        self.assertIn(RETAINED_DATE_LABEL_22, retained22)
        self.assertEqual(retained22_data["title"], RETAINED_TITLE_22)
        self.assertEqual(retained22_data["summary"], RETAINED_SUMMARY_22)
        self.assertEqual(retained22_data["source_url"], RETAINED_SOURCE_22)
        retained23 = (ROOT / "site" / "cards" / RETAINED_DAY_23 / "index.html").read_text(encoding="utf-8")
        retained23_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_23}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_23, retained23)
        self.assertIn(RETAINED_DATE_LABEL_23, retained23)
        self.assertEqual(retained23_data["title"], RETAINED_TITLE_23)
        self.assertEqual(retained23_data["summary"], RETAINED_SUMMARY_23)
        self.assertEqual(retained23_data["source_url"], RETAINED_SOURCE_23)
        retained24 = (ROOT / "site" / "cards" / RETAINED_DAY_24 / "index.html").read_text(encoding="utf-8")
        retained24_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_24}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_24, retained24)
        self.assertIn(RETAINED_DATE_LABEL_24, retained24)
        self.assertEqual(retained24_data["title"], RETAINED_TITLE_24)
        self.assertEqual(retained24_data["summary"], RETAINED_SUMMARY_24)
        self.assertEqual(retained24_data["source_url"], RETAINED_SOURCE_24)
        retained25 = (ROOT / "site" / "cards" / RETAINED_DAY_25 / "index.html").read_text(encoding="utf-8")
        retained25_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_25}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_25, retained25)
        self.assertIn(RETAINED_DATE_LABEL_25, retained25)
        self.assertEqual(retained25_data["title"], RETAINED_TITLE_25)
        self.assertEqual(retained25_data["summary"], RETAINED_SUMMARY_25)
        self.assertEqual(retained25_data["source_url"], RETAINED_SOURCE_25)
        retained28 = (ROOT / "site" / "cards" / RETAINED_DAY_28 / "index.html").read_text(encoding="utf-8")
        retained28_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_28}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_28, retained28)
        self.assertIn(RETAINED_DATE_LABEL_28, retained28)
        self.assertEqual(retained28_data["title"], RETAINED_TITLE_28)
        self.assertEqual(retained28_data["summary"], RETAINED_SUMMARY_28)
        self.assertEqual(retained28_data["source_url"], RETAINED_SOURCE_28)
        retained29 = (ROOT / "site" / "cards" / RETAINED_DAY_29 / "index.html").read_text(encoding="utf-8")
        retained29_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_29}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_29, retained29)
        self.assertIn(RETAINED_DATE_LABEL_29, retained29)
        self.assertEqual(retained29_data["title"], RETAINED_TITLE_29)
        self.assertEqual(retained29_data["summary"], RETAINED_SUMMARY_29)
        self.assertEqual(retained29_data["source_url"], RETAINED_SOURCE_29)
        retained30 = (ROOT / "site" / "cards" / RETAINED_DAY_30 / "index.html").read_text(encoding="utf-8")
        retained30_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_30}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_30, retained30)
        self.assertIn(RETAINED_DATE_LABEL_30, retained30)
        self.assertEqual(retained30_data["title"], RETAINED_TITLE_30)
        self.assertEqual(retained30_data["summary"], RETAINED_SUMMARY_30)
        self.assertEqual(retained30_data["source_url"], RETAINED_SOURCE_30)
        retained31 = (ROOT / "site" / "cards" / RETAINED_DAY_31 / "index.html").read_text(encoding="utf-8")
        retained31_data = json.loads((ROOT / "data" / f"{RETAINED_DAY_31}.json").read_text(encoding="utf-8"))
        self.assertIn(RETAINED_TITLE_31, retained31)
        self.assertIn(RETAINED_DATE_LABEL_31, retained31)
        self.assertEqual(retained31_data["title"], RETAINED_TITLE_31)
        self.assertEqual(retained31_data["summary"], RETAINED_SUMMARY_31)
        self.assertEqual(retained31_data["source_url"], RETAINED_SOURCE_31)
        cover = ROOT / "site" / "cards" / OFFICIAL_DAY / "cover.webp"
        previous_cover = ROOT / "site" / "cards" / DAY / "cover.webp"
        retained_cover = ROOT / "site" / "cards" / RETAINED_DAY / "cover.webp"
        retained04_cover = ROOT / "site" / "cards" / RETAINED_DAY_04 / "cover.webp"
        retained07_cover = ROOT / "site" / "cards" / RETAINED_DAY_07 / "cover.webp"
        retained09_cover = ROOT / "site" / "cards" / RETAINED_DAY_09 / "cover.webp"
        retained10_cover = ROOT / "site" / "cards" / RETAINED_DAY_10 / "cover.webp"
        retained11_cover = ROOT / "site" / "cards" / RETAINED_DAY_11 / "cover.webp"
        retained14_cover = ROOT / "site" / "cards" / RETAINED_DAY_14 / "cover.webp"
        retained15_cover = ROOT / "site" / "cards" / RETAINED_DAY_15 / "cover.webp"
        retained16_cover = ROOT / "site" / "cards" / RETAINED_DAY_16 / "cover.webp"
        retained17_cover = ROOT / "site" / "cards" / RETAINED_DAY_17 / "cover.webp"
        retained18_cover = ROOT / "site" / "cards" / RETAINED_DAY_18 / "cover.webp"
        retained21_cover = ROOT / "site" / "cards" / RETAINED_DAY_21 / "cover.webp"
        retained22_cover = ROOT / "site" / "cards" / RETAINED_DAY_22 / "cover.webp"
        retained23_cover = ROOT / "site" / "cards" / RETAINED_DAY_23 / "cover.webp"
        retained24_cover = ROOT / "site" / "cards" / RETAINED_DAY_24 / "cover.webp"
        retained25_cover = ROOT / "site" / "cards" / RETAINED_DAY_25 / "cover.webp"
        retained28_cover = ROOT / "site" / "cards" / RETAINED_DAY_28 / "cover.webp"
        retained29_cover = ROOT / "site" / "cards" / RETAINED_DAY_29 / "cover.webp"
        retained30_cover = ROOT / "site" / "cards" / RETAINED_DAY_30 / "cover.webp"
        retained31_cover = ROOT / "site" / "cards" / RETAINED_DAY_31 / "cover.webp"
        og = ROOT / "site" / "og-default.webp"
        self.assertTrue(cover.is_file())
        self.assertTrue(cover.read_bytes().startswith(b"RIFF"))
        self.assertIn(b"WEBP", cover.read_bytes()[:16])
        self.assertTrue(previous_cover.is_file())
        self.assertTrue(retained_cover.is_file())
        self.assertTrue(retained04_cover.is_file())
        self.assertTrue(retained07_cover.is_file())
        self.assertTrue(retained09_cover.is_file())
        self.assertTrue(retained10_cover.is_file())
        self.assertTrue(retained11_cover.is_file())
        self.assertTrue(retained14_cover.is_file())
        self.assertTrue(retained15_cover.is_file())
        self.assertTrue(retained16_cover.is_file())
        self.assertTrue(retained17_cover.is_file())
        self.assertTrue(retained18_cover.is_file())
        self.assertTrue(retained21_cover.is_file())
        self.assertTrue(retained22_cover.is_file())
        self.assertTrue(retained23_cover.is_file())
        self.assertTrue(retained24_cover.is_file())
        self.assertTrue(retained25_cover.is_file())
        self.assertTrue(retained28_cover.is_file())
        self.assertTrue(retained29_cover.is_file())
        self.assertTrue(retained30_cover.is_file())
        self.assertTrue(retained31_cover.is_file())
        self.assertTrue(og.read_bytes().startswith(b"RIFF"))
        log = json.loads((ROOT / "logs" / f"{OFFICIAL_DAY}.json").read_text(encoding="utf-8"))
        self.assertNotIn("sample", log)
        self.assertEqual(log["image_status"], "ok")
        self.assertIsNone(log["error_code"])
        self.assertEqual(log["card_url"], OFFICIAL_SHARE)
        self.assertEqual(log["inbox_path"], f"inbox/{OFFICIAL_DAY}.json")


if __name__ == "__main__":
    unittest.main()
