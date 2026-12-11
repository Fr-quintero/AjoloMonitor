# Auditoría 2026-12-11 — punto de partida (Fase 0)

Medido el 2026-12-11 antes de borrar nada.

## Repo

- Rama `feature/panel-ajolocode`, último commit `f60e143`, árbol limpio (sin cambios pendientes).
- 165 archivos versionados y 102 commits.
- Respaldo: rama `backup/antes-limpieza-2026-12-11` (= `f60e143`), subida a `origin`.

## Tamaños

| Qué | Tamaño |
|---|---|
| Carpeta `ajolomonitor/` en disco (incluye `__pycache__`) | 1.15 MB |
| Carpeta `ajolomonitor/`, solo archivos versionados | 0.63 MB |
| `.exe` instalado `C:\Users\lquinteroa\AjoloMonitor\AjoloMonitor.exe` | 17.04 MB (17,868,442 bytes) |

## Tiempo de arranque en la PC

Medido con `Start-Process` (equivale al doble clic), cerrando antes el `.exe` y su ventana. La ventana
de la PC es una ventana de Edge en modo app con título "AjoloMonitor".

| Corrida | Servidor 8765 responde | Ventana visible |
|---|---|---|
| 1 | 3.3 s | 3.6 s |
| 2 | 2.7 s | 2.9 s |
| 3 | 2.7 s | 3.1 s |

Mediana: **3.1 s** hasta la ventana visible.

## Archivos que se borrarán (Fase 1 y Fase 2)

