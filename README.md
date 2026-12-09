# Quota Guard (`agy` Plugin & Skill)

[English](#english) · [Español](#espa%C3%B1ol)

---

## English

### Table of Contents
- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Status Line (Optional)](#status-line-optional)
- [License](#license)

Plugin and skill for **Google Antigravity CLI (`agy`)** that monitors your weekly quota by splitting it into **dynamic daily partitions**, helping free-tier accounts last until the next weekly reset.

### Features
- **Dynamic daily partition:** computes `remaining_at_day_start / days_until_reset`. Unused quota rolls over to the remaining days; overspending tightens tomorrow's budget automatically.
- **Automatic lifecycle hooks (`SessionStart` & `PreInvocation`):**
  - Runs only at the start of each turn (`invocationNum == 0`) with a 120s local cache.
  - Displays inline Markdown alerts (`user_markdown`) without sending extra tokens to the model.
- **Two control modes:**
  - `warn` (default): alerts at **80%** and **100%** of today's partition.
  - `block`: stops the turn before calling the model once **100%** of today's budget is reached.
- **Optional status line:** fast (`<15ms`, cache-only) status bar below the prompt.
- **Zero external dependencies:** standard Python 3 only.

### Installation

#### Using `agy`
```bash
agy plugin install https://github.com/Alecasgal011/quota-guard
```

#### Manual (global)
```bash
git clone https://github.com/Alecasgal011/quota-guard ~/.gemini/config/plugins/quota-guard
```

### Usage
```bash
# Check current status and today's partition
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --check

# Enable strict block mode when daily partition is exceeded
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-mode block

# Switch back to warn-only mode
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-mode warn

# Protect a weekly emergency reserve (e.g. 10%)
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-reserve 10
```

### Status Line (Optional)
Add to `~/.gemini/antigravity-cli/settings.json`:
```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --statusline",
    "enabled": true,
    "stack_with_default": true
  }
}
```

### License
MIT

---

## Español

### Índice
- [Características](#caracter%C3%ADsticas)
- [Instalación](#instalaci%C3%B3n)
- [Uso](#uso)
- [Status line (opcional)](#status-line-opcional)
- [Licencia](#licencia)

Plugin y skill para **Google Antigravity CLI (`agy`)** que vigila tu cuota semanal dividiéndola en **particiones diarias dinámicas**, ayudándote a estirar el plan gratuito hasta la próxima renovación.

### Características
- **Partición diaria dinámica:** calcula `saldo_al_inicio_del_día / días_restantes_hasta_reset`. Si gastas menos un día, el sobrante se reparte entre los días siguientes; si gastas más, ajusta el presupuesto para llegar al reinicio.
- **Hooks automáticos (`SessionStart` y `PreInvocation`):**
  - Se ejecutan solo al inicio de cada turno (`invocationNum == 0`) con caché local de 120s.
  - Muestran alertas visuales en Markdown (`user_markdown`) sin enviar tokens extra al modelo.
- **Dos modos de control:**
  - `warn` (por defecto): avisa al llegar al **80%** y al superar el **100%** de la partición diaria.
  - `block`: detiene el turno antes de llamar al modelo si superas el **100%** del presupuesto de hoy.
- **Status line opcional:** barra en tiempo real (`<15ms`, solo lectura de caché) debajo del prompt.
- **Sin dependencias externas:** Python 3 estándar.

### Instalación

#### Con `agy`
```bash
agy plugin install https://github.com/Alecasgal011/quota-guard
```

#### Manual (global)
```bash
git clone https://github.com/Alecasgal011/quota-guard ~/.gemini/config/plugins/quota-guard
```

### Uso
```bash
# Ver estado actual y partición de hoy
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --check

# Activar modo bloqueo al superar la partición diaria
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-mode block

# Volver a modo solo-aviso
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-mode warn

# Reservar un % semanal para emergencias (ej. 10%)
python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --set-reserve 10
```

### Status line (opcional)
Añade a `~/.gemini/antigravity-cli/settings.json`:
```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 ~/.gemini/config/plugins/quota-guard/scripts/quota_guard.py --statusline",
    "enabled": true,
    "stack_with_default": true
  }
}
```

### Licencia
MIT
