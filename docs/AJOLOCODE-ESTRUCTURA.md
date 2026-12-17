# AjoloMonitor — mapa del código (fork AJOLOCODE)

Base: SpareScreen v0.18.0 (MIT, ver README › Créditos; commit `52e1aae`), rama `feature/panel-ajolocode`.

## Cómo fluye un dato

```
sources.py / claude.py / ...      server.py                      web/app/*.js (teléfono)
  Source.read()  ── cada 1 s ──►  start_sampler() arma un        20-data.js render(data)
  (una por fuente)                snapshot {nombre: read()}  ──►  ──► renderHardware / renderCredits /
                                  y lo empuja por SSE /events     renderPc / renderBanner ...
```

- El sampler llama **todas** las fuentes en **un solo hilo, cada segundo**. Si una fuente
  lanza excepción, solo esa queda como `{"error": ...}`; las demás siguen.
- **Consecuencia:** una fuente que hace peticiones HTTP (DeepSeek, etc.) **no** puede pedir
  dentro de `read()`: debe pedir en su propio hilo con caché (patrón de `deepseek.py`) y que
  `read()` solo devuelva lo último guardado.

## Qué archivo hace qué

| Archivo | Qué hace |
|---|---|
| `cli.py` | Punto de entrada `ajolomonitor`: lee argumentos (`--port`, `--no-usb`, `--background`, `--autostart`…), arma la lista de fuentes, arranca USB (`usb.py`), servidor, bandeja y ventana de PC. |
| `server.py` | Servidor HTTP: sirve `web/`, une `web/app/*.js` en un solo `app.js`, transmite los datos por SSE (`/events`), recibe ajustes (`POST /config`) y valida emparejamiento. |
| `sources.py` | `SystemSource` (CPU, RAM, red, discos) y `default_sources()`: **la lista de fuentes que se registran**. |
| `shapes.py` | Contrato de una fuente: objeto con `name: str` y `read() -> dict`. |
| `claude.py` | Fuente `claude`: lee archivos locales de Claude Code (`~/.claude/sessions`, `projects/*.jsonl`) y límites 5 h/semana de `~/.ajolomonitor/claude-limits.json`. No usa red. En el fork también da `last_model`, `signed_in` (solo revisa que exista `~/.claude/.credentials.json` con sesión; nunca lee el token) y `usage_state`. |
| `claude_usage.py` (fork) | Corre `claude -p "/usage"` cada 2 min en su hilo: comando local que **no llama al modelo** (costo 0, verificado). Siempre con un modelo inexistente como candado; si una respuesta reporta gasto, se apaga. Guarda los límites en `claude-limits.json`. |
| `deepseek.py` + `envfile.py` (fork) | Saldo DeepSeek (`GET /user/balance`, hilo propio, cada 60 s) y lectura de claves de `.env`. |
| `antigravity.py` (fork) | Cuota de Antigravity con `agy usage --json` (CLI oficial, sin tokens), cada 2 min en su hilo. Ver `docs/ANTIGRAVITY-PROPUESTA.md`. |
| `muse.py` (fork) | Cuota de la suscripción Muse Code (Meta) con `muse usage --json` (sin turno de modelo), cada 2 min en su hilo. Llama directo a `%LOCALAPPDATA%\Programs\muse\muse-bin-<.muse-version>.exe` (el `muse.cmd` revisa actualizaciones). Ventana de 5 h + semana. |
| `activity.py` | Fuente `activity` de la pantalla PC: programa al frente y apps con más uso (sin detección de juegos desde la auditoría 2026-12-11). |
| `pccontrol.py` (fork) | Botones de CONTROL de la pantalla PC: teclas multimedia (anterior, play/pausa, siguiente), silenciar, bloquear y suspender. |
| `config.py` | Preferencias en `~/.ajolomonitor/config.json`: tema (`THEMES`, solo `ajolocode`), pantallas (`SCREENS`), rotación, modo noche. `clean()` descarta valores no válidos. También es una fuente (`config`) que viaja con cada lectura. |
| `panel.py` | Ventana de la PC (`panel.html`, pestañas Phone, Agenda y Status): chequeos de estado, dispositivos, emparejamiento e inicio de sesión de Google. Solo responde en esta PC con su llave. |
| `usb.py` | Busca `adb`, hace `adb reverse tcp:PUERTO`, abre la página en el teléfono, lee su batería y aplica `usb_screen` (mantener/atenuar/apagar). Revisa cada 3 s: reconecta solo al volver el cable. |
| `tls.py` | `ssl_context()` para las peticiones HTTPS de solo lectura (DeepSeek, Google). Sustituye a `update.py`, borrado en la auditoría 2026-12-11. |
| `web/app.html` | HTML del tablero: una `<section class="screen" data-name=… data-title=…>` por pantalla, barra superior, pie fijo `#footer` y ajustes. |
| `web/style.css` | Estilos; el tema AJOLOCODE es el bloque `html[data-theme="ajolocode"]`. |
| `web/app/00-core.js` | Utilidades y constantes: `SCREEN_NAMES`, `levelColor`, `el()`, `$()`. |
| `web/app/01-config.js` | Config por defecto en la página y `saveConfig()`. |
| `web/app/03-night.js` | Modo noche (atenuar / solo reloj). |
| `web/app/07-screens.js` | Rotación de pantallas: `enabledScreens()`, `show(i, dir)` (fork: `dir` anima la entrada deslizando), `startRotation()` (fork: apagada por defecto, `pinned` la pausa). `?screen=x` en la URL fija una pantalla. |
| `web/app/08-themes.js` | `applyTheme()`: siempre el tema `ajolocode` (sin selector ni pulsación larga). |
| `web/app/09-settings.js` | Pantalla de ajustes (engrane). |
| `web/app/10-gestures.js` | Fork: **solo deslizar cambia de pantalla** (izq = siguiente, der = anterior, en ciclo; ≥50 px, horizontal y rápido; dispara en `touchmove`, una vez por toque). Toque = fijar/soltar si hay rotación. |
| `web/app/27-credits.js` (fork) | Pantalla "Mis créditos": 4 tarjetas grandes en orden fijo **Claude, Antigravity, DeepSeek, Muse Code** (de pie en la tablet: 2×2); solo se redibuja si cambió algo. |
| `web/app/11-hardware.js`, `12-pc.js`, `14-battery.js`, `29-control.js` | Dibujan cada pantalla con los datos. `14-battery.js`: batería del teléfono en la barra (`renderPhone`). `29-control.js`: botones de CONTROL. La pantalla AI heredada (`13-ai.js`) se borró en la Fase 3 (2026-12-15); las alertas de sesión de Claude viven en `28-alerts.js` (`watchClaudeSessions`) y los helpers de saldo/cuota en `25-deepseek.js`/`26-antigravity.js`, que usa Mis créditos. |
| `web/app/20-data.js` | `render(data)`: recibe cada snapshot y llama a cada `render…()`. |
| `web/app/04-offline.js` | Aviso "sin conexión" cuando dejan de llegar datos. |
| `tests/` | 239 pruebas (`pytest`). `test_web.py` **prohíbe sintaxis JS moderna** (`let/const`, `=>`, plantillas, `?.`, `??`) y CSS `gap`/`grid`: la página debe correr en navegadores viejos. |
| `packaging/entry.py` + `.github/workflows/release.yml` | Generación del `.exe` con PyInstaller (Python 3.12, `--onefile`, incluye `ajolomonitor/web`). |

