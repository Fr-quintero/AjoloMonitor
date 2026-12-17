<p align="center">
  <img src="assets/logo.svg" width="128" alt="Logo de AjoloMonitor">
</p>

<h1 align="center">AjoloMonitor</h1>

<p align="center">Monitor de la PC, créditos de IA y agenda en el teléfono o la tablet. App propia de AJOLOCODE.</p>

<p align="center">
  <img src="docs/screenshots/hardware.png" width="32%" alt="Pantalla Hardware: CPU con sus núcleos, RAM, batería de la laptop y gráfica de la última hora">
  <img src="docs/screenshots/credits.png" width="32%" alt="Pantalla Mis créditos: Claude, Antigravity y DeepSeek">
  <img src="docs/screenshots/pc.png" width="32%" alt="Pantalla PC: control, programa al frente, apps con más uso, red y discos">
</p>

## 1. Qué es AjoloMonitor

Un agente que corre en la PC con Windows y una página que se abre en el teléfono o la tablet,
por Wi-Fi o por cable USB. Muestra el estado de la PC, lo que queda de los créditos de IA y,
cuando se encienda, la agenda del día. Los números se actualizan cada segundo.

Es la app propia de AJOLOCODE, un fork de [SpareScreen](https://github.com/gustacassel/SpareScreen)
(licencia MIT). Ver [Créditos](#7-créditos).

## 2. Pantallas que sí tiene

Se cambia de pantalla **solo deslizando** a la izquierda o a la derecha, con una animación
corta de deslizamiento y desvanecido. No hay botones ni flechas para cambiar.
(La rotación automática existe como opción en ajustes, apagada por defecto.)

| Pantalla | Qué muestra |
|---|---|
| **Hardware** | CPU (uso total y por núcleo, frecuencia real) y RAM (en uso, disponible, intercambio), temperatura del CPU (en rojo desde 85 °C; la fila se oculta si la PC no expone el sensor), batería de la laptop, gráfica de CPU y RAM de la última hora y tiempo encendida. GPU y ventiladores son opciones en ajustes, apagadas por defecto y solo con datos reales. |
| **Mis créditos** | En este orden: **Claude** (límites de 5 horas y de la semana), **Antigravity** (cuota por grupo de modelos) **DeepSeek** (saldo) y **Muse Code** (ventana de 5 horas y semana). Cada uno con su gasto de hoy y de la semana en pesos. |
| **PC** | Disco (espacio libre por unidad), red (subida, bajada y pico), programa al frente, apps con más uso y **Control**: anterior, play/pausa, siguiente, Silenciar, Bloquear y Suspender. Cada botón pide un segundo toque y solo lo acepta la PC desde un dispositivo emparejado en la red local. |
| **Hoy** | Agenda del día desde Google Calendar (inicio de sesión de Google de solo lectura, o la dirección iCal secreta). **Apagada por ahora:** mientras está apagada no arranca su hilo, no consulta el calendario y no se dibuja. Se enciende en los ajustes. |

La pantalla **AI** heredada de SpareScreen se borró el 2026-12-15, igual que el chequeo de
límites de Claude que gastaba un poco de cuota: los límites se leen solo con el comando
local `claude -p "/usage"`, sin gastar.

## 3. Pantallas que NO tiene

- **Tareas:** no implementada.
- **Música** completa (portada, artista, barra de avance): borrada. En PC solo quedan los botones chicos de control.
- **Fotos:** borrada.
- **Juego** (modo juego, FPS, arte del juego): borrada.
- **Codex** y **Gemini CLI**: borrados. Los créditos de IA son solo Claude, Antigravity, DeepSeek y Muse Code.

## 4. Tema

Un solo tema, **AJOLOCODE**: blanco y negro, como ajolocode.com, con el ajolote pixel en la marca.
No hay selector de temas.

## 5. Cómo se usa

Funciona en **Windows**. El equipo principal es una **Huawei MatePad T 10s** (en horizontal y en
vertical) y el **Motorola One** queda de respaldo.

**Uso soportado: cable USB o Wi-Fi de casa de confianza.** El panel viaja por HTTP en la red
local, sin cifrar: no lo expongas a internet ni lo uses en redes compartidas. El emparejamiento
dura **90 días**; al vencer, la tablet pide el código otra vez y se empareja de nuevo.

1. **En la PC:** abre `AjoloMonitor.exe`. Escucha en el puerto **8765**, queda en la bandeja del
   sistema y puede arrancar con Windows (casilla en su ventana). Su ventana tiene tres pestañas:
   **Phone** (dirección, código y QR para emparejar), **Agenda** (inicio de sesión de Google) y
   **Status** (revisiones: sensores, USB, Wi-Fi, Claude).
2. **Por Wi-Fi:** en el teléfono o la tablet abre `http://IP-de-la-PC:8765` y empareja escaneando el
   QR de la pestaña Phone o escribiendo el código. Solo los dispositivos emparejados ven los datos.
3. **Por USB (Android):** activa la depuración USB y conecta el cable. AjoloMonitor hace solo
   `adb reverse tcp:8765` y abre la página en el dispositivo; no necesita Wi-Fi.

**Claves** (solo DeepSeek y, si se usa, la agenda): en `%USERPROFILE%\.ajolomonitor\.env`, nunca en
Git. La plantilla es [`.env.example`](.env.example). Sin clave, la tarjeta dice "Sin configurar".
Claude, Antigravity y Muse Code no usan claves: se leen con la sesión ya iniciada en la PC
(`claude -p "/usage"`, `agy usage --json` y `muse usage --json`, sin gastar tokens).

**Desde el código** (Python 3.12):

```bash
uv venv --python 3.12 --seed .venv
./.venv/Scripts/python.exe -m pip install -e . pytest
./.venv/Scripts/ajolomonitor.exe --port 8766      # otro puerto, para no chocar con el .exe
./.venv/Scripts/python.exe -m pytest -q            # pruebas
```

Mapa del código: [docs/AJOLOCODE-ESTRUCTURA.md](docs/AJOLOCODE-ESTRUCTURA.md).

## 6. Actualizaciones

**No hay actualizador automático.** AjoloMonitor no busca versiones, no descarga nada y no se
reemplaza solo. Las actualizaciones son manuales: se genera el `.exe` nuevo (comando en
[docs/AJOLOCODE-ESTRUCTURA.md](docs/AJOLOCODE-ESTRUCTURA.md)), se aprueba y se publica como release
en [`Fr-quintero/AjoloMonitor`](https://github.com/Fr-quintero/AjoloMonitor). Para instalarlo, se
cierra AjoloMonitor desde la bandeja y se copia el `.exe` nuevo encima del anterior.

## 7. Créditos

Fork de **SpareScreen** (MIT), autor original **gustacassel**. Su aviso de licencia está en
[LICENSE](LICENSE) y se conserva; el crédito también aparece en los ajustes de la app.
