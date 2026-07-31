"""
日次スクリーニング結果の買い/売りシグナルをDiscord Webhook・メールで通知するモジュール。
fx-signal-monitor (signal_scanner.py の send_discord / send_email) の設計を踏襲しつつ、
株式の日次バッチ通知向けに簡略化したもの。

環境変数(.envに設定):
    DISCORD_WEBHOOK_URL   Discord Webhook URL (未設定なら送信スキップ)
    SMTP_HOST             メール送信サーバ (既定: smtp.gmail.com)
    SMTP_PORT             メール送信ポート (既定: 465, SSL)
    SMTP_USER             送信元メールアドレス(ログインID)
    SMTP_PASS             アプリパスワード等
    ALERT_FROM_ADDR       Fromアドレス (未設定ならSMTP_USERを使う)
    ALERT_TO_ADDR         送信先メールアドレス (未設定なら送信スキップ)
"""

from __future__ import annotations

import os
import smtplib
from datetime import datetime, timedelta, timezone
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, List, Optional

import requests

JST = timezone(timedelta(hours=9))


def _jst_now_str() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M JST")


def _row_line(row: Dict) -> str:
    code = row.get("銘柄コード", "")
    name = row.get("銘柄名", "")
    sig = row.get("【極致的シグナル】", "")
    stars = row.get("星評価")
    roe = row.get("ROE(%)")
    pbr = row.get("PBR(倍)")
    buy_pct = row.get("Yahoo 買いたい(%)")
    price = row.get("現在値(円)")
    extras = []
    if price is not None:
        extras.append(f"{price}円")
    if roe is not None:
        extras.append(f"ROE{roe}%")
    if pbr is not None:
        extras.append(f"PBR{pbr}倍")
    if buy_pct is not None:
        extras.append(f"買い{buy_pct}%")
    extra_text = " / ".join(extras)
    title = f"**{code} {name}** {stars or ''} — {sig}"
    return f"{title}\n{extra_text}" if extra_text else title


def send_discord(
    webhook_url: Optional[str],
    new_buy_rows: List[Dict],
    new_sell_rows: List[Dict],
    meta: Optional[Dict] = None,
    max_items: int = 10,
) -> bool:
    """新規に検出された買い/売りシグナルをDiscord Embedで通知する。"""
    if not webhook_url:
        print("[INFO] DISCORD_WEBHOOK_URL未設定のため通知をスキップします")
        return False

    webhook_url = webhook_url.replace("discordapp.com", "discord.com")

    if not new_buy_rows and not new_sell_rows:
        print("[INFO] 新規シグナルなし、Discord通知は送信しません")
        return False

    meta = meta or {}
    title = f"📈 みんかぶAI銘柄スクリーニング 新規シグナル検出"
    desc_parts = [f"新規買いシグナル: **{len(new_buy_rows)}件** / 新規売りシグナル: **{len(new_sell_rows)}件**"]
    if meta.get("market"):
        desc_parts.append(f"対象: {meta['market']} ({meta.get('universe_size', '?')}銘柄)")
    if meta.get("nt_ratio_rising") is not None:
        trend = "上昇中(日本株優位)" if meta["nt_ratio_rising"] else "低下方向"
        desc_parts.append(f"NT倍率: {trend}")

    color = 0x4ADE80 if len(new_buy_rows) >= len(new_sell_rows) else 0xF87171

    embeds = [{
        "title": title,
        "description": "\n".join(desc_parts),
        "color": color,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "footer": {"text": f"minkabu_analyzer | {_jst_now_str()}"},
        "fields": [],
    }]

    if new_buy_rows:
        text = "\n\n".join(_row_line(r) for r in new_buy_rows[:max_items])
        if len(new_buy_rows) > max_items:
            text += f"\n…他{len(new_buy_rows) - max_items}件"
        embeds[0]["fields"].append({"name": f"🟢 新規買いシグナル ({len(new_buy_rows)}件)", "value": text[:1024], "inline": False})

    if new_sell_rows:
        text = "\n\n".join(_row_line(r) for r in new_sell_rows[:max_items])
        if len(new_sell_rows) > max_items:
            text += f"\n…他{len(new_sell_rows) - max_items}件"
        embeds[0]["fields"].append({"name": f"🔴 新規売りシグナル ({len(new_sell_rows)}件)", "value": text[:1024], "inline": False})

    if meta.get("note"):
        embeds[0]["fields"].append({"name": "ℹ️ 注記", "value": meta["note"][:1024], "inline": False})

    payload = {"embeds": embeds}

    try:
        resp = requests.post(webhook_url, json=payload, timeout=15)
        if resp.status_code not in (200, 204):
            print(f"[WARN] Discord通知失敗: HTTP {resp.status_code} {resp.text[:300]}")
            return False
        print("[INFO] Discord通知を送信しました")
        return True
    except Exception as e:
        print(f"[WARN] Discord通知エラー: {e}")
        return False


