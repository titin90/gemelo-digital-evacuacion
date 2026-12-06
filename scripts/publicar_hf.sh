#!/usr/bin/env bash
# Sube la app a un Space de Hugging Face. Se sube la carpeta, no el historial de git:
# HF rechaza archivos de más de 10 MB en git sin LFS (data/llegada_vina_2024.npz pesa 16 MB).
set -euo pipefail
SPACE="${1:?uso: scripts/publicar_hf.sh usuario/nombre-del-space}"
cd "$(dirname "$0")/.."
HF="$(command -v hf || echo .venv/bin/hf)"
EXCLUIR=(".git/*" ".venv/*" "venv/*" "*/__pycache__/*" "__pycache__/*" ".pytest_cache/*" ".env" ".DS_Store" "*/.DS_Store"
         "data/chile-latest.osm.pbf" "tests/*" "tareas/*" "tools/*" "goes_fdc/*" "*_revision.html")
ARGS=()
for patron in "${EXCLUIR[@]}"; do ARGS+=(--exclude "$patron"); done
"$HF" upload "$SPACE" . . --repo-type space --commit-message "publicar app" "${ARGS[@]}"
