#!/usr/bin/env python3
"""Validate a SiliconFlow API key with model discovery and a minimal chat request."""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_BASE_URL = "https://api.siliconflow.cn/v1"
DEFAULT_KEY_FILE = Path(__file__).resolve().parents[1] / "key.txt"

EXIT_OK = 0
EXIT_INPUT = 2
EXIT_AUTH = 3
EXIT_ACCOUNT_OR_MODEL = 4
EXIT_NETWORK = 5
EXIT_PROTOCOL = 6

PREFERRED_MODELS = (
    "Qwen/Qwen3-8B",
    "Qwen/Qwen2.5-7B-Instruct",
    "Qwen/Qwen3-14B",
    "deepseek-ai/DeepSeek-V3.2",
)
NON_CHAT_MARKERS = (
    "embedding",
    "rerank",
    "bge-",
    "whisper",
    "stable-diffusion",
    "flux",
    "kolors",
    "audio",
    "speech",
    "image",
)


class CheckFailure(Exception):
    """Expected validation failure with a stable process exit code."""

    def __init__(
        self,
        message: str,
        *,
        exit_code: int,
        stage: str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.stage = stage
        self.status_code = status_code


@dataclass(frozen=True)
class ApiResponse:
    status_code: int
    data: dict[str, Any]
    latency_ms: int


def read_key(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise CheckFailure(
            f"未找到 key 文件: {path}",
            exit_code=EXIT_INPUT,
            stage="input",
        ) from exc
    except OSError as exc:
        raise CheckFailure(
            f"无法读取 key 文件: {path} ({exc})",
            exit_code=EXIT_INPUT,
            stage="input",
        ) from exc

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) != 1:
        raise CheckFailure(
            "key.txt 必须只包含一行非空 API key",
            exit_code=EXIT_INPUT,
            stage="input",
        )

    key = lines[0]
    if re.search(r"\s", key) or not re.fullmatch(r"sk-[A-Za-z0-9_-]{8,}", key):
        raise CheckFailure(
            "key.txt 内容格式不符合预期的 sk-... API key",
            exit_code=EXIT_INPUT,
            stage="input",
        )
    return key


def redact_secrets(value: str, key: str = "") -> str:
    redacted = value.replace(key, "***") if key else value
    redacted = re.sub(r"(?i)Bearer\s+[^\s,;]+", "Bearer ***", redacted)
    return re.sub(r"sk-[A-Za-z0-9_-]{8,}", "sk-***", redacted)


def _extract_error_message(body: bytes) -> str:
    text = body.decode("utf-8", errors="replace").strip()
    if not text:
        return "服务端未返回错误详情"
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return text[:500]

    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if payload.get("message"):
            return str(payload["message"])
    return text[:500]


def exit_code_for_http(status_code: int) -> int:
    if status_code == 401:
        return EXIT_AUTH
    if status_code in {402, 403, 404, 409, 422, 429}:
        return EXIT_ACCOUNT_OR_MODEL
    if status_code >= 500:
        return EXIT_NETWORK
    return EXIT_PROTOCOL


def request_json(
    method: str,
    url: str,
    key: str,
    *,
    payload: dict[str, Any] | None,
    timeout: float,
    stage: str,
    proxy_url: str = "",
) -> ApiResponse:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {key}",
        "User-Agent": "RuyiDailyStockAnalysis-key-check/1.0",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    if proxy_url:
        proxy_handler = urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        open_request = urllib.request.build_opener(proxy_handler).open
    else:
        open_request = urllib.request.urlopen
    started = time.perf_counter()
    try:
        with open_request(request, timeout=timeout) as response:
            response_body = response.read()
            status_code = int(response.status)
    except urllib.error.HTTPError as exc:
        message = redact_secrets(_extract_error_message(exc.read()), key)
        raise CheckFailure(
            message,
            exit_code=exit_code_for_http(exc.code),
            stage=stage,
            status_code=exc.code,
        ) from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
        message = redact_secrets(str(getattr(exc, "reason", exc)), key)
        raise CheckFailure(
            f"网络请求失败: {message}",
            exit_code=EXIT_NETWORK,
            stage=stage,
        ) from exc

    try:
        data = json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CheckFailure(
            "服务端返回的内容不是有效 JSON",
            exit_code=EXIT_PROTOCOL,
            stage=stage,
            status_code=status_code,
        ) from exc
    if not isinstance(data, dict):
        raise CheckFailure(
            "服务端返回的 JSON 结构不符合预期",
            exit_code=EXIT_PROTOCOL,
            stage=stage,
            status_code=status_code,
        )
    latency_ms = round((time.perf_counter() - started) * 1000)
    return ApiResponse(status_code=status_code, data=data, latency_ms=latency_ms)


def extract_model_ids(payload: dict[str, Any]) -> list[str]:
    items = payload.get("data")
    if not isinstance(items, list):
        raise CheckFailure(
            "模型列表响应缺少 data 数组",
            exit_code=EXIT_PROTOCOL,
            stage="models",
        )
    model_ids = sorted(
        {
            str(item["id"]).strip()
            for item in items
            if isinstance(item, dict) and item.get("id") and str(item["id"]).strip()
        }
    )
    if not model_ids:
        raise CheckFailure(
            "当前 key 没有返回任何可用模型",
            exit_code=EXIT_ACCOUNT_OR_MODEL,
            stage="models",
        )
    return model_ids


def _model_size(model_id: str) -> float:
    matches = re.findall(r"(?i)(\d+(?:\.\d+)?)B(?:\b|-)", model_id)
    return float(matches[-1]) if matches else float("inf")


def select_model(model_ids: list[str], requested_model: str = "") -> str:
    if requested_model:
        if requested_model not in model_ids:
            raise CheckFailure(
                f"指定模型不在当前 key 的模型列表中: {requested_model}",
                exit_code=EXIT_ACCOUNT_OR_MODEL,
                stage="model-selection",
            )
        return requested_model

    available = set(model_ids)
    for model_id in PREFERRED_MODELS:
        if model_id in available:
            return model_id

    candidates = [
        model_id
        for model_id in model_ids
        if not any(marker in model_id.lower() for marker in NON_CHAT_MARKERS)
    ]
    if not candidates:
        raise CheckFailure(
            "模型列表中未找到可用于文本聊天的模型，请使用 --model 显式指定",
            exit_code=EXIT_ACCOUNT_OR_MODEL,
            stage="model-selection",
        )

    def score(model_id: str) -> tuple[int, int, float, str]:
        lowered = model_id.lower()
        chat_rank = 0 if any(marker in lowered for marker in ("instruct", "chat")) else 1
        family_rank = 0 if "qwen" in lowered else (1 if "deepseek" in lowered else 2)
        return chat_rank, family_rank, _model_size(model_id), model_id

    return min(candidates, key=score)


def validate_key(
    key: str,
    *,
    base_url: str,
    requested_model: str,
    timeout: float,
    proxy_url: str = "",
) -> tuple[ApiResponse, ApiResponse, str, int]:
    normalized_base_url = base_url.rstrip("/")
    models_response = request_json(
        "GET",
        f"{normalized_base_url}/models",
        key,
        payload=None,
        timeout=timeout,
        stage="models",
        proxy_url=proxy_url,
    )
    model_ids = extract_model_ids(models_response.data)
    model = select_model(model_ids, requested_model)
    chat_response = request_json(
        "POST",
        f"{normalized_base_url}/chat/completions",
        key,
        payload={
            "model": model,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "max_tokens": 1,
            "temperature": 0,
            "stream": False,
        },
        timeout=timeout,
        stage="chat",
        proxy_url=proxy_url,
    )
    choices = chat_response.data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise CheckFailure(
            "聊天接口返回成功，但响应中缺少 choices",
            exit_code=EXIT_PROTOCOL,
            stage="chat",
            status_code=chat_response.status_code,
        )
    return models_response, chat_response, model, len(model_ids)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="验证 SiliconFlow API key：先获取模型列表，再发送一次最小聊天请求。"
    )
    parser.add_argument(
        "--key-file",
        type=Path,
        default=DEFAULT_KEY_FILE,
        help=f"API key 文件，默认: {DEFAULT_KEY_FILE}",
    )
    parser.add_argument(
        "--model",
        default="",
        help="可选：显式指定聊天模型；未指定时从模型列表中自动选择低成本文本模型。",
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"SiliconFlow OpenAI 兼容 API 地址，默认: {DEFAULT_BASE_URL}",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="单次请求超时秒数，默认 30。",
    )
    parser.add_argument(
        "--proxy",
        default="",
        help="可选 HTTP 代理，例如 http://127.0.0.1:9674；未指定时使用系统或环境变量代理。",
    )
    return parser


def configure_console_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    configure_console_encoding()
    args = build_parser().parse_args()
    if args.timeout <= 0:
        print("结论: key 检测失败")
        print("失败阶段: input")
        print("原因: --timeout 必须大于 0")
        return EXIT_INPUT

    key = ""
    try:
        key = read_key(args.key_file)
        print(f"已安全读取 key 文件: {args.key_file}")
        models_response, chat_response, model, model_count = validate_key(
            key,
            base_url=args.base_url,
            requested_model=args.model.strip(),
            timeout=args.timeout,
            proxy_url=args.proxy.strip(),
        )
    except CheckFailure as exc:
        print("结论: key 检测失败")
        print(f"失败阶段: {exc.stage}")
        if exc.status_code is not None:
            print(f"HTTP 状态: {exc.status_code}")
        print(f"原因: {redact_secrets(str(exc), key)}")
        return exc.exit_code

    print(
        f"[1/2] 模型列表验证成功: HTTP {models_response.status_code}, "
        f"可见模型 {model_count} 个, {models_response.latency_ms} ms"
    )
    print(
        f"[2/2] 最小聊天验证成功: HTTP {chat_response.status_code}, "
        f"模型 {model}, {chat_response.latency_ms} ms"
    )
    print("结论: key 可用")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
