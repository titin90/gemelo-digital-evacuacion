# Trabajar con Inkling 2 Mini

Cómo usar Inkling 2 Mini como agente ejecutor de las tareas del repo. Así se hicieron T01 y T02, y cualquiera de los tres flujos lo puede usar (`docs/plan-trabajo.md`).

## La idea

| Rol | Quién | Qué hace |
| --- | --- | --- |
| Planificar y revisar | Tú (o tu Claude) | Elige o escribe la tarea, lanza a Inkling, revisa el diff, corre los tests y hace el commit |
| Ejecutar | Inkling 2 Mini | Implementa la tarea siguiendo `tareas/_reglas.md`; no hace commits |

Inkling corre **dentro de Claude Code**: `claude-inkling` es el mismo CLI `claude` con Inkling 2 Mini como modelo. Un puente LiteLLM local (`127.0.0.1:4141`) traduce entre la API que usa Claude Code y la API compatible con OpenAI de Inkling. Por eso Inkling puede leer y editar archivos y correr comandos, igual que Claude Code, pero solo con las herramientas que le permitas.

Inkling sigue bien instrucciones cerradas. No conviene pedirle decisiones de diseño: esas van en la tarea.

## Instalación (una vez por persona)

Requisitos: Claude Code (`claude`), `uv` (o `litellm[proxy]`), `curl` y `python3`. En Windows, dentro de WSL.

```bash
tools/inkling/instalar.sh
```

El instalador copia, **sin sobrescribir** lo que ya exista:

| Archivo | Qué es | Secretos |
| --- | --- | --- |
| `~/.local/bin/claude-inkling` | Lanzador: levanta el puente si no está corriendo y abre `claude` apuntando a él | No |
| `~/.config/inkling-claude-bridge/litellm_config.yaml` | Configuración del puente; lee las claves de variables de entorno | No |
| `~/.config/inkling/env` | Claves (permiso 600) | **Sí: completar a mano** |

Completa `~/.config/inkling/env`:

- `INKLING_API_KEY`: pídela al responsable del equipo. **Nunca** la subas al repo ni la pegues en un chat o en una tarea.
- `INKLING_BRIDGE_MASTER_KEY`: clave local del puente, no es de Inkling. Genérala con `openssl rand -hex 24`.

Prueba:

```bash
. ~/.config/inkling/env        # o abre una terminal nueva
claude-inkling -p "Responde solo: listo" --max-turns 1
```

## Ciclo de una tarea

1. **Prepara el árbol.** Estás en la rama de tu flujo, con `git status` limpio. Inkling ve todo lo que hay en `git diff`; si hay cambios a medias, su informe los mezcla con los suyos.
2. **Lanza:**
   ```bash
   tools/inkling/run_tarea.sh tareas/T03-cierres-y-reloj.md
   # una subtarea de un flujo:
   tools/inkling/run_tarea.sh tareas/flujo-A.md "Haz solo la subtarea A1b."
   ```
   El prompt es `tareas/_reglas.md` + la tarea. Inkling puede leer, editar, correr `uv run`, `python3`, `grep` y `rm`, y ver `git diff`/`git status`; no puede hacer commit, push ni cambiar de rama. Al terminar, el script muestra el `session_id` y el informe (estado, archivos, tests, criterios, notas). El JSON completo queda en `${TMPDIR:-/tmp}/inkling-tareas/`.
3. **Revisa tú.** No te quedes con el informe:
   - `git status` y `git diff`: ¿toca solo los archivos de la tarea?
   - Recorre los criterios de aceptación con sus comandos.
   - Corre los tests: `uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q`.
   - Busca otros usos de lo que cambió (`grep -rn "nombre_de_la_funcion" src app scripts`). Inkling no los busca por su cuenta.
4. **Corrige en la misma sesión** (conserva el contexto, máximo 3 vueltas):
   ```bash
   tools/inkling/run_tarea.sh --resume <session_id> "Revisión de T03: (1) ... (2) ... Corre el comando de prueba y responde con el formato de informe."
   ```
   Numera las correcciones, nombra archivo y función, y autoriza explícitamente cualquier archivo fuera de la lista de la tarea. Si después de 3 vueltas no queda, divide la tarea o termínala a mano.
5. **Commit tuyo**, uno por tarea:
   ```
   A1: cierres en la app y reloj de decisión real

   - qué cambió, en 2 a 5 líneas

   Ejecutado por Inkling 2 Mini según tareas/T03-cierres-y-reloj.md; revisado.
   ```

