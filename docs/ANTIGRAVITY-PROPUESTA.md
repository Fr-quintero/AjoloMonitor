# Fase 3 — Cómo se lee la cuota de Antigravity

Estado: **implementado** (`ajolomonitor/antigravity.py`), aprobado por Luis el 9-dic-2026.

## Método usado: el CLI oficial de Antigravity

`%USERPROFILE%\.gemini\bin\agy.exe usage --json` (agy 1.5.24), subcomando "Show account quota
usage". Lee la cuota de la cuenta con sesión iniciada en esta PC. Verificado aquí: `num_turns: 0`,
`total_tokens: 0` (no corre al agente ni gasta cuota), ~5 s por consulta. Devuelve grupos
(Gemini; Claude y GPT) con ventanas `weekly` y `5h`: `remaining_fraction` y `reset_time` (ISO;
1970 = ventana sin empezar).

- **Sin claves:** AjoloMonitor no lee tokens, cookies ni la cuenta de Google; el CLI se encarga.
- **Mismo usuario de Windows:** el agente corre como `SIC\lquinteroa`, sin elevación (verificado).
- **Cada 2 min** en su propio hilo; **candado:** si una respuesta reporta turnos o tokens, se apaga.
- **Tarjeta:** % restante por grupo, reinicios, `act. HH:MM`, rojo si una ventana < 15 %;
  `Inicia sesión en la PC` / `No se puede leer automáticamente` con el último dato y su hora.

## Método descartado (la propuesta original, basada en Banditboard)

En la versión instalada aquí, el *language server* ya **no** recibe `--csrf_token` en la línea de
comandos (ahora `--read_host_bridge_token_from_stdin`) y responde `401 missing CSRF token`.
Obtener el token exigiría leer la memoria del proceso: descartado por invasivo. Lo que sigue es
la investigación original, como referencia.

## Fuente encontrada (Banditboard)

Proyecto **Banditboard** (`github.com/suiciniv-dev/banditboard`, MIT, commit `4ea1d66`),
archivo `desktop/src/main/kotlin/dev/clawdboard/desktop/Antigravity.kt` y su doc
`docs/how-it-works.md` ("Antigravity"). Lo que hace, y que comprobé en esta PC:

1. Con Antigravity **abierto y con sesión iniciada**, su *language server* escucha en un puerto
   aleatorio de `127.0.0.1`. El log lo dice:
   `%APPDATA%\Antigravity\logs\language_server.log`
   - `Starting language server process with pid 8332`
   - `Language server listening on random port at 59174 for HTTPS (gRPC)` / `59175 for HTTP`
   (visto aquí el 8-dic-2026; hoy Antigravity está cerrado, así que no hay servidor que consultar).
2. Ese proceso recibe en su línea de comandos un token local `--csrf_token <valor>`. No es tu
   contraseña ni tu token de Google: es un token de un solo arranque para hablar con ese servidor
   local. Cambia cada vez que se abre Antigravity.
3. Se le pregunta, solo en `127.0.0.1`, con `POST` y el encabezado `X-Codeium-Csrf-Token`:
   - `/exa.language_server_pb.LanguageServerService/GetUserStatus` → plan
     (`userStatus.userTier.name`) y modelos con `quotaInfo.remainingFraction` / `resetTime`.
   - `/exa.language_server_pb.LanguageServerService/RetrieveUserQuotaSummary` con
     `{"forceRefresh": false}` → grupos (Gemini / Claude+GPT) con ventana de 5 h y semanal:
     `remainingFraction`, `resetTime`.
   Son las mismas llamadas que usa la ventana "View Usage" de Antigravity; con
   `forceRefresh:false` responde su propio caché (no consulta a Google).

## Propuesta original (no implementada)

- **Solo lectura y solo local:** encontrar el proceso `language_server*` de Antigravity
  (pid del log y, si no, buscando el proceso), leer su línea de comandos y sus puertos con
  `psutil` (ya es dependencia), y hacer las dos consultas a `127.0.0.1`. Nada sale de la PC.
- **El token local se queda en memoria**: no se guarda en disco, ni en `.env`, ni en logs, ni se
  manda al teléfono. Al teléfono solo van: % usado / restante por grupo, hora de reinicio,
  plan y hora de la última lectura.
- **Sin cuenta de Google:** no pide contraseña, no lee cookies ni credenciales de Google.
- **Mismo usuario de Windows:** la línea de comandos de un proceso solo se lee si es del
  mismo usuario y sin elevación. Verificado: AjoloMonitor corre como `lquinteroa` (no admin, no
  servicio). Si Antigravity se abre "como administrador", Windows la oculta → la tarjeta lo dice.
- **Frecuencia:** cada 60 s, en su propio hilo (como DeepSeek); `forceRefresh:false` siempre.
- **Estados de la tarjeta** (nunca números inventados):
  - Antigravity abierto con datos → `% restante`, reinicio, plan, `act. HH:MM`; rojo si queda < 15 %.
  - Antigravity cerrado → último dato con su hora + `Antigravity cerrado`; sin dato previo →
    `Abre Antigravity en la PC`.
  - Abierto sin sesión → `Inicia sesión en la PC`.
  - Formato desconocido / sin respuesta → `Antigravity: no se puede leer automáticamente`.

## Riesgos de la propuesta original

- **API interna, no documentada por Google.** Puede cambiar con una actualización de Antigravity;
  entonces la tarjeta pasa a "no se puede leer automáticamente" (sin crashear).
- **Solo con Antigravity abierto.** Cerrado, no hay servidor local: se muestra el último dato.
- **Certificado HTTPS local autofirmado:** se acepta solo para `127.0.0.1` / `::1`.

Riesgo del método usado: `agy usage` tampoco está documentado como API estable; si cambia su
JSON, la tarjeta dice "No se puede leer automáticamente" y conserva el último dato.
