# AjoloMonitor

Lee primero **[AGENTS.md](AGENTS.md)**: ahí están las reglas del fork
AJOLOCODE (las 4 pantallas, créditos en orden y sin gastar, swipe único,
sin upstream ni actualizador, trabajo por fases con pausa). Si algo de
este archivo contradice AGENTS.md, manda AGENTS.md.

Uso en [README.md](README.md); mapa del código en
[docs/AJOLOCODE-ESTRUCTURA.md](docs/AJOLOCODE-ESTRUCTURA.md).

## Notas técnicas que siguen siendo ciertas

- **Interfaz y docs del fork en español**; el código puede seguir en
  inglés. Es un fork para Windows y la MatePad T 10s de Luis, no un
  producto genérico multiplataforma: no agregues compatibilidad con
  otros sistemas o hardware que nadie pidió, pero tampoco rompas la que
  ya existe de paso.
- **La página corre en navegadores viejos** (objetivo mínimo Chrome 49 /
  iOS 10): nada de `let`/`const`, arrow functions, template literals,
  `?.`, `??`, módulos ES, flexbox `gap`, `inset` ni `aspect-ratio` en
  `ajolomonitor/web/`. `tests/test_web.py` lo prohíbe. Prueba en vertical
  y horizontal.
- **Local y privado:** los datos se quedan en la red de casa (USB o
  Wi-Fi de confianza). Las únicas salidas son el saldo de DeepSeek,
  Google Calendar/OAuth y los CLI locales de Claude y Antigravity.
- **Formatos de terceros a la defensiva** (archivos de Claude Code,
  respuestas de `agy`, JSON guardados): un campo que falta o un archivo
  corrupto nunca debe tumbar el agente; se muestra "sin datos" o el
  estado honesto que corresponda, nunca un número inventado.
- **Fuentes con red en su propio hilo:** el sampler llama todas las
  fuentes cada segundo en un solo hilo; `read()` nunca hace red, solo
  devuelve lo último guardado (patrón de `deepseek.py`).
- Desarrollo: `ajolomonitor --dev` reinicia el agente al cambiar un
  `.py` y recarga la página. Sigue el estilo existente: comentarios
  cortos que explican el porqué.
