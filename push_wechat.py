#!/usr/bin/env python3
"""把当天报告推送到微信：支持 Server酱 Turbo（SERVERCHAN_SENDKEY）或 PushPlus（PUSHPLUS_TOKEN）。"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"


def send_serverchan(key: str, title: str, desp: str) -> None:
    url = f"https://sctapi.ftqq.com/{key}.send"
    data = urllib.parse.urlencode({"title": title, "desp": desp}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.loads(r.read().decode("utf-8"))
    if body.get("code") not in (0, None):
        raise RuntimeError(f"ServerChan error: {body}")


def send_pushplus(token: str, title: str, desp: str) -> None:
    url = "https://www.pushplus.plus/send"
    payload = json.dumps({"token": token, "title": title, "content": desp, "template": "markdown"}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.loads(r.read().decode("utf-8"))
    if body.get("code") != 200:
        raise RuntimeError(f"PushPlus error: {body}")


def main() -> int:
    latest = SITE / "latest.json"
    if not latest.exists():
        print("WARN no site/latest.json, skip wechat push")
        return 0
    payload = json.loads(latest.read_text(encoding="utf-8"))
    title, desp = payload["title"], payload["markdown"]

    sc_key = os.environ.get("SERVERCHAN_SENDKEY", "").strip()
    pp_token = os.environ.get("PUSHPLUS_TOKEN", "").strip()
    if sc_key:
        send_serverchan(sc_key, title, desp)
        print("WeChat push OK (ServerChan)")
        return 0
    if pp_token:
        send_pushplus(pp_token, title, desp)
        print("WeChat push OK (PushPlus)")
        return 0
    print("WARN neither SERVERCHAN_SENDKEY nor PUSHPLUS_TOKEN is set; skip wechat push")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        print(f"WARN wechat push failed: {e}")
        sys.exit(0)
