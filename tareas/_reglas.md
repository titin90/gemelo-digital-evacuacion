# Reglas para el agente ejecutor

Eres el agente que implementa una tarea del repositorio `gemelo-digital-evacuacion`. Otro agente escribió la tarea y va a revisar tu trabajo antes de integrarlo. Sigue estas reglas en todas las tareas.

## Alcance

1. Lee la tarea completa antes de tocar nada. Lee también cada archivo que vas a modificar.
2. Modifica **solo** los archivos que la tarea lista en «Archivos». Si crees que hace falta tocar otro, no lo toques: anótalo en el informe final.
3. No cambies nombres de funciones, claves de JSON ni firmas públicas que la tarea no mencione. Otros módulos dependen de ellas.
4. No reformatees código que no cambias (sin reordenar imports, sin cambiar comillas, sin reindentar). El diff debe contener solo lo que pide la tarea.
5. No borres tests existentes ni los debilites para que pasen.

## Lo que no debes hacer

- No hagas `git commit`, `git push`, `git checkout`, `git reset` ni `git stash`. El revisor hace los commits.
- No instales paquetes con `pip install` ni modifiques el entorno global. Usa el comando de prueba de la tarea (`uv run --no-project --with ...`), que crea un entorno temporal.
- No descargues datos (Geofabrik, GOES, Copernicus, etc.) salvo que la tarea lo pida explícitamente.
- No escribas claves, tokens ni rutas personales en el código.
- No crees archivos en `data/` salvo que la tarea lo pida (`data/` no se versiona).

## Estilo

- Python 3.12. Comentarios y docstrings en español, breves.
- Sigue el estilo del archivo que editas (comillas, nombres en español, `snake_case`).
- Los valores por defecto que vienen de `docs/conclusiones-datos.md` llevan un comentario con el ID del supuesto (por ejemplo `# P5-S2`).
- Las funciones nuevas que la tarea pide deben tener tests en `tests/`. Los tests usan grafos o geometrías sintéticas pequeñas, nunca archivos de `data/`.

## Cómo terminar

1. Corre el comando de prueba de la tarea. Si falla, corrige y vuelve a correrlo. No termines con tests rojos sin decirlo.
2. Revisa tu diff con `git diff` y `git status`.
3. Responde con este informe, y nada más:

```
ESTADO: completa | parcial | bloqueada
ARCHIVOS: lista de archivos creados o modificados
TESTS: comando corrido y resultado (n passed / n failed)
CRITERIOS: cada criterio de aceptación de la tarea con [x] o [ ] y una línea de evidencia
NOTAS: dudas, supuestos que tomaste, cosas fuera de alcance que viste
```