## Dónde se agrega una **fuente nueva** (p. ej. `deepseek.py`)

1. Crear `ajolomonitor/<fuente>.py` con una clase `name = "<fuente>"` y `read() -> dict`.
   Si usa red: hilo propio + caché + intervalo mínimo (60 s), y `read()` sin red.
2. Registrarla en `default_sources()` de `sources.py`.
3. Leerla en la página: en `20-data.js` → `render(data)` con `data.<fuente>`, o dentro de
   un render existente (p. ej. `27-credits.js` para una tarjeta en Mis créditos).
4. Pruebas en `tests/test_<fuente>.py` (sin red: respuesta simulada).
5. Claves: solo en `.env` (fuera de Git); `.env.example` con los nombres.

## Dónde se agrega una **pantalla nueva** (p. ej. "Mis créditos")

1. `web/app.html`: nueva `<section class="screen" data-name="creditos" data-title="…">`.
2. `config.py`: añadir el nombre a `SCREENS` (para que rote y se pueda activar en ajustes;
   `screens_known` la enciende sola en configs existentes).
3. `web/app/00-core.js`: añadir a `SCREEN_NAMES`; `01-config.js`: a `cfg.screens` por defecto.
4. `web/app/NN-<pantalla>.js` con su `render…()` y llamarlo desde `20-data.js`.
5. Estilos en `web/style.css` (sin `gap` ni `grid`).

