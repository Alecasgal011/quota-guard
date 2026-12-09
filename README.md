# Quota Guard (`agy` Plugin & Skill)

Plugin y skill para **Google Antigravity CLI (`agy`)** que vigila tu cuota semanal dividiéndola en **particiones diarias dinámicas**, ayudándote a estirar el plan gratuito hasta la próxima renovación sin quedarte sin saldo a mitad de semana.

## Características

- **Partición diaria dinámica:** calcula `saldo_al_inicio_del_día / días_restantes_hasta_reset`. Si un día gastas menos, el sobrante se reparte entre los días siguientes; si gastas más, ajusta el presupuesto para que siga llegando al reinicio.
- **Hooks automáticos (`SessionStart` y `PreInvocation`):**
  - Se ejecutan solo al inicio de cada turno (`invocationNum == 0`) con caché de 120s.
  - Muestran alertas visuales en Markdown (`user_markdown`) sin enviar tokens extra al modelo.
- **Dos modos de control:**
  - `warn` (por defecto): avisa al llegar al **80%** y al superar el **100%** de la partición diaria.
  - `block`: detiene el turno antes de llamar al modelo si superas el **100%** del presupuesto de hoy.
- **Status line opcional:** barra en tiempo real (`<15ms`, solo lectura de caché) para ver tu cuota restante debajo del prompt.
- **Sin dependencias externas:** Python 3 estándar.

## Instalación

### Desde GitHub con `agy`
```bash
agy plugin install https://github.com/Alecasgal011/quota-guard
```

### Manual (global)
Clona el repositorio en `~/.gemini/config/plugins/quota-guard`:
```bash
git clone https://github.com/Alecasgal011/quota-guard ~/.gemini/config/plugins/quota-guard
```

## Uso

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

### Status line en `~/.gemini/antigravity-cli/settings.json` (opcional)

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

## Licencia

MIT