def _build_email_body(new_buy_rows: List[Dict], new_sell_rows: List[Dict], meta: Optional[Dict]) -> str:
    meta = meta or {}
    lines = [
        f"みんかぶAI銘柄スクリーニング 新規シグナル検出 ({_jst_now_str()})",
        "",
        f"対象: {meta.get('market', '?')} ({meta.get('universe_size', '?')}銘柄)",
        f"新規買いシグナル: {len(new_buy_rows)}件 / 新規売りシグナル: {len(new_sell_rows)}件",
        "",
        "=== 買いシグナル ===",
    ]
    if new_buy_rows:
        for r in new_buy_rows:
            lines.append(f"・{r.get('銘柄コード')} {r.get('銘柄名')} {r.get('星評価', '')} — {r.get('【極致的シグナル】')}"
                          f" (現在値{r.get('現在値(円)')}円 ROE{r.get('ROE(%)')}% PBR{r.get('PBR(倍)')}倍)")
    else:
        lines.append("なし")

    lines.append("")
    lines.append("=== 売りシグナル ===")
    if new_sell_rows:
        for r in new_sell_rows:
            lines.append(f"・{r.get('銘柄コード')} {r.get('銘柄名')} — {r.get('【極致的シグナル】')}"
                          f" (現在値{r.get('現在値(円)')}円 ROE{r.get('ROE(%)')}% PBR{r.get('PBR(倍)')}倍)")
    else:
        lines.append("なし")

    if meta.get("note"):
        lines += ["", meta["note"]]

    lines += [
        "",
        "---",
        "本メールはルールベースの機械的シグナルであり、投資助言ではありません。",
        "PER/PBR/ROEはスクレイピング時点のスナップショット、勝率検証は過去データに基づく",
        "参考情報に過ぎず将来の成績を保証しません。最終判断は自己責任で行ってください。",
    ]
    return "\n".join(lines)


def send_email(
    smtp_host: Optional[str],
    smtp_port: Optional[str],
    smtp_user: Optional[str],
    smtp_pass: Optional[str],
    from_addr: Optional[str],
    to_addr: Optional[str],
    new_buy_rows: List[Dict],
    new_sell_rows: List[Dict],
    meta: Optional[Dict] = None,
) -> bool:
    """新規に検出された買い/売りシグナルをメールで通知する。"""
    if not all([smtp_host, smtp_user, smtp_pass, to_addr]):
        print("[INFO] メール送信の認証情報が未設定のため通知をスキップします")
        return False

    if not new_buy_rows and not new_sell_rows:
        print("[INFO] 新規シグナルなし、メール通知は送信しません")
        return False

    from_addr = from_addr or smtp_user
    subject = f"[みんかぶAI] 新規シグナル 買い{len(new_buy_rows)}件/売り{len(new_sell_rows)}件 ({datetime.now(JST).strftime('%Y-%m-%d')})"
    body = _build_email_body(new_buy_rows, new_sell_rows, meta)

    msg = MIMEMultipart()
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg.attach(MIMEText(body, "plain", "utf-8"))

    try:
        with smtplib.SMTP_SSL(smtp_host, int(smtp_port or 465), timeout=20) as s:
            s.login(smtp_user, smtp_pass)
            s.sendmail(from_addr, [to_addr], msg.as_string())
        print("[INFO] メール通知を送信しました")
        return True
    except Exception as e:
        print(f"[WARN] メール通知エラー: {e}")
        return False


def notify_from_env(new_buy_rows: List[Dict], new_sell_rows: List[Dict], meta: Optional[Dict] = None) -> None:
    """環境変数から設定を読み、Discord・メールの両方に通知を試みる(未設定分は自動スキップ)。"""
    send_discord(os.environ.get("DISCORD_WEBHOOK_URL"), new_buy_rows, new_sell_rows, meta)
    send_email(
        os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        os.environ.get("SMTP_PORT", "465"),
        os.environ.get("SMTP_USER"),
        os.environ.get("SMTP_PASS"),
        os.environ.get("ALERT_FROM_ADDR"),
        os.environ.get("ALERT_TO_ADDR"),
        new_buy_rows,
        new_sell_rows,
        meta,
    )