## Notas para este fork

- `~/.ajolomonitor/` (config, emparejados, llave) **lo comparten** el `.exe` y la versión de
  código: un cambio de ajustes en uno se ve en el otro.
- Correr desde código sin chocar con el `.exe`: `.\.venv\Scripts\ajolomonitor.exe --port 8766`
  (el puente USB añade `adb reverse tcp:8766` y abre `localhost:8766` en el teléfono).
- **Sin actualizador:** `update.py` (buscaba versiones en el repo original y reemplazaba el `.exe`)
  se borró en la auditoría 2026-12-11. Las versiones nuevas se instalan a mano.
- Windows deja que **dos procesos escuchen el mismo puerto** (8766): antes de relanzar el agente
  de código, mata todos los PID de `netstat -ano | grep ':8766 '`, no solo uno.

## Google Calendar: crear el cliente OAuth (una sola vez, gratis)

1. https://console.cloud.google.com → crear proyecto (p. ej. "AjoloMonitor").
2. APIs y servicios → Biblioteca → **Google Calendar API** → Habilitar.
3. Google Auth Platform (pantalla de consentimiento) → Comenzar: nombre de la app, tu correo,
   público **Externo**. En **Público**, pulsa **Publicar app** (En producción): en modo "Prueba"
   Google borra el permiso cada 7 días. Al iniciar sesión saldrá "Google no verificó esta app":
   Configuración avanzada → Ir a AjoloMonitor (es tu propia app).
4. Clientes → Crear cliente → tipo **App de escritorio** → Crear → **Descargar JSON**.
5. Guardar ese archivo como `%USERPROFILE%\.ajolomonitor\google-client.json`.
6. Ventana de AjoloMonitor en la PC → pestaña **Agenda** → **Iniciar sesión con Google**.

## Fase 4: el fork se llama AjoloMonitor

- Paquete `ajolomonitor/` (antes `sparescreen`), comando `ajolomonitor`, datos en `~/.ajolomonitor/`
  (al arrancar se copia una vez el `~/.sparescreen` viejo: `ajolomonitor/home.py`).
- Nombre visible, ventana, bandeja, log, README y teléfono: **AjoloMonitor**. El crédito a
  SpareScreen (MIT) queda en `LICENSE`, en una línea de ajustes del teléfono y al final del README.
- Iconos: ajolote pixel en `assets/icon.ico`, `assets/icon-256.png`, `web/icon-180.png` y `web/icon.svg`
  (script: `scratch/make_ajolo_icons.py`). El `.exe` es `ajolomonitor.exe`; el asset de release,
  `ajolomonitor-windows-x64.exe`.
- Ajustes de pantalla chica (apaisado 729x312): los 14 núcleos del CPU en una sola fila, RAM con dos
  filas, hasta 4 discos (los más llenos primero, el resto en "+N") y el gráfico tenue de historial
  reducido a una franja; el saldo grande se achica solo si no cabe (fitBig en `27-credits.js`).
- La ventana de la PC y la bandeja dicen AjoloMonitor con el ajolote; la opción "Check for updates"
  no aparece (el fork no se actualiza) y en Status el chequeo de actualizaciones tampoco.
- Instalado en `C:\Users\lquinteroa\AjoloMonitor\AjoloMonitor.exe` (puerto 8765, arranque con Windows
  en `HKCU\...\Run` como `AjoloMonitor`).

## Fase 11: el `.exe` del fork

- Generar (desde la raíz, con el `.venv`; mismo proceso que `.github/workflows/release.yml` más `tzdata`):
  `.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --name ajolomonitor-ajolocode --paths . --hidden-import pystray._win32 --collect-data tzdata --add-data "ajolomonitor/web;ajolomonitor/web" --icon assets/icon.ico packaging/entry.py`
  → `dist\ajolomonitor-ajolocode.exe` (~17 MB; `dist/` y `build/` no van a Git).
