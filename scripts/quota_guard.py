#!/usr/bin/env python3
"""Quota Guard: monitors weekly Antigravity quota by daily partitions.

Tracks remaining quota from `agy usage --json`, splits spendable quota across
remaining days until the weekly reset, and warns (or optionally blocks) when
daily usage approaches or exceeds today's partition.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CONFIG_PATH = DATA_DIR / "config.json"
STATE_PATH = DATA_DIR / "state.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "mode": "warn",  # "warn" | "block"
    "warn_threshold_pct": 80.0,
    "block_threshold_pct": 100.0,
    "cache_ttl_seconds": 120,
    "reserve_pct": 0.0,
}


def load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    """Load JSON file or return a shallow copy of default."""
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return dict(default)


def save_json(path: Path, data: dict[str, Any]) -> None:
    """Atomically write JSON data to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def parse_iso_utc(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp string into a UTC-aware datetime."""
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def fetch_usage_from_cli(timeout_sec: int = 12) -> dict[str, Any] | None:
    """Call `agy usage --json` and extract remaining_fraction and reset_time."""
    try:
        proc = subprocess.run(
            ["agy", "usage", "--json"],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        payload = json.loads(proc.stdout)
        groups = payload.get("command", {}).get("data", {}).get("groups", [])
        if not groups:
            return None
        # Pick the tightest remaining_fraction across available weekly buckets.
        best_bucket: dict[str, Any] | None = None
        for group in groups:
            for bucket in group.get("buckets", []):
                if "remaining_fraction" in bucket and "reset_time" in bucket:
                    if best_bucket is None or bucket["remaining_fraction"] < best_bucket["remaining_fraction"]:
                        best_bucket = {
                            "group": group.get("name", "Gemini Models"),
                            "remaining_fraction": float(bucket["remaining_fraction"]),
                            "reset_time": str(bucket["reset_time"]),
                        }
        return best_bucket
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, ValueError):
        return None


def get_config() -> dict[str, Any]:
    """Load config merged with defaults."""
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(load_json(CONFIG_PATH, {}))
    return cfg


def refresh_state(force: bool = False, cache_ttl: int = 120) -> dict[str, Any]:
    """Return quota state, refreshing from `agy usage --json` if stale."""
    state = load_json(STATE_PATH, {})
    now = datetime.now(timezone.utc)

    stale = force or "remaining_fraction" not in state or "reset_time" not in state
    if not stale and "last_fetched_at" in state:
        try:
            last_dt = parse_iso_utc(state["last_fetched_at"])
            if (now - last_dt).total_seconds() >= cache_ttl:
                stale = True
        except ValueError:
            stale = True

    if stale:
        fresh = fetch_usage_from_cli()
        if fresh is not None:
            old_reset = state.get("reset_time")
            if old_reset and old_reset != fresh["reset_time"]:
                # Weekly cycle rolled over; reset daily snapshots and notifications.
                state["days"] = {}
                state["notified"] = {}
            state["group"] = fresh["group"]
            state["remaining_fraction"] = fresh["remaining_fraction"]
            state["reset_time"] = fresh["reset_time"]
            state["last_fetched_at"] = now.isoformat().replace("+00:00", "Z")
            save_json(STATE_PATH, state)

    return state


def compute_metrics(state: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any] | None:
    """Compute today's partition, usage, and warning level from state."""
    if "remaining_fraction" not in state or "reset_time" not in state:
        return None

    now_utc = datetime.now(timezone.utc)
    local_today = datetime.now().strftime("%Y-%m-%d")

    remaining = max(0.0, min(1.0, float(state["remaining_fraction"])))
    reset_dt = parse_iso_utc(str(state["reset_time"]))
    seconds_left = max(0.0, (reset_dt - now_utc).total_seconds())
    days_remaining = max(1, min(7, math.ceil(seconds_left / 86400.0)))

    days_map = state.setdefault("days", {})
    day_entry = days_map.get(local_today)
    if not isinstance(day_entry, dict) or "start_remaining" not in day_entry:
        day_start = remaining
        days_map[local_today] = {"start_remaining": day_start}
        save_json(STATE_PATH, state)
    else:
        day_start = float(day_entry["start_remaining"])
        if remaining > day_start:
            day_start = remaining
            days_map[local_today]["start_remaining"] = day_start
            save_json(STATE_PATH, state)

    reserve_frac = max(0.0, min(0.5, float(cfg.get("reserve_pct", 0.0)) / 100.0))
    spendable_day_start = max(0.0, day_start - reserve_frac)
    daily_budget = spendable_day_start / days_remaining
    used_today = max(0.0, day_start - remaining)

    if daily_budget > 1e-9:
        pct_of_daily = (used_today / daily_budget) * 100.0
    else:
        pct_of_daily = 100.0 if used_today > 0 else 0.0

    warn_pct = float(cfg.get("warn_threshold_pct", 80.0))
    block_pct = float(cfg.get("block_threshold_pct", 100.0))

    if pct_of_daily >= block_pct:
        level = "over"
    elif pct_of_daily >= warn_pct:
        level = "warn"
    else:
        level = "ok"

    hours_total = int(seconds_left // 3600)
    rem_days = hours_total // 24
    rem_hours = hours_total % 24
    reset_local = reset_dt.astimezone().strftime("%Y-%m-%d %H:%M")

    return {
        "group": state.get("group", "Gemini Models"),
        "local_date": local_today,
        "remaining_pct": remaining * 100.0,
        "day_start_pct": day_start * 100.0,
        "used_today_pct": used_today * 100.0,
        "daily_budget_pct": daily_budget * 100.0,
        "ideal_daily_pct": 100.0 / 7.0,
        "pct_of_daily": pct_of_daily,
        "days_remaining": days_remaining,
        "reset_in": f"{rem_days}d {rem_hours}h",
        "reset_local": reset_local,
        "reserve_pct": reserve_frac * 100.0,
        "level": level,
        "mode": str(cfg.get("mode", "warn")),
        "last_fetched_at": state.get("last_fetched_at", ""),
    }


def format_markdown_alert(m: dict[str, Any], blocked: bool = False) -> str:
    """Build a concise Spanish markdown alert for the user."""
    if blocked:
        header = "### 🛑 Límite diario de Quota Guard alcanzado (modo bloqueo)"
        advice = (
            "Has superado la partición de hoy para estirar tu cuota semanal hasta el "
            f"**{m['reset_local']}** ({m['reset_in']}).\n"
            "- Para continuar hoy igualmente en modo solo-aviso, ejecuta:\n"
            "  `python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-mode warn`"
        )
    elif m["level"] == "over":
        header = "### 🔴 Aviso de cuota: te has pasado de la partición de hoy"
        advice = (
            "A este ritmo podrías agotar la cuota antes de la renovación. "
            "Usa `/compact` o cambia a tareas cortas con `--effort low`."
        )
    else:
        header = "### 🟡 Aviso de cuota: cerca del límite diario"
        advice = (
            "Ya llevas más del 80% de tu partición de hoy. "
            "Mantén respuestas cortas o usa `/compact` para ahorrar tokens."
        )

    return (
        f"{header}\n"
        f"- **Consumido hoy:** `{m['used_today_pct']:.2f}%` de `{m['daily_budget_pct']:.2f}%` "
        f"({m['pct_of_daily']:.0f}% de tu partición diaria)\n"
        f"- **Cuota semanal restante:** `{m['remaining_pct']:.1f}%` "
        f"(quedan `{m['days_remaining']}` días hasta `{m['reset_local']}`)"
        + (f"\n\n{advice}" if advice else "")
    )


def cmd_statusline() -> int:
    """Print fast 1-line status bar from cache only."""
    cfg = get_config()
    state = load_json(STATE_PATH, {})
    m = compute_metrics(state, cfg)
    if m is None:
        print("Cuota: sin datos (usa /quota-guard)")
        return 0

    green = "\033[32m"
    yellow = "\033[33m"
    red = "\033[31m"
    reset = "\033[0m"

    if m["level"] == "over":
        color = red
        prefix = "CUOTA EXCEDIDA"
    elif m["level"] == "warn":
        color = yellow
        prefix = "Cuota alerta"
    else:
        color = green
        prefix = "Cuota"

    print(
        f"{color}{prefix}: {m['remaining_pct']:.1f}% | "
        f"Hoy: {m['used_today_pct']:.1f}%/{m['daily_budget_pct']:.1f}% ({m['pct_of_daily']:.0f}%) | "
        f"Reset: {m['reset_in']}{reset}"
    )
    return 0


def read_hook_stdin() -> dict[str, Any]:
    """Read JSON payload from hook stdin safely."""
    try:
        raw = sys.stdin.read()
        if raw.strip():
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def cmd_hook_session_start() -> int:
    """SessionStart hook: refresh cache and warn user if already near/over daily limit."""
    _ = read_hook_stdin()
    cfg = get_config()
    state = refresh_state(force=False, cache_ttl=int(cfg.get("cache_ttl_seconds", 120)))
    m = compute_metrics(state, cfg)
    if m is None or m["level"] == "ok":
        print("{}")
        return 0

    alert = format_markdown_alert(m, blocked=False)
    print(
        json.dumps(
            {
                "injectSteps": [
                    {
                        "systemMessage": {
                            "systemMessage": "",
                            "metadata": {"user_markdown": alert},
                        }
                    }
                ]
            },
            ensure_ascii=False,
        )
    )
    return 0


def cmd_hook_pre_invocation() -> int:
    """PreInvocation hook: check daily partition on turn start (invocationNum == 0)."""
    payload = read_hook_stdin()
    if int(payload.get("invocationNum", 0)) != 0:
        print("{}")
        return 0

    cfg = get_config()
    state = refresh_state(force=False, cache_ttl=int(cfg.get("cache_ttl_seconds", 120)))
    m = compute_metrics(state, cfg)
    if m is None:
        print("{}")
        return 0

    if m["level"] == "over" and m["mode"] == "block":
        msg = format_markdown_alert(m, blocked=True)
        print(
            json.dumps(
                {
                    "injectSteps": [{"errorMessage": {"userMessage": msg}}],
                    "terminationBehavior": "terminate",
                },
                ensure_ascii=False,
            )
        )
        return 0

    if m["level"] == "ok":
        print("{}")
        return 0

    conv_id = str(payload.get("conversationId", "default"))
    local_today = m["local_date"]
    notified = state.setdefault("notified", {})
    prev = notified.get(conv_id, {})
    same_day = prev.get("date") == local_today
    prev_level = prev.get("level") if same_day else None
    turns_since = int(prev.get("turns_since", 0)) + 1 if same_day else 1

    should_notify = False
    if m["level"] == "warn" and prev_level not in ("warn", "over"):
        should_notify = True
    elif m["level"] == "over":
        # Notify immediately when crossing into 'over', then remind every 3 turns.
        if prev_level != "over" or turns_since >= 3:
            should_notify = True
            turns_since = 0

    notified[conv_id] = {
        "date": local_today,
        "level": m["level"] if (should_notify or prev_level == "over") else (prev_level or m["level"]),
        "turns_since": turns_since,
    }
    save_json(STATE_PATH, state)

    if not should_notify:
        print("{}")
        return 0

    alert = format_markdown_alert(m, blocked=False)
    print(
        json.dumps(
            {
                "injectSteps": [
                    {
                        "systemMessage": {
                            "systemMessage": "",
                            "metadata": {"user_markdown": alert},
                        }
                    }
                ],
                "terminationBehavior": "",
            },
            ensure_ascii=False,
        )
    )
    return 0


def cmd_check(force_refresh: bool, as_json: bool) -> int:
    """Print detailed quota and daily partition status."""
    cfg = get_config()
    state = refresh_state(force=force_refresh, cache_ttl=int(cfg.get("cache_ttl_seconds", 120)))
    m = compute_metrics(state, cfg)
    if m is None:
        if as_json:
            print(json.dumps({"error": "No quota data available"}))
        else:
            print("No se pudo obtener la cuota desde `agy usage --json`.")
        return 1

    if as_json:
        print(json.dumps(m, indent=2, ensure_ascii=False))
        return 0

    status_label = {"ok": "OK", "warn": "ALERTA (>=80%)", "over": "EXCEDIDA (>=100%)"}[m["level"]]
    print(f"Estado de particion diaria: {status_label} [modo: {m['mode']}]")
    print(f"- Grupo: {m['group']}")
    print(f"- Cuota semanal restante: {m['remaining_pct']:.2f}% (inicio del dia: {m['day_start_pct']:.2f}%)")
    print(f"- Consumido hoy: {m['used_today_pct']:.2f}% / {m['daily_budget_pct']:.2f}% ({m['pct_of_daily']:.1f}% de hoy)")
    print(f"- Particion base (1/7): {m['ideal_daily_pct']:.2f}%/dia | Dias hasta reset: {m['days_remaining']}")
    print(f"- Proxima renovacion: {m['reset_local']} (en {m['reset_in']})")
    if m["reserve_pct"] > 0:
        print(f"- Reserva protegida: {m['reserve_pct']:.1f}%")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Quota Guard for Antigravity CLI")
    parser.add_argument("--statusline", action="store_true", help="Fast cached 1-line status bar")
    parser.add_argument("--hook-session-start", action="store_true", help="Run SessionStart hook")
    parser.add_argument("--hook-pre-invocation", action="store_true", help="Run PreInvocation hook")
    parser.add_argument("--check", action="store_true", help="Check current daily partition status")
    parser.add_argument("--refresh", action="store_true", help="Force refresh from `agy usage --json`")
    parser.add_argument("--json", action="store_true", help="Output JSON for --check")
    parser.add_argument("--set-mode", choices=["warn", "block"], help="Set limit mode: warn or block")
    parser.add_argument("--set-reserve", type=float, help="Set weekly reserve percentage (0-50)")
    args = parser.parse_args()

    if args.set_mode is not None or args.set_reserve is not None:
        cfg = get_config()
        if args.set_mode is not None:
            cfg["mode"] = args.set_mode
        if args.set_reserve is not None:
            cfg["reserve_pct"] = max(0.0, min(50.0, args.set_reserve))
        save_json(CONFIG_PATH, cfg)
        print(f"Configuracion actualizada: mode={cfg['mode']}, reserve_pct={cfg['reserve_pct']}%")
        return 0

    if args.statusline:
        return cmd_statusline()
    if args.hook_session_start:
        return cmd_hook_session_start()
    if args.hook_pre_invocation:
        return cmd_hook_pre_invocation()

    return cmd_check(force_refresh=args.refresh or args.check, as_json=args.json)


if __name__ == "__main__":
    raise SystemExit(main())
