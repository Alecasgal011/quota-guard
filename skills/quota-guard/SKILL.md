---
name: quota-guard
description: >-
  Monitors weekly Antigravity quota split into daily partitions so free-tier quota
  lasts until the weekly reset. Use when the user asks about their daily quota
  budget, how much they can use today, wants to switch between warn and block
  mode, set a weekly reserve, or optimize token usage.
---

# Quota Guard (Partición Diaria de Cuota)

Vigila tu cuota semanal dividiendo el saldo disponible entre los días que faltan hasta la renovación (`agy usage --json`), para que no se agote antes de tiempo.

## Cómo funciona automáticamente

- **Hooks activos (`SessionStart` y `PreInvocation`)**: consultan la cuota con caché de 120s (0 tokens al modelo) y te muestran un aviso en pantalla al llegar al **80%** (alerta) o al **100%** (partición diaria excedida).
- **Modo `warn` (por defecto)**: avisa sin cortar el flujo.
- **Modo `block`**: detiene el turno antes de llamar al modelo si superas el 100% de la partición de hoy.

## Comandos rápidos

Ejecuta el script [quota_guard.py](../../scripts/quota_guard.py):

- **Ver estado y partición de hoy:**
  `python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --check`
- **Activar bloqueo estricto al superar la partición diaria:**
  `python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-mode block`
- **Volver a modo solo-aviso:**
  `python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-mode warn`
- **Proteger una reserva semanal (ej. 10% para emergencias):**
  `python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-reserve 10`