- **No se actualiza solo:** no hay actualizador (`update.py` borrado en la auditoría 2026-12-11) ni
  ajuste `update_check`; ni la ventana de PC ni los ajustes del teléfono ofrecen actualizar.
- Claves: el `.exe` lee `.env` junto a él o `%USERPROFILE%\.ajolomonitor\.env` (ahí está la copia
  que usa). Corre con el usuario de Windows de siempre, no como servicio ni como admin.
- **Instalado (aprobado):** `%USERPROFILE%\AjoloMonitor\AjoloMonitor.exe`, puerto 8765, arranca
  con Windows (`HKCU\...\Run` → `--background`, con el usuario de siempre). En el Moto, la app instalada
  apunta a `localhost:8765`. Para actualizarlo: recompilar, cerrar AjoloMonitor desde la bandeja y
  copiar el `.exe` nuevo encima.
- El `.exe` oficial viejo (respaldo) sigue en `Downloads\02_Instaladores_Software\ajolomonitor-windows-x64.exe`.

## Fase 10: el Moto sin "Sin conexión a Internet" y sin notch encima

- El aviso "Sin conexión a Internet" es de **Chrome**, no de AjoloMonitor: sale cuando el teléfono
  no tiene ninguna red con internet. El panel funciona igual por USB (`adb reverse` a `localhost`):
  todo se carga del agente de la PC (fuentes, estilos, scripts; nada de CDN, sin service worker).
  Solo DeepSeek y la agenda usan internet, **en la PC**, y si falla su tarjeta dice "Sin conexión".
- **Uso:** deja el **WiFi del Moto encendido y conectado a la misma red que la PC**, aunque esté por USB.
  Así Chrome no marca offline y además funciona la conexión por WiFi.
- **Notch:** ya no se pide pantalla completa inmersiva al tocar (escondía la barra de estado y metía
  el contenido bajo la cámara). `viewport-fit=cover` + `env(safe-area-inset-*)` + mínimo 28 px arriba.
- **Modo app (standalone):** con el Moto conectado a internet, en Chrome: ⋮ → **Instalar y crear acceso
  directo** → **Instalar**. Se abre sin barra de direcciones, con la barra de estado negra visible
  (`web/manifest.json`, `display: standalone`). Instálalo desde la URL definitiva
  (`http://localhost:8765` cuando el `.exe` nuevo reemplace al viejo; `8766` es la versión de código).
  Sin internet, Chrome no puede crear la app (lo intenta y no aparece el ícono).
- La pantalla propia de AjoloMonitor "Sin conexión con la PC" solo sale si el agente de la PC deja de
  mandar datos 30 s (PC apagada, agente cerrado o cable suelto).

## Fase 6 (qué hay y dónde)

