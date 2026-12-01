#!/usr/bin/env python3
"""发布一张「今日一条」卡片。

本进程不连接生图服务。配图只在生图电脑上由 today_one_gen.ps1 生成。
发布脚本负责：看电脑是否在线；在线则把收件箱送去并取回图片和 status.json；
离线则立刻无图发布。无论有没有图，都写出当日静态页。

收件箱路径约定（写在脚本里，不要写进公开页）：
  /workspace/team/projects/今日一条/inbox/YYYY-MM-DD.json

在生图电脑上可以直接：
  python scripts/publish.py --inbox <inbox.json> --local

从别处编排时，提供一个送达程序（见 scripts/machine_bridge.example.sh）：
  python scripts/publish.py --inbox <inbox.json> --bridge scripts/machine_bridge.sh

没配送达、电脑又不是这台时，按离线处理，马上发布无图卡片。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")
SITE_ORIGIN = "https://blues-yang115.github.io/today-one"
TEAM_INBOX_DIR = Path("/workspace/team/projects/今日一条/inbox")
TEAM_LOGS_DIR = Path("/workspace/team/projects/今日一条/logs")
ROOT = Path(__file__).resolve().parents[1]

WEEKDAYS = "一二三四五六日"
PUBLIC_PREFIX = "今日暂无配图："
READY_TIMEOUT_SEC = 90
GENERATE_TIMEOUT_SEC = 1800
PROBE_TIMEOUT_SEC = 8
LOCAL_SCRIPT = Path(r"D:\ComfyUI\today_one_gen.ps1")

ERROR_REASONS = {
    "MACHINE_UNREACHABLE": "电脑未开机",
    "SERVICE_NOT_READY": "生图服务未就绪",
    "GENERATION_ERROR": "配图生成失败",
    "GENERATION_TIMEOUT": "配图生成超时",
    "SYNC_FAILED": "图片同步失败",
}
IMAGE_SUFFIXES = {".webp", ".jpg", ".jpeg"}


class PublishError(Exception):
    """选题或模板无法成卡。配图失败不会抛这个异常。"""


class SyncError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class UnreachableError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


@dataclass
class ProbeResult:
    online: bool
    detail: str


class OfflineTransport:
    def __init__(self, detail: str = "未配置本机送达方式，按离线处理"):
        self.detail = detail

    def probe(self) -> ProbeResult:
        return ProbeResult(False, self.detail)

    def generate(self, inbox_path: Path, out_dir: Path) -> None:
        raise UnreachableError(self.detail)


class LocalScriptTransport:
    """在这台电脑上调用约定的 PowerShell 脚本。本类不访问生图服务。"""

    def __init__(
        self,
        script: Path = LOCAL_SCRIPT,
        powershell: str = "powershell",
        timeout: int = READY_TIMEOUT_SEC + GENERATE_TIMEOUT_SEC + 120,
    ):
        self.script = script
        self.powershell = powershell
        self.timeout = timeout

    def probe(self) -> ProbeResult:
        if not self.script.is_file():
            return ProbeResult(False, "约定的本机脚本未安装")
        if shutil.which(self.powershell) is None:
            return ProbeResult(False, "当前环境没有 PowerShell，无法调用本机脚本")
        return ProbeResult(True, "将调用本机脚本")

    def generate(self, inbox_path: Path, out_dir: Path) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            self.powershell,
            "-NoProfile",
            "-File",
            str(self.script),
            "-Inbox",
            str(inbox_path),
            "-OutDir",
            str(out_dir),
        ]
        try:
            subprocess.run(cmd, timeout=self.timeout, check=False)
        except subprocess.TimeoutExpired as exc:
            raise SyncError("本机脚本超过时限仍未返回") from exc
        except OSError as exc:
            raise UnreachableError("无法启动本机脚本") from exc
        if not (out_dir / "status.json").is_file():
            raise SyncError("未取回状态文件")


class BridgeTransport:
    """把收件箱送到已连接的电脑，跑本机脚本，再把结果取回。

    送达程序自己负责拷贝文件。发布进程不访问生图服务。
    ping 必须在数秒内返回。generate 在取回 status.json 时退出 0。
    电脑中途不可达时退出 10。
    """

    def __init__(
        self,
        bridge: Path,
        probe_timeout: int = PROBE_TIMEOUT_SEC,
        timeout: int = READY_TIMEOUT_SEC + GENERATE_TIMEOUT_SEC + 120,
    ):
        self.bridge = bridge
        self.probe_timeout = probe_timeout
        self.timeout = timeout

    def probe(self) -> ProbeResult:
        if not self.bridge.is_file():
            return ProbeResult(False, "送达程序不存在，按离线处理")
        try:
            completed = subprocess.run(
                [str(self.bridge), "ping"],
                timeout=self.probe_timeout,
                capture_output=True,
                text=True,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return ProbeResult(False, "本机探测超时，按离线处理")
        except OSError:
            return ProbeResult(False, "无法执行送达程序，按离线处理")
        if completed.returncode == 0:
            return ProbeResult(True, "本机在线")
        detail = _clip((completed.stderr or completed.stdout or "").strip())
        return ProbeResult(False, detail or "本机离线")

    def generate(self, inbox_path: Path, out_dir: Path) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            str(self.bridge),
            "generate",
            "--inbox",
            str(inbox_path),
            "--out",
            str(out_dir),
        ]
        try:
            completed = subprocess.run(
                cmd,
                timeout=self.timeout,
                capture_output=True,
                text=True,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise SyncError("送达程序超过时限仍未取回结果") from exc
        except OSError as exc:
            raise UnreachableError("无法执行送达程序") from exc
        if completed.returncode == 10:
            detail = _clip((completed.stderr or "").strip()) or "电脑在取回前离线"
            raise UnreachableError(detail)
        if not (out_dir / "status.json").is_file():
            detail = _clip((completed.stderr or completed.stdout or "").strip())
            raise SyncError(detail or "未取回状态文件")


def _clip(text: Optional[str], limit: int = 2000) -> Optional[str]:
    if text is None:
        return None
    cleaned = str(text).replace("\x00", "").strip()
    if not cleaned:
        return None
    if len(cleaned) > limit:
        return cleaned[:limit]
    return cleaned


def _as_int(value) -> Optional[int]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    return None


def shanghai_now(now: Optional[datetime] = None) -> datetime:
    current = now or datetime.now(TZ)
    if current.tzinfo is None:
        current = current.replace(tzinfo=TZ)
    return current.astimezone(TZ)


def format_date_label(day: date) -> str:
    return f"{day.year}年{day.month}月{day.day}日 星期{WEEKDAYS[day.weekday()]}"


def share_url(day: str, origin: str = SITE_ORIGIN) -> str:
    return f"{origin.rstrip('/')}/cards/{day}/"


def load_inbox(path: Path) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PublishError(f"读不到收件箱：{path.name}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PublishError("收件箱不是合法的 JSON") from exc
    if not isinstance(data, dict):
        raise PublishError("收件箱必须是 JSON 对象")
    day = str(data.get("date") or "").strip()
    try:
        parsed = datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError as exc:
        raise PublishError("收件箱的 date 需要是 YYYY-MM-DD") from exc
    if parsed.isoformat() != day:
        raise PublishError("收件箱的 date 需要是 YYYY-MM-DD")
    title = _one_line(data.get("title"))
    summary = _one_line(data.get("summary"))
    source = _one_line(data.get("source_url"))
    if not title or not summary or not source:
        raise PublishError("收件箱缺少标题、一句话说明或原文链接")
    _require_http_url(source)
    prompt = data.get("image_prompt")
    prompt_text = prompt.strip() if isinstance(prompt, str) else ""
    return {
        "date": day,
        "title": title,
        "summary": summary,
        "source_url": source,
        "image_prompt": prompt_text,
    }


def _one_line(value) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())


def _require_http_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise PublishError("原文链接需要是 http 或 https 地址")


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def _outcome(
    *,
    ok: bool,
    error_code: Optional[str],
    error_detail: Optional[str],
    elapsed_seconds: Optional[int],
    seed: Optional[int],
    machine_online: Optional[bool],
    image_path: Optional[Path] = None,
    image_name: Optional[str] = None,
    sample: bool = False,
) -> dict:
    return {
        "ok": ok,
        "error_code": error_code,
        "error_detail": _clip(error_detail),
        "elapsed_seconds": elapsed_seconds,
        "seed": seed,
        "machine_online": machine_online,
        "image_path": image_path,
        "image_name": image_name,
        "sample": sample,
    }


def _degraded(code: str, detail: Optional[str], machine_online, elapsed, seed) -> dict:
    if code not in ERROR_REASONS:
        code = "GENERATION_ERROR"
    return _outcome(
        ok=False,
        error_code=code,
        error_detail=detail,
        elapsed_seconds=elapsed,
        seed=seed,
        machine_online=machine_online,
    )


def _image_name_for(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".webp":
        return "cover.webp"
    if suffix in {".jpg", ".jpeg"}:
        return "cover.jpg"
    raise PublishError("配图需要是 WebP 或 JPEG")


def interpret_output(out_dir: Path, machine_online: bool = True) -> dict:
    status_path = out_dir / "status.json"
    if not status_path.is_file():
        return _degraded("SYNC_FAILED", "未取回状态文件", machine_online, None, None)
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _degraded("SYNC_FAILED", "状态文件无法读取", machine_online, None, None)
    if not isinstance(status, dict):
        return _degraded("SYNC_FAILED", "状态文件格式不对", machine_online, None, None)
    elapsed = _as_int(status.get("elapsed_seconds"))
    seed = _as_int(status.get("seed"))
    if status.get("ok") is True:
        name = status.get("image_file")
        if not isinstance(name, str) or not name or Path(name).name != name:
            return _degraded("SYNC_FAILED", "状态里没有可用的图片文件名", machine_online, elapsed, seed)
        image_path = out_dir / name
        suffix = image_path.suffix.lower()
        if suffix not in IMAGE_SUFFIXES or not image_path.is_file():
            return _degraded("SYNC_FAILED", "未取回可用的配图文件", machine_online, elapsed, seed)
        return _outcome(
            ok=True,
            error_code=None,
            error_detail=None,
            elapsed_seconds=elapsed,
            seed=seed,
            machine_online=machine_online,
            image_path=image_path,
            image_name=_image_name_for(image_path),
        )
    code = status.get("error_code")
    if code not in ERROR_REASONS:
        code = "GENERATION_ERROR"
    detail = status.get("error_detail")
    if not isinstance(detail, str):
        detail = None
    return _degraded(code, detail, machine_online, elapsed, seed)


def run_generation(inbox_path: Path, transport) -> dict:
    probe = transport.probe()
    if not probe.online:
        return _degraded("MACHINE_UNREACHABLE", probe.detail, False, 0, None)
    with tempfile.TemporaryDirectory(prefix="today-one-") as temp:
        out_dir = Path(temp)
        try:
            transport.generate(inbox_path, out_dir)
        except UnreachableError as exc:
            return _degraded("MACHINE_UNREACHABLE", exc.detail, False, 0, None)
        except SyncError as exc:
            return _degraded("SYNC_FAILED", exc.detail, True, None, None)
        outcome = interpret_output(out_dir, True)
        if outcome["ok"] and outcome["image_path"] is not None:
            handle, name = tempfile.mkstemp(suffix=outcome["image_path"].suffix)
            os.close(handle)
            shutil.copyfile(outcome["image_path"], name)
            outcome["image_path"] = Path(name)
            outcome["ephemeral_image"] = True
        return outcome


def _ok_cover(src: str, title: str) -> str:
    alt = _esc("当日配图：" + title)
    return (
        '      <div class="card__cover">\n'
        f'        <img src="{_esc(src)}" width="1024" height="1024" alt="{alt}">\n'
        "      </div>"
    )


def _degraded_cover(placeholder: str, code: str) -> str:
    text = _esc(PUBLIC_PREFIX + ERROR_REASONS[code])
    return (
        '      <div class="card__cover card__cover--degraded">\n'
        f'        <img class="cover-art" src="{_esc(placeholder)}" width="1024" height="1024" alt="">\n'
        f'        <p class="card__degraded-text">{text}</p>\n'
        "      </div>"
    )


def render_page(inbox: dict, outcome: dict, *, kind: str, origin: str, template: str) -> str:
    day = inbox["date"]
    stable = share_url(day, origin)
    if kind == "index":
        css_href = "card.css"
        js_href = "card.js"
        if outcome["ok"]:
            cover = _ok_cover(f"cards/{day}/{outcome['image_name']}", inbox["title"])
        else:
            cover = _degraded_cover("assets/degraded-placeholder.svg", outcome["error_code"])
    elif kind == "dated":
        css_href = "../../card.css"
        js_href = "../../card.js"
        if outcome["ok"]:
            cover = _ok_cover(outcome["image_name"], inbox["title"])
        else:
            cover = _degraded_cover("../../assets/degraded-placeholder.svg", outcome["error_code"])
    else:
        raise PublishError("未知页面类型")
    if outcome["ok"]:
        og_image = f"{origin.rstrip('/')}/cards/{day}/{outcome['image_name']}"
        modifier = "ok"
    else:
        og_image = f"{origin.rstrip('/')}/og-default.webp"
        modifier = "degraded"
    label = format_date_label(datetime.strptime(day, "%Y-%m-%d").date())
    replacements = {
        "{{TITLE}}": _esc(inbox["title"]),
        "{{SUMMARY}}": _esc(inbox["summary"]),
        "{{SOURCE_URL}}": _esc(inbox["source_url"]),
        "{{DATE}}": _esc(day),
        "{{DATE_LABEL}}": _esc(label),
        "{{SHARE_URL}}": _esc(stable),
        "{{SHARE_TITLE}}": _esc(f"{inbox['title']} · 今日一条"),
        "{{OG_IMAGE}}": _esc(og_image),
        "{{CSS_HREF}}": css_href,
        "{{JS_HREF}}": js_href,
        "{{FAVICON_HREF}}": "favicon.svg" if kind == "index" else "../../favicon.svg",
        "{{CARD_MODIFIER}}": modifier,
        "{{COVER_HTML}}": cover,
    }
    def _replace(match: re.Match) -> str:
        token = match.group(0)
        if token not in replacements:
            raise PublishError("模板还有未替换的占位符")
        return replacements[token]

    page = re.sub(r"\{\{[A-Z0-9_]+\}\}", _replace, template)
    if re.search(r"\{\{[A-Z0-9_]+\}\}", page):
        raise PublishError("模板还有未替换的占位符")
    return page


def _copy_static(template_dir: Path, site_dir: Path) -> None:
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / ".nojekyll").write_text("", encoding="utf-8")
    for name in ("card.css", "card.js"):
        src = template_dir / name
        if not src.is_file():
            raise PublishError(f"缺少模板文件 {name}")
        shutil.copyfile(src, site_dir / name)
    assets = site_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    placeholder = template_dir / "assets" / "degraded-placeholder.svg"
    og = template_dir / "assets" / "og-default.webp"
    if not placeholder.is_file() or not og.is_file():
        raise PublishError("缺少降级占位图或默认预览图")
    shutil.copyfile(placeholder, assets / "degraded-placeholder.svg")
    shutil.copyfile(og, site_dir / "og-default.webp")
    favicon = template_dir / "assets" / "favicon.svg"
    if not favicon.is_file():
        raise PublishError("缺少站点图标")
    shutil.copyfile(favicon, site_dir / "favicon.svg")


def _clear_covers(card_dir: Path) -> None:
    for stale in card_dir.glob("cover.*"):
        if stale.is_file():
            stale.unlink()


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def publish_one(
    inbox_path: Path,
    *,
    transport=None,
    site_dir: Path,
    data_dir: Path,
    logs_dir: Path,
    template_dir: Path,
    as_today: bool = False,
    sample_cover: Optional[Path] = None,
    sample_note: Optional[str] = None,
    now: Optional[datetime] = None,
    write_team_log: bool = False,
    origin: str = SITE_ORIGIN,
) -> dict:
    inbox = load_inbox(inbox_path)
    started = shanghai_now(now)
    if sample_cover is not None:
        if not sample_cover.is_file():
            raise PublishError("示例封面不存在")
        outcome = _outcome(
            ok=True,
            error_code=None,
            error_detail=None,
            elapsed_seconds=None,
            seed=None,
            machine_online=None,
            image_path=sample_cover,
            image_name=_image_name_for(sample_cover),
            sample=True,
        )
    elif not inbox["image_prompt"]:
        outcome = _degraded("GENERATION_ERROR", "缺少提示词", None, 0, None)
    else:
        if transport is None:
            raise PublishError("没有可用的发布通道")
        outcome = run_generation(inbox_path, transport)

    template = (template_dir / "card.html").read_text(encoding="utf-8")
    _copy_static(template_dir, site_dir)
    day = inbox["date"]
    card_dir = site_dir / "cards" / day
    card_dir.mkdir(parents=True, exist_ok=True)
    _clear_covers(card_dir)
    try:
        if outcome["ok"]:
            shutil.copyfile(outcome["image_path"], card_dir / outcome["image_name"])
    finally:
        if outcome.get("ephemeral_image") and outcome.get("image_path"):
            Path(outcome["image_path"]).unlink(missing_ok=True)

    dated_html = render_page(inbox, outcome, kind="dated", origin=origin, template=template)
    (card_dir / "index.html").write_text(dated_html, encoding="utf-8")
    today = started.date().isoformat()
    if as_today or day == today:
        index_html = render_page(inbox, outcome, kind="index", origin=origin, template=template)
        (site_dir / "index.html").write_text(index_html, encoding="utf-8")

    public = {
        "date": day,
        "title": inbox["title"],
        "summary": inbox["summary"],
        "source_url": inbox["source_url"],
        "image": outcome["image_name"] if outcome["ok"] else None,
        "image_status": "ok" if outcome["ok"] else "degraded",
        "degraded_reason": None if outcome["ok"] else ERROR_REASONS[outcome["error_code"]],
    }
    _write_json(data_dir / f"{day}.json", public)

    finished = started if now is not None else shanghai_now()
    log = {
        "date": day,
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "machine_online": outcome["machine_online"],
        "image_status": public["image_status"],
        "error_code": outcome["error_code"],
        "error_detail": outcome["error_detail"],
        "elapsed_seconds": outcome["elapsed_seconds"],
        "seed": outcome["seed"],
        "card_url": share_url(day, origin),
        "inbox_path": f"inbox/{day}.json",
    }
    if outcome["sample"]:
        log["sample"] = True
        log["sample_note"] = sample_note or "审查用示例。封面是设计稿插画导出的 WebP，不是本机模型出图。"
    _write_json(logs_dir / f"{day}.json", log)
    if write_team_log and TEAM_LOGS_DIR.is_dir():
        _write_json(TEAM_LOGS_DIR / f"{day}.json", log)
    return log


def _default_transport(args) -> object:
    if args.assume_offline:
        return OfflineTransport("已指定按离线发布")
    if args.local:
        script = args.local_script or LOCAL_SCRIPT
        return LocalScriptTransport(script=script, powershell=args.powershell)
    bridge = args.bridge
    if bridge is None:
        env_bridge = os.environ.get("TODAY_ONE_BRIDGE")
        if env_bridge:
            bridge = Path(env_bridge)
        else:
            candidate = ROOT / "scripts" / "machine_bridge.sh"
            if candidate.is_file():
                bridge = candidate
    if bridge is not None:
        return BridgeTransport(Path(bridge))
    return OfflineTransport()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="发布一张今日一条卡片")
    parser.add_argument("--inbox", type=Path, help="收件箱 JSON。省略时用项目侧当天文件")
    parser.add_argument("--site-dir", type=Path, default=ROOT / "site")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--logs-dir", type=Path, default=ROOT / "logs")
    parser.add_argument("--template-dir", type=Path, default=ROOT / "template")
    parser.add_argument("--as-today", action="store_true", help="把这张卡写成当天入口")
    parser.add_argument("--assume-offline", action="store_true", help="立刻无图发布，不等待生图")
    parser.add_argument("--local", action="store_true", help="在生图电脑上调用本机脚本")
    parser.add_argument("--local-script", type=Path)
    parser.add_argument("--powershell", default="powershell")
    parser.add_argument("--bridge", type=Path, help="送达程序路径")
    parser.add_argument("--sample-cover", type=Path, help="用现成的 WebP 或 JPEG 做审查示例，不调用生图")
    parser.add_argument("--no-team-log", action="store_true")
    args = parser.parse_args(argv)

    inbox = args.inbox
    if inbox is None:
        today = shanghai_now().date().isoformat()
        inbox = TEAM_INBOX_DIR / f"{today}.json"
    try:
        log = publish_one(
            inbox,
            transport=None if args.sample_cover else _default_transport(args),
            site_dir=args.site_dir,
            data_dir=args.data_dir,
            logs_dir=args.logs_dir,
            template_dir=args.template_dir,
            as_today=args.as_today,
            sample_cover=args.sample_cover,
            write_team_log=not args.no_team_log,
        )
    except PublishError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    code = log["error_code"] or "-"
    print(f"{log['date']} {log['image_status']} {code} {log['card_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