### Si lo detienes a mitad de camino

Quedan cambios parciales en el árbol. Míralos con `git diff`. Si los quieres conservar, guárdalos como parche (`git diff > /tmp/tarea-parcial.patch`). Para descartarlos, `git checkout -- <archivos>` y borra los archivos nuevos. Después relanza la tarea desde cero.

### Trabajar mientras Inkling corre

No edites la misma carpeta mientras Inkling trabaja, y no lances dos tareas en la misma carpeta: cada sesión vería los cambios de la otra. Si quieres seguir trabajando en paralelo, usa otro árbol de trabajo:

```bash
git worktree add -b flujo-a-inkling ../gemelo-inkling flujo-a-incendio   # rama nueva desde la tuya
cd ../gemelo-inkling && tools/inkling/run_tarea.sh tareas/T06-isocronas-a-cierres.md
# revisada y commiteada allá, tráela a tu rama:
cd - && git merge flujo-a-inkling && git worktree remove ../gemelo-inkling
```

## Cómo escribir una tarea para Inkling

Usa como modelo `tareas/T03` a `T07`. Cada tarea tiene:

| Sección | Qué lleva |
| --- | --- |
| Encabezado | Flujo, dependencias y tamaño |
| Contexto | El problema y por qué, con referencias (`archivo.py::funcion`, ID de supuesto) |
| Archivos | **Lista cerrada** de archivos a crear o modificar. Inkling no toca otros |
| Qué hacer | Pasos concretos: nombres de funciones, firmas, claves de JSON, valores por defecto con su ID (`# P5-S2`) |
| Tests | Casos con **valores esperados ya calculados** y datos sintéticos (nunca `data/`) |
| Criterios de aceptación | Casillas verificables, idealmente con un comando (`grep`, `py_compile`, conteos) |
| Comando de prueba | El comando exacto, con las dependencias de `uv run --with` |

Tamaño: que quepa en una sesión. Inkling responde hasta unos 16k tokens por mensaje; una tarea «grande» como T06 ya está en el límite.

## Lo que aprendimos con T01 y T02

| Qué pasó | Lección |
| --- | --- |
| T01: escribió `uv run scripts/...` en el README porque la tarea decía «comandos», pero esos scripts no declaran dependencias | Ejecuta las instrucciones al pie de la letra: si la tarea es ambigua, el resultado también |
| T01: escribió «Gémelo» con tilde | Revisa también los textos, no solo el código |
| T02: corrigió `get_edge_data` en el simulador pero no en `intervenciones.py`, que tenía el mismo problema y no estaba en la lista | No busca otros llamadores: el revisor hace `grep` de lo que cambió |
| Al escribir T06, un valor esperado de test estaba mal calculado | Calcula a mano los valores esperados antes de entregar la tarea |
| T01 tomó ~20 s (24 turnos) y T02 ~55 s (20 turnos); cada corrección, 5 a 15 s | Es rápido: conviene una revisión cuidadosa y otra vuelta antes que aceptar algo dudoso |

## Mensajes normales y problemas comunes

| Mensaje o síntoma | Qué significa |
| --- | --- |
| `claude.ai connectors are disabled because ANTHROPIC_API_KEY or another auth source is set` | Normal: `claude-inkling` usa el puente, no tu sesión de claude.ai |
| `[claude-code:unrecognized_model] {"model":"inkling-2-mini"}` | Normal: Claude Code no conoce el nombre del modelo, pero funciona |
| `Dropping reasoning=... lacks supports_reasoning` en el log del puente | Normal: Inkling no recibe el parámetro de razonamiento |
| `LiteLLM bridge failed to start` | Mira `~/.config/inkling-claude-bridge/proxy.log`. Si el puerto 4141 está ocupado, usa otro con `INKLING_CLAUDE_BRIDGE_PORT` |
| `INKLING_API_KEY is missing` | Falta completar `~/.config/inkling/env` o cargarlo en la terminal |
| El costo en dólares que muestra el JSON | Estimación de Claude Code, no la tarifa real de Inkling |

## Seguridad

- Las claves viven solo en `~/.config/inkling/env`. El repo trae plantillas sin valores.
- Todo lo que Inkling lee se envía al servicio de Inkling. No le pidas leer archivos con secretos (`.env`, credenciales) ni le pases datos personales.
- Inkling no puede hacer commit ni push: lo que llega a `main` siempre pasó por la revisión de una persona.