| Parte | Dónde | Notas |
|---|---|---|
| 6.1 Alertas | `config.py` (`ALERT_*`), `web/app/28-alerts.js` | CPU/GPU ≥ 85 °C, disco del sistema < 10 % libre, DeepSeek < 5 USD, Claude/Antigravity/Muse Code < 15 %. Etiqueta roja en la barra superior (en lugar de la fecha) en todas las pantallas, tarjeta con borde rojo que pulsa, un sonido solo cuando aparece una alerta nueva. |
| 6.2 Gasto en pesos | `spending.py`, `~/.ajolomonitor/gasto.json` | Solo cuenta lo que baja el saldo de DeepSeek (las recargas no). `MXN_POR_USD` en `.env` (17 por defecto). Claude, Antigravity y Muse Code son suscripción: $0 extra. Línea "Hoy $X / Semana $Y MXN · corte DD/MM" (corte = lunes de la semana). |
| 6.3 Hoy (agenda) | `agenda.py`, `google_auth.py`, `web/app/30-agenda.js`, pestaña "Agenda" de la ventana de la PC | Inicio de sesión con Google (OAuth de escritorio con PKCE y retorno a 127.0.0.1, permiso `calendar.readonly`); token en `~/.ajolomonitor/google-token.json`. Lee todos los calendarios marcados. Sin sesión: "Inicia sesión en Google en la PC". Alternativa sin sesión: dirección secreta iCal en `GOOGLE_CALENDAR_ICS`. Citas de hoy con hora y duración, cada 15 min; "Sin citas hoy" si no hay. Sábados: grupo aparte "TALLER · PIEDRAS NEGRAS" con los eventos cuyo título tenga `WORKSHOP_WORDS` (`config.py`). Necesita `tzdata` en Windows. |
| 6.4 Control | `pccontrol.py`, `POST /control`, `web/app/29-control.js` | Bloque "CONTROL" dentro de la pantalla PC: anterior, pausa/play, siguiente, silenciar, bloquear, suspender. Doble toque para confirmar. Sin apagar ni reiniciar. Solo dispositivos emparejados en la red local. **Solo Windows** (en otros sistemas responde "not supported"). |
| 7 Limpieza | `config.py` (`DEFAULT_SCREENS`, `game_mode`), `sources.py` | Rotan solo Hardware, Mis créditos y PC (Hoy apagada desde 2026-12-11). Música, Fotos, Juego, Codex y Gemini CLI se **borraron** en la auditoría 2026-12-11; la pantalla AI y el probe de límites, en la Fase 3 (2026-12-15). Un solo tema. |
| 9 Hardware | `config.py` (`show_gpu`, `show_fans`), `11-hardware.js`, `12-pc.js`, ajustes del teléfono | Hardware = CPU y RAM. Tarjeta GPU y tarjeta Fans apagadas por defecto; aun encendidas solo aparecen con GPU detectada / sensores de ventilador reales. Sin sensor de temperatura, la fila de temperatura de la CPU no aparece (nada de "open LibreHardwareMonitor" en el teléfono). Probado con LibreHardwareMonitor 0.9.6 como admin en la laptop Dell (Core Ultra 5 235U): no expone temperatura de CPU ni ventiladores. |
| 6.5 Modo noche | `config.py` (`night_mode`, `night_hours`, `usb_screen`), `usb.py` (`NIGHT_BRIGHTNESS`), `03-night.js` | 22:00–07:00 oscuro y atenuado; por USB el brillo del teléfono baja al 30 % y vuelve solo. Antiquemado: 2–3 px cada 5 min. |

## Anexos 2026-12-10: MatePad T 10s (responsive) y Hardware completo

**Tablet (Huawei MatePad T 10s, 1920 x 1200, densidad 2 = 960 x 600 px CSS).** Cortes en px CSS
(los del anexo, 768 / 1024, son px físicos: con densidad 2 la tablet de pie mide 600 px y caería
en "teléfono"), todo en `style.css`, bloque final "MatePad T 10s":

| Dispositivo | Regla | Diseño |
|---|---|---|
| Teléfono (Moto, 729 x 312 acostado) | base + `max-height: 419px` | igual que antes (medido: mismas cajas que la versión anterior) |
| Tablet de pie | `portrait` y `min-width: 540px` | 1 columna, máx. 700 px centrada, padding 16 px |
| Tablet acostada | `landscape`, `min-width: 768px`, `min-height: 420px` | 2 columnas / 3 tarjetas en fila, padding 16 px |

Títulos y números grandes con `clamp()` (con tamaño fijo antes, para navegadores viejos). Al girar
no se recarga: solo cambia el CSS y `refitCredits()` (en `resize` y al mostrar "Mis créditos")
reajusta los saldos grandes. `overscroll-behavior: none` evita que un arrastre vertical recargue.

**Hardware.** Arriba CPU (anillo, temperatura junto al uso, barritas por núcleo, frecuencia) +
RAM + tarjeta chica Batería; abajo "Última hora" (CPU y RAM, 60 min, ancho completo) y
"Encendida 19 h 02 min". Nada de GPU, ventiladores, disco ni red (siguen en PC).

| Dato | De dónde | Archivo |
|---|---|---|
| Frecuencia | LibreHardwareMonitor; si no la da (esta laptop), contadores de Windows como el Administrador de tareas (base x "% Processor Performance") | `cpuclock.py` `CpuClock` |
| Batería | `GetSystemPowerStatus` de Windows: %, con cable, cargando; tiempo restante solo si Windows lo da | `cpuclock.py` `laptop_battery` |
| Última hora | en memoria del agente, 1 punto cada 15 s (`history.HOUR_*`), viaja en `/history` | `history.py`, `23-history.js` |
| Temperatura | LHM; sin sensor la fila se oculta (sin error). Roja y alerta desde 85 °C (`ALERT_TEMP`) | `11-hardware.js`, `28-alerts.js` |

