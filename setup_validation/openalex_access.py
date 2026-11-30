"""Local OpenAlex credentials and bounded rate-limit handling; no installation."""

from __future__ import annotations

import argparse
import ctypes
import getpass
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import win32crypt

ROOT = Path(__file__).resolve().parents[1]
KEY_FILE = ROOT / "competition/private/openalex/api-key.dpapi"
STATUS_FILE = ROOT / "setup_validation/openalex_access_status.json"
ENTROPY = b"2026APMCM/OpenAlex/v1"
API_ROOT = "https://api.openalex.org"


def load_api_key():
    value = os.environ.get("OPENALEX_API_KEY", "").strip()
    if value:
        return value, "environment"
    if KEY_FILE.is_file():
        value = win32crypt.CryptUnprotectData(
            KEY_FILE.read_bytes(), ENTROPY, None, None, 1
        )[1]
        return value.decode("utf-8"), "windows_dpapi"
    return None, "anonymous"


def store_api_key(value):
    if not value or len(value) > 4096 or any(char.isspace() for char in value):
        raise ValueError("The key is empty or contains whitespace")
    encrypted = win32crypt.CryptProtectData(
        value.encode("utf-8"), "APMCM OpenAlex API credential", ENTROPY, None, None, 1
    )
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = KEY_FILE.with_suffix(".pending")
    temporary.write_bytes(encrypted)
    temporary.replace(KEY_FILE)


def headers_for(key):
    headers = {"User-Agent": "2026APMCM-OpenAlex/1.0"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def rate_limit_details(response):
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    retry = response.headers.get("Retry-After", payload.get("retryAfter", 0))
    try:
        retry = max(0.0, float(retry))
    except (TypeError, ValueError):
        retry = 0.0
    message = str(payload.get("message", "")).lower()
    exhausted = (
        payload.get("dailyRemainingUsd") == 0 or "insufficient budget" in message
    )
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    return {
        "status": "DAILY_BUDGET_EXHAUSTED" if exhausted else "RATE_LIMITED",
        "http_status": 429,
        "retry_after_seconds": retry,
        "retry_after_local": (now + timedelta(seconds=retry)).isoformat()
        if retry
        else None,
        "daily_remaining_usd": payload.get("dailyRemainingUsd"),
        "reason": "No repeated search attempts until budget reset"
        if exhausted
        else "Short retries honor Retry-After",
    }


def request_works(params):
    key, source = load_api_key()
    health = {
        "api_key_configured": bool(key),
        "credential_source": source,
        "attempts": 0,
    }
    for attempt in range(3):
        response = requests.get(
            f"{API_ROOT}/works", params=params, headers=headers_for(key), timeout=30
        )
        health.update(attempts=attempt + 1, http_status=response.status_code)
        if response.status_code != 429:
            health["status"] = (
                "PASS"
                if response.ok
                else (
                    "AUTHENTICATION_REQUIRED"
                    if response.status_code in {401, 403}
                    else "HTTP_ERROR"
                )
            )
            return response, health
        details = rate_limit_details(response)
        health.update(details)
        if details["status"] == "DAILY_BUDGET_EXHAUSTED":
            return response, health
        delay = max(2**attempt, details["retry_after_seconds"])
        if attempt == 2 or delay > 4:
            return response, health
        time.sleep(delay)
    raise AssertionError("Unreachable retry state")


def credential_status(key):
    response = requests.get(
        f"{API_ROOT}/rate-limit", headers=headers_for(key), timeout=30
    )
    # Do not persist arbitrary response bodies: they can contain account details.
    return {
        "status": "PASS" if response.ok else "REJECTED_OR_UNAVAILABLE",
        "http_status": response.status_code,
    }


def write_configuration_status(status):
    status["checked_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    STATUS_FILE.write_text(
        json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def configure_interactively():
    if not sys.stdin.isatty():
        raise RuntimeError("Use the local interactive window so the key cannot echo")
    ctypes.windll.kernel32.SetConsoleTitleW("OpenAlex - Private API Key Setup")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("OpenAlex 本机密钥配置")
    print("请粘贴 API Key 后按 Enter。输入不会显示。")
    print("只向 OpenAlex 验证，验证通过后由 Windows DPAPI 加密保存在项目私有目录。")
    write_configuration_status({"status": "WAITING_FOR_LOCAL_INPUT"})
    for _attempt in range(3):
        value = getpass.getpass("API Key (hidden): ").strip()
        if not value:
            write_configuration_status({"status": "CANCELLED"})
            return 2
        write_configuration_status({"status": "VALIDATING_WITH_OPENALEX"})
        try:
            status = credential_status(value)
        except requests.RequestException:
            write_configuration_status(
                {
                    "status": "WAITING_FOR_RETRY",
                    "reason": "NETWORK_ERROR",
                    "saved": False,
                }
            )
            print("暂时无法连接 OpenAlex；未保存输入，请稍后再试。")
            continue
        if status["status"] != "PASS":
            write_configuration_status(
                {
                    "status": "WAITING_FOR_RETRY",
                    "http_status": status["http_status"],
                    "saved": False,
                }
            )
            print(
                f"OpenAlex 返回 HTTP {status['http_status']}，请检查 Key 或账户激活状态。"
            )
            continue
        store_api_key(value)
        loaded, source = load_api_key()
        if loaded != value:
            raise RuntimeError(
                "An existing environment variable overrides the newly saved key"
            )
        del loaded, value
        status.update(
            credential_source=source,
            encrypted=True,
            saved=True,
            checked_at=datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        )
        write_configuration_status(status)
        print("Key 已验证并加密保存。可以关闭窗口，检索复测会继续执行。")
        time.sleep(2)
        return 0
    STATUS_FILE.write_text(
        json.dumps({"status": "VALIDATION_FAILED", "saved": False}), encoding="utf-8"
    )
    print("本次未保存 Key。可重新双击 Configure-OpenAlex.cmd。")
    input("按 Enter 关闭窗口。")
    return 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configure", action="store_true")
    args = parser.parse_args()
    if args.configure:
        return configure_interactively()
    key, source = load_api_key()
    report = credential_status(key)
    report.update(credential_source=source, api_key_configured=bool(key))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
