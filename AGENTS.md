# AGENTS.md — AjoloMonitor

Reglas para cualquier agente (Hermes, Antigravity, Muse Code, Muse) que
trabaje en este repo. Si otro archivo contradice esto, manda este archivo.

## Proyecto

- AjoloMonitor, app propia de AJOLOCODE, fork de SpareScreen (MIT, Python).
  El crédito al autor original queda solo en `LICENSE`, en una línea de
  créditos en ajustes y al final del README, como exige la licencia.
- Repo propio: `Fr-quintero/ajolomonitor`. **Sin upstream:** nunca hagas
  fetch, pull ni merge desde `gustacassel/SpareScreen`.
- **Sin actualizador:** la app no busca versiones ni se reemplaza sola, y no
  hay revisión de actualizaciones en ajustes. Las versiones nuevas se
  generan, se aprueban y se copian a mano.
- Agente en Windows 11 con el usuario de Luis (no como servicio ni como
  otro usuario: necesita ver sus sesiones locales). Puerto 8765 el `.exe`
  instalado, 8766 para correr desde código sin chocar.
- Monitor principal: Huawei MatePad T 10s (AGS3-W09, Kirin 710, Android 10
  sin Google). Respaldo: Motorola One; no borres su diseño de teléfono.
- Uso soportado: **USB o Wi-Fi de casa de confianza**. El panel es HTTP en
  red local; no lo expongas a internet ni a redes compartidas.

## Las 4 pantallas, solo estas

1. **Hardware** — CPU y RAM (ver abajo).
2. **Mis créditos** — Claude, Antigravity, DeepSeek, Muse Code (ver abajo).
3. **Hoy** — agenda; **apagada por defecto y sin precarga**: apagada no
   arranca su hilo, no consulta el calendario y no se dibuja.
4. **PC** — disco, red y control.

- Cambio de pantalla **solo deslizando** (swipe horizontal, en ciclo).
  Sin botones, flechas ni menú para cambiar. La rotación automática existe
  como opción en ajustes, apagada por defecto.
- No agregues pantallas. **Tareas con Google Tasks NO está implementada:**
  no la crees ni la describas como existente sin que Luis lo pida
  expresamente. No reintroduzcas Fotos, Juego, Música completa, Codex ni
  Gemini CLI (borrados el 2026-12-11).
- La pantalla AI heredada se borró el 2026-12-15 (Fase 3, con el visto
  bueno de Luis), igual que el probe viejo de límites que gastaba cuota
  (`claude_probe.py`, ajuste `claude_limits`): no los reintroduzcas. Las
  alertas de sesión de Claude viven en `web/app/28-alerts.js`
  (`watchClaudeSessions`).
- Responsive en **px CSS** de la MatePad (densidad 2: 960×600 acostada,
  600 de ancho de pie), como está en `docs/AJOLOCODE-ESTRUCTURA.md`:
  teléfono 1 columna; tablet de pie 1 columna ancha (máx. 700 px);
  tablet acostada 2 columnas. Sin scroll horizontal ni animaciones
  pesadas (Kirin 710): solo `transform` + `opacity` al deslizar.

## Mis créditos — orden fijo: 1. Claude, 2. Antigravity, 3. DeepSeek, 4. Muse Code

- Nunca cambies ese orden, en ninguna pantalla ni en el pie fijo.
- **Solo lectura, nunca gastar:** nada de llamadas que consuman tokens o
  cuota. Claude se lee con `claude -p "/usage"` y Antigravity con
  `agy usage --json` y Muse Code con `muse usage --json` (binario `muse-bin-<versión>.exe`,
  "no model turn"), con sus candados anti-gasto; si una respuesta
  reportara costo/tokens/turnos, el lector se apaga solo. DeepSeek es un
  `GET /user/balance` como máximo cada 60 s.
- Sin sesión iniciada en la PC, la tarjeta dice "Inicia sesión en la PC"
  o "Sin configurar / Sin conexión". Nunca inventes números ni pidas
  contraseñas. Nunca guardes tokens de sesión en el repo.
- Gasto hoy/semana en MXN solo con datos reales (lo que baja el saldo de
  DeepSeek; Claude y Antigravity son suscripción, $0 extra).

## Hardware — solo CPU y RAM

- Tarjetas grandes solo CPU y RAM. Disco y red van en PC, no aquí.
- Temperatura del CPU en °C con alerta roja desde 85 °C; si la PC no
  expone el sensor, la fila se oculta (nunca error ni "--").
- Batería de la laptop, uso por núcleo, frecuencia real, gráfica de CPU
  y RAM de la última hora y tiempo encendida.
- GPU y ventiladores: opciones en ajustes, **apagadas por defecto**, y
  aun encendidas solo se muestran con datos reales. Nunca tarjetas
  vacías ni "no sensors".

## Hoy — agenda

- Google Calendar solo lectura: OAuth de escritorio con PKCE, permiso
  `calendar.readonly`, token solo en `~/.ajolomonitor/google-token.json`.
  Alternativa: dirección secreta iCal en `.env`. Refresco cada 15 min.
- Sin sesión: "Inicia sesión en Google en la PC". Los sábados, los
  eventos del taller de Piedras Negras se marcan aparte.

## PC — disco, red y control

- Control con **lista blanca y doble toque** de confirmación: anterior,
  play/pausa, siguiente, silenciar, bloquear y suspender. Nada de apagar,
  reiniciar ni cerrar apps. Solo dispositivo emparejado en red local,
  nunca desde internet.
- Emparejamiento: código de 6 dígitos con bloqueo creciente; la cookie
  del dispositivo dura **90 días** (`HttpOnly`, `SameSite=Strict`) y al
  vencer se vuelve a emparejar. En disco solo se guarda el hash del token.
- El código de emparejamiento y la llave de la ventana de PC se muestran
  solo en esa ventana (o en terminal interactiva), **nunca en el log**.
  La llave del panel se puede rotar desde la ventana de PC.

## Diseño e idioma

- Un solo tema: **AJOLOCODE**, blanco y negro con el ajolote pixel, como
  ajolocode.com. Sin selector de temas.
- Interfaz y documentación del fork en **español**. El código puede
  seguir en inglés.
- Alertas en rojo fijas hasta resolverse: CPU ≥ 85 °C, disco del sistema
  con menos de 10 % libre, DeepSeek bajo, cuota de Claude/Antigravity
  bajo el umbral. Umbrales en `config.py`.
- Modo noche 22:00–07:00 y antiquemado de 2–3 px cada 5 min.

## Qué NO hacer

- Nada de Duckly en el panel.
- No inventes precios, saldos, porcentajes, citas ni tareas.
- Claves solo en `.env` / `~/.ajolomonitor/`, nunca en código, Git, logs
  ni respuestas. `.env.example` solo con nombres, sin valores.
- No rompas lo que funciona: USB (`adb reverse`), Wi-Fi, autostart,
  swipe, créditos y el `.exe` instalado. No reemplaces el `.exe`
  instalado ni mates el proceso del puerto 8765 sin aprobación de Luis;
  el `.exe` nuevo se genera aparte.
- Trabajo por fases con pausa y aprobación de Luis entre fases. Commits
  pequeños con mensajes claros en español. Al cerrar cada fase: archivos
  tocados, pruebas corridas y resultado, verificación en MatePad/Moto si
  aplica, y qué quedó sin verificar. Sin push sin aprobación.
