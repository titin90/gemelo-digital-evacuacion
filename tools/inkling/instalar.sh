#!/usr/bin/env bash
# Instala claude-inkling para el usuario actual. No sobrescribe archivos existentes.
#   - ~/.local/bin/claude-inkling                              (lanzador)
#   - ~/.config/inkling-claude-bridge/litellm_config.yaml      (puente, sin secretos)
#   - ~/.config/inkling/env                                    (claves: completar a mano, permiso 600)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"

copiar() {  # copiar <origen> <destino> [modo]
  if [ -e "$2" ]; then
    echo "ya existe, no se toca: $2"
  else
    mkdir -p "$(dirname "$2")"
    cp "$1" "$2"
    chmod "${3:-644}" "$2"
    echo "instalado: $2"
  fi
}

copiar "$DIR/claude-inkling" "$HOME/.local/bin/claude-inkling" 755
copiar "$DIR/litellm_config.example.yaml" "$HOME/.config/inkling-claude-bridge/litellm_config.yaml" 600
copiar "$DIR/env.example" "$HOME/.config/inkling/env" 600

for cmd in claude curl python3; do
  command -v "$cmd" >/dev/null 2>&1 || echo "FALTA: $cmd"
done
command -v litellm >/dev/null 2>&1 || command -v uvx >/dev/null 2>&1 || echo "FALTA: uv (o litellm[proxy])"

cat <<'EOF'

Siguiente paso:
  1. Completa ~/.config/inkling/env: INKLING_API_KEY (pídela al responsable del equipo)
     e INKLING_BRIDGE_MASTER_KEY (genera una con: openssl rand -hex 24).
  2. Abre una terminal nueva (o: . ~/.config/inkling/env) y prueba:
       claude-inkling -p "Responde solo: listo" --max-turns 1
Guía completa: docs/trabajo-con-inkling.md
EOF
