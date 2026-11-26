from __future__ import annotations

import base64
import json
import os
import platform
import re
import shlex
import subprocess
import threading
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

import psutil
import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

APP_NAME = "J.A.R.V.I.S."
WORKSPACE = Path(os.getenv("JARVIS_WORKSPACE", Path.home() / "JarvisWorkspace")).expanduser().resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)
REMINDER_FILE = WORKSPACE / ".reminders.json"
reminder_lock = threading.Lock()

# Deliberately limited: never pass user-provided text to a shell.
APP_ALLOWLIST = {
    "calculator": {"Windows": ["calc.exe"], "Darwin": ["open", "-a", "Calculator"], "Linux": ["gnome-calculator"]},
    "notepad": {"Windows": ["notepad.exe"], "Darwin": ["open", "-a", "TextEdit"], "Linux": ["gedit"]},
}
SITE_ALLOWLIST = {
    "google": "https://www.google.com", "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com", "calendar": "https://calendar.google.com",
}


def _read_reminders():
    try:
        data = json.loads(REMINDER_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _write_reminders(items):
    temp = REMINDER_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(REMINDER_FILE)


def _local_request_guard():
    host = request.host.split(":", 1)[0].strip("[]").lower()
    if host not in {"localhost", "127.0.0.1", "::1"}:
        return jsonify(error="This local assistant only accepts localhost requests."), 403
    origin = request.headers.get("Origin")
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and origin:
        if not re.match(r"^https?://(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$", origin, re.I):
            return jsonify(error="Cross-origin requests are not allowed."), 403
    return None


@app.before_request
def guard_local_requests():
    return _local_request_guard()


def system_status():
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(str(WORKSPACE.anchor))
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    try:
        cpu_temp = None
        temps = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else {}
        cpu_temp = next((round(t.current, 1) for group in temps.values() for t in group if t.current), None)
    except (OSError, AttributeError):
        cpu_temp = None
    return {
        "cpu_percent": psutil.cpu_percent(interval=None),
        "memory_percent": memory.percent, "memory_used_gb": round(memory.used / 1024**3, 1),
        "memory_total_gb": round(memory.total / 1024**3, 1),
        "disk_percent": disk.percent, "platform": f"{platform.system()} {platform.release()}",
        "temperature_c": cpu_temp,
        "battery_percent": battery.percent if battery else None,
        "battery_plugged": battery.power_plugged if battery else None,
        "gpu": "GPU telemetry requires a vendor-specific optional integration",
        "workspace": str(WORKSPACE), "online_ai": bool(os.getenv("OPENAI_API_KEY")),
        "home_assistant": bool(os.getenv("HOME_ASSISTANT_URL") and os.getenv("HOME_ASSISTANT_TOKEN")),
    }


def ai_reply(text, history=None):
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    messages = [{"role": "system", "content": (
        "You are JARVIS, a concise, helpful personal assistant. Understand English, Hindi, and Hinglish; "
        "reply in the language the user used. You cannot claim to control devices or access files unless a tool result says so. "
        "For consequential actions, ask the user to confirm in the app."
    )}]
    for item in (history or [])[-8:]:
        if isinstance(item, dict) and item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
            messages.append({"role": item["role"], "content": item["content"][:1500]})
    messages.append({"role": "user", "content": text[:4000]})
    try:
        response = requests.post("https://api.openai.com/v1/chat/completions", timeout=25,
            headers={"Authorization": f"Bearer {key}"},
            json={"model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"), "messages": messages, "temperature": 0.5})
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, KeyError, ValueError):
        return None


def home_assistant(text):
    """Only call configured, fixed Home Assistant service targets; never accept arbitrary URLs/entities."""
    url, token, entity = (os.getenv("HOME_ASSISTANT_URL"), os.getenv("HOME_ASSISTANT_TOKEN"), os.getenv("HA_LIGHT_ENTITY"))
    if not (url and token and entity and re.fullmatch(r"[a-z_]+\.[a-zA-Z0-9_]+", entity)):
        return None
    lowered = text.lower()
    match = re.search(r"\b(turn on|switch on|turn off|switch off|on|off)\b|(?:चालू|बंद)", lowered)
    if not match or not re.search(r"\b(light|lights|लाइट|बत्ती)\b", lowered):
        return None
    enabled = match.group(0) in {"turn on", "switch on", "on", "चालू"}
    service = "turn_on" if enabled else "turn_off"
    base = url.rstrip("/")
    if not re.match(r"^https?://(localhost|127\.0\.0\.1|[\w.-]+)(:\d+)?$