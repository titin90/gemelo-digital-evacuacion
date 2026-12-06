#!/usr/bin/env bash
# Lanza a Inkling 2 Mini sobre una tarea del repo y muestra su informe.
#
# Uso:
#   tools/inkling/run_tarea.sh tareas/T03-cierres-y-reloj.md
#   tools/inkling/run_tarea.sh tareas/flujo-A.md "Haz solo la subtarea A1b."
#   tools/inkling/run_tarea.sh --resume <session_id> "Correcciones de la revisión: ..."
#
# El prompt es tareas/_reglas.md + la tarea (+ instrucción adicional). Inkling puede leer,
# editar, correr uv/python3/grep/rm y ver git diff/status; no puede hacer commit ni push.
# El JSON completo queda en $INKLING_OUT (por defecto ${TMPDIR:-/tmp}/inkling-tareas).
set -uo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "Corre esto dentro del repo." >&2; exit 2; }
OUT="${INKLING_OUT:-${TMPDIR:-/tmp}/inkling-tareas}"
mkdir -p "$OUT"
TOOLS="Read Edit Write Glob Grep Bash(uv run:*) Bash(python3:*) Bash(git diff:*) Bash(git status:*) Bash(grep:*) Bash(rm:*)"
cd "$ROOT"

extra=()
if [ "${1:-}" = "--resume" ]; then
  [ $# -ge 3 ] || { echo "Uso: $0 --resume <session_id> \"mensaje\"" >&2; exit 2; }
  nombre="resume-${2:0:8}"
  prompt="$3"
  extra=(--resume "$2")
else
  [ $# -ge 1 ] && [ -f "$1" ] || { echo "Uso: $0 tareas/<tarea>.md [\"instrucción adicional\"]" >&2; exit 2; }
  if [ -n "$(git status --porcelain)" ]; then
    echo "AVISO: el árbol de trabajo tiene cambios sin commit; Inkling los verá en git diff." >&2
  fi
  nombre="$(basename "$1" .md)"
  prompt="$(cat tareas/_reglas.md "$1")"
  if [ $# -ge 2 ]; then
    prompt="$prompt

## Instrucción adicional

$2"
  fi
fi

log="$OUT/$nombre-$(date +%Y%m%d-%H%M%S).json"
echo "Lanzando Inkling ($nombre)... log: $log" >&2
timeout "${INKLING_TIMEOUT:-1800}" claude-inkling -p "$prompt" ${extra[@]+"${extra[@]}"} \
  --permission-mode acceptEdits --allowedTools "$TOOLS" --output-format json > "$log" 2>&1
code=$?

python3 - "$log" <<'PY'
import json, sys
lineas = [l for l in open(sys.argv[1], encoding="utf-8", errors="replace") if l.startswith("{")]
if not lineas:
    print("Sin respuesta JSON; revisa el log.")
    sys.exit(0)
d = json.loads(lineas[-1])
print(f"session: {d.get('session_id')}  turnos: {d.get('num_turns')}  "
      f"error: {d.get('is_error')}  duración: {d.get('duration_ms', 0) / 1000:.0f} s")
print()
print(d.get("result", ""))
PY
echo
echo "Siguiente: revisa con 'git status' y 'git diff', y corre los tests tú mismo."
exit $code