Raíz: `C:\Users\lquinteroa\Documents\01 PROYECTOS\AjoloMonitor\`

| Archivo | Bytes | Fase |
|---|---|---|
| `ajolomonitor\update.py` | 15,114 | 1 |
| `ajolomonitor\codex.py` | 10,637 | 2 |
| `ajolomonitor\gemini.py` | 12,924 | 2 |
| `ajolomonitor\games.py` | 9,273 | 2 |
| `ajolomonitor\gameart.py` | 10,665 | 2 |
| `ajolomonitor\fps.py` | 14,613 | 2 |
| `ajolomonitor\photos.py` | 7,708 | 2 |
| `ajolomonitor\media.py` | 31,399 | 2 |
| `ajolomonitor\web\app\16-music.js` | 2,914 | 2 |
| `ajolomonitor\web\app\17-game.js` | 3,164 | 2 |
| `ajolomonitor\web\app\18-nowplaying.js` | 2,649 | 2 |
| `ajolomonitor\web\app\24-photos.js` | 2,774 | 2 |
| `docs\screenshots\game.png` | 43,802 | 2 |
| `docs\screenshots\music.png` | 30,764 | 2 |
| `docs\screenshots\photos.png` | 28,010 | 2 |
| `docs\screenshots\theme-light.png` | 34,775 | 2 |
| `docs\screenshots\theme-neon.png` | 52,341 | 2 |
| `docs\screenshots\theme-terracotta.png` | 34,275 | 2 |

Pruebas que dependen de esos módulos y se actualizan o borran con ellos: `tests\test_update.py`,
`tests\test_codex.py`, `tests\test_gemini.py`, `tests\test_media.py`, y partes de `tests\test_demo.py`
y `tests\test_basics.py`.

`docs\screenshots\` tiene 9 PNG. Se quedan `hardware.png`, `pc.png` y `ai.png` (o se reemplazan por
capturas nuevas de la tablet).

## Dependencias encontradas antes de borrar (para no romper nada)

- `update.py` también da `ssl_context()`, que usan `agenda.py`, `deepseek.py` y `google_auth.py` (DeepSeek
  y Google). Antes de borrarlo hay que mover esa función a un módulo propio; si no, se rompe DeepSeek.
- `media.py` (`MediaSource`, en `sources.py`) es lo que hace funcionar los botones chicos de música de la
  pantalla PC (anterior, reproducir/pausa, siguiente; `29-control.js`). Si se borra, esos botones dejan de
  funcionar. Hay que decidir si se borra o se conserva.
- `games.py` lo usan `activity.py` (`GameFinder`, `system_program`) y `panel.py` (`same_exe`). `fps.py` lo
  usan `activity.py`, `games.py` y `sources.py`.
- `photos.py` lo importan `cli.py` y `panel.py`. `gemini.py` importa de `codex.py`.

## Fase 2 — resultado

Borrados (31 archivos): los 7 `.py` de la lista + `images.py` e `icons.py` (solo servían a Música y Juego),
los 4 `.js` de la lista + `15-images.js` (lo mismo), `demo-cover.svg`, `demo-game.svg`, `demo-game-icon.svg`,
los 6 PNG viejos de `docs/screenshots/` y 8 pruebas de esos módulos (`test_codex`, `test_gemini`, `test_games`,
`test_fps`, `test_photos`, `test_media`, `test_images`, `test_storeart`).

Ajustados para no dejar nada colgando: `activity.py` (sin detección de juegos), `config.py` (sin `game_mode`,
`photo_seconds`, listas de juegos ni carpeta de fotos), `sources.py`, `cli.py`, `server.py` (sin `/art`, `/photos`,
`/photo`, `/media`), `panel.py` (sin pestañas Games y Display ni checks de FPS y "Now playing"), `demo.py`,
`shapes.py`, la página (pantallas, ajustes, bloques GAME y SONANDO de la pantalla PC) y la ventana de PC.

Se quedan: los botones chicos de la pantalla PC (anterior, play/pausa, siguiente, Silenciar, Bloquear,
Suspender), que usan `pccontrol.py` (teclas multimedia de Windows), no `media.py`. `renderPhone` (batería del
teléfono en la barra) vivía en `18-nowplaying.js` y pasó a `14-battery.js`.

Código versionado de `ajolomonitor/`: 0.63 MB → 0.46 MB. Pruebas: 239 pasan, mypy limpio.

## Fase 3 — resultado

- `README.md` reescrito en español con la estructura del anexo (de 722 a 91 líneas). Capturas nuevas tomadas
  en la MatePad T 10s en horizontal (versión de código): `hardware.png`, `credits.png` (sustituye a `ai.png`) y `pc.png`.
- `CHANGELOG.md`: entrada "2026-12-11 — Limpieza auditoría" arriba; el historial 0.1.0–0.18.0 queda marcado como
  heredado de SpareScreen y sin enlaces a sus releases.
- `ROADMAP.md` borrado (era el plan del proyecto original: temas, Fotos, Juego...). `CLAUDE.md` ya no lo menciona.
- `docs/AJOLOCODE-ESTRUCTURA.md` al día (sin Codex/Gemini/Música/Fotos/Juego/temas; 239 pruebas).
- `gustacassel` en `.md`: solo README (enlace a SpareScreen y Créditos); además en LICENSE y en los ajustes de la app.

## Fase 4 — verificación final

| Qué | Resultado |
|---|---|
| `pytest tests/ -q` | 239 pasan, 0 fallan; mypy limpio |
| Arranque (ventana visible) | 3.2 / 3.2 / 2.8 s, mediana 3.2 s (antes 3.1 s) |
| `.exe` | 17.04 MB → 16.05 MB (−0.99 MB); sin los 4 paquetes `winrt-*` de "Now playing" |
| Código versionado `ajolomonitor/` | 0.63 MB → 0.46 MB (−0.17 MB) |
| Hoy | `state: off`, no se dibuja (prueba `test_screen_off_loads_nothing`: sin hilo ni consulta) |
| Actualizaciones | ningún aviso en ventana, Status ni ajustes |
| Red 3 min | solo Google (Antigravity), Anthropic (límites de Claude) y Microsoft; nada a GitHub |
| MatePad acostada 960x576 | sin cortes ni scroll, CPU y RAM lado a lado, 20/20 swipes bien |
| MatePad de pie 600x936 | sin cortes, 20/20 swipes bien, el arrastre corto regresa |
| Motorola One | no verificado (no estaba conectado) |

Nota: la página puede medir 2 px más ancha que la pantalla: es la protección antiquemado
(`translate` de 2-3 px cada 5 min en `03-night.js`), con `overflow-x: hidden`; el dedo no la desplaza.

`.exe` nuevo: `C:\Users\lquinteroa\AjoloMonitor\ajolomonitor-nuevo.exe` (no sustituye a `AjoloMonitor.exe`).
