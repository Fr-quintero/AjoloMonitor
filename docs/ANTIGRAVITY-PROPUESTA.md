# Fase 3 — Cómo leer la cuota de Antigravity (propuesta, sin implementar)

Estado: **esperando aprobación de Luis**. No hay código de Antigravity en el fork todavía.

## Fuente exacta encontrada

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

## Propuesta para SpareScreen (`sparescreen/antigravity.py`)

- **Solo lectura y solo local:** encontrar el proceso `language_server*` de Antigravity
  (pid del log y, si no, buscando el proceso), leer su línea de comandos y sus puertos con
  `psutil` (ya es dependencia), y hacer las dos consultas a `127.0.0.1`. Nada sale de la PC.
- **El token local se queda en memoria**: no se guarda en disco, ni en `.env`, ni en logs, ni se
  manda al teléfono. Al teléfono solo van: % usado / restante por grupo, hora de reinicio,
  plan y hora de la última lectura.
- **Sin cuenta de Google:** no pide contraseña, no lee cookies ni credenciales de Google.
- **Mismo usuario de Windows:** la línea de comandos de un proceso solo se lee si es del
  mismo usuario y sin elevación. Verificado: SpareScreen corre como `lquinteroa` (no admin, no
  servicio). Si Antigravity se abre "como administrador", Windows la oculta → la tarjeta lo dice.
- **Frecuencia:** cada 60 s, en su propio hilo (como DeepSeek); `forceRefresh:false` siempre.
- **Estados de la tarjeta** (nunca números inventados):
  - Antigravity abierto con datos → `% restante`, reinicio, plan, `act. HH:MM`; rojo si queda < 15 %.
  - Antigravity cerrado → último dato con su hora + `Antigravity cerrado`; sin dato previo →
    `Abre Antigravity en la PC`.
  - Abierto sin sesión → `Inicia sesión en la PC`.
  - Formato desconocido / sin respuesta → `Antigravity: no se puede leer automáticamente`.

## Riesgos honestos

- **API interna, no documentada por Google.** Puede cambiar con una actualización de Antigravity;
  entonces la tarjeta pasa a "no se puede leer automáticamente" (sin crashear).
- **Solo con Antigravity abierto.** Cerrado, no hay servidor local: se muestra el último dato.
- **Certificado HTTPS local autofirmado:** se acepta solo para `127.0.0.1` / `::1`.

## Para verificarlo antes de programar

Abre Antigravity con tu cuenta. Con tu aprobación hago una consulta de prueba (solo lectura,
local) y te muestro qué devuelve —sin mostrar el token— antes de escribir la tarjeta.