En el Moto (312 px de alto) no caben la gráfica ni la batería: se ocultan y Hardware queda como antes.

## Anexo 2026-12-10: animación al cambiar de pantalla

| Qué | Cómo | Archivo |
|---|---|---|
| Animación | la que sale se desliza 35 % hacia el lado del swipe y se desvanece; la que entra llega de ese lado con fade. 280 ms, `cubic-bezier(0.22, 1, 0.36, 1)`, solo `transform` + `opacity` | `07-screens.js` (`slide`, `runSlide`, `setFx`) |
| Sigue el dedo | pasados 12 px de lado, la pantalla se mueve con el dedo (una vez por cuadro) y la vecina aparece; al soltar, más de 22 % del ancho o un movimiento rápido termina el cambio, si no regresa suave | `10-gestures.js` (`dragTo`, `dragEnd`) |
| Sin trabas en la Kirin 710 | todas las pantallas en la misma caja absoluta (cambiar no recalcula el diseño); al poner el dedo se dibujan las dos vecinas al 1 % (la GPU tarda ~80 ms la primera vez) | `style.css`, `warmNeighbors` |
| Seguridad | si el navegador pierde el `touchend`, a los 2 s sin movimiento el arrastre se resuelve solo; un segundo dedo o pasar a segundo plano lo regresan | `10-gestures.js` |
| Reducir movimiento | con `prefers-reduced-motion` (o las animaciones de Android en 0) el cambio es directo | `reduceMotion()` |

La rotación automática también usa la animación. No hay botones ni flechas: solo deslizar.

## 2026-12-11: Hoy apagada y sin precarga

Rotan solo Hardware, Mis créditos y PC (`DEFAULT_SCREENS`, `cfg.screens` en `01-config.js`). Con Hoy apagada no se carga nada: `AgendaSource(enabled=...)` no arranca su hilo ni consulta el calendario (`state: "off"`), la página no dibuja la agenda y no entra entre las vecinas precargadas al deslizar. Se puede volver a encender en ajustes; al encenderla consulta de inmediato.

## 2026-12-15: correcciones auditoría (v0.19.0, fases 1, 2 y 4)

- **Reglas:** `AGENTS.md` nuevo en la raíz (reglas reales del fork);
  `CLAUDE.md` reescrito para apuntar a él. Ajustes del teléfono en español.
- **Seguridad de red local:** el código de emparejamiento y la URL con la
  llave del panel ya no se imprimen cuando la salida es el log
  (`--background`); solo en terminal interactiva o en la ventana de la PC.
  La llave del panel se rota desde la ventana de la PC (pestaña Status →
  Seguridad → "Rotar llave"): la anterior deja de servir al instante, la
  ventana se recarga con la nueva y la bandeja construye su URL al hacer
  clic, así que sigue abriendo una ventana válida.
- **Cookie de emparejamiento de 90 días** (antes 10 años): al vencer, la
  tablet pide el código otra vez. Uso soportado: USB o Wi-Fi de casa de
  confianza (HTTP en red local, sin cifrar).
- `/whoami` solo da CORS a orígenes `localhost`/IP privada/de enlace local
  en el mismo puerto. `devices.json` con forma inválida = sin dispositivos.
- **Empaquetado:** versión `0.19.0`; `ajolomonitor.spec` con `upx=False`
  (UPX dispara antivirus) y nombre `ajolomonitor-windows-x64`. Al generar
  el `.exe` nuevo, dejar su SHA-256 en `SHA256SUMS.txt` junto a él y no
  reemplazar el instalado sin aprobación.
- **Fase 3 hecha (2026-12-15, go de Luis):** borradas la pantalla AI
  heredada y el probe viejo de límites (`claude_probe.py`, ajuste
  `claude_limits`); `PROBE_DIR` se movió a `claude_usage.py` (la carpeta
  donde corre `/usage`, para seguir ocultando su sesión). Alertas de
  sesión conservadas en `28-alerts.js`. Salvedad: el borrado en JS/HTML
  quedó en el parche para agente local (la PC no dejó editar `.js` desde
  Muse); hasta aplicarlo, la página vieja sigue dibujando la pantalla
  AI oculta y el chip de ajustes no hace nada, sin romperse.
