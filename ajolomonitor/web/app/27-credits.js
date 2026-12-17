  // ---- "Mis créditos" (AJOLOCODE fork) ----------------------------------------
  // The four AI credits in big cards, always in this order: Claude, Antigravity, DeepSeek, Muse Code.
  // Each: what's left in big type, the detail in one line, the time of the last good
  // reading, and red when it's low. Never a made-up number: missing data says why.

  var CREDIT_LOW_PCT = 15;  // fallback; the real one comes from config.py (cfg.alert_limits.credit_pct)

  function creditLowPct() {
    return (cfg.alert_limits && cfg.alert_limits.credit_pct) || CREDIT_LOW_PCT;
  }

  // A long amount ("$10.48 USD") doesn't fit the card at the big size: shrink it until it does
  // (never below a readable size), instead of letting it run over the card's edge.
  function textWidth(node) {  // what the text really paints (scrollWidth ignores visible overflow)
    var range = document.createRange();
    range.selectNodeContents(node);
    return range.getBoundingClientRect().width;
  }

  function fitBig(big) {
    var room = big.clientWidth;
    if (!room) return;  // not on screen right now
    big.style.fontSize = "";  // from the stylesheet every time: it shrinks, never creeps down
    var size = parseFloat(getComputedStyle(big).fontSize);
    var tries = 0;
    while (textWidth(big) > room && tries < 14 && size > 14) {
      size = size * 0.92;
      big.style.fontSize = size + "px";
      tries += 1;
    }
  }

  function creditCard(name, info) {
    // info: {big, unit, sub, lines[], updated, low, note, na}
    var card = el("div", "card cr-card" + (info.low ? " low" : ""));
    var h2 = el("h2");
    if (info.updated) h2.appendChild(el("span", "h2-right", "act. " + hourMinute(info.updated)));
    h2.appendChild(document.createTextNode(name));
    card.appendChild(h2);
    var big = el("div", "cr-big" + (info.na ? " na" : ""));
    big.appendChild(document.createTextNode(info.big));
    if (info.unit) big.appendChild(el("small", "cr-unit", info.unit));
    card.appendChild(big);
    if (info.sub) card.appendChild(el("div", "cr-sub", info.sub));
    for (var i = 0; info.lines && i < info.lines.length; i++) card.appendChild(el("div", "detail cr-line", info.lines[i]));
    if (info.spend) card.appendChild(el("div", "detail cr-line cr-spend", info.spend));  // 6.2, one line
    if (info.note) card.appendChild(el("div", "cr-note", info.note));
    return card;
  }

  function resetText(epoch, weekly) {
    return epoch ? (weekly ? weekdayTime(epoch) : clockTime(epoch)) : "";
  }

  function claudeCredit(c) {
    if (c && c.error) return { big: "Sin datos", na: true, lines: ["Error al leer Claude"] };
    if (!c || !c.installed) return { big: "Inicia sesi\u00f3n en la PC", na: true, lines: ["Solo Hermes, sin datos de CLI"] };
    if (c.signed_in === false) return { big: "Inicia sesi\u00f3n en la PC", na: true, lines: ["Claude Code sin sesi\u00f3n en esta PC"] };
    var limits = c.limits || [];
    if (!limits.length) return { big: "Sin datos", na: true, lines: [c.limits_hint || ""] };
    var main = limits[0], low = false, lines = [];
    for (var i = 0; i < limits.length; i++) {
      var w = limits[i];
      var left = w.renewed ? 100 : Math.max(0, 100 - Math.round(w.percent));
      if (!w.renewed && left < creditLowPct()) low = true;
      if (w !== main) {
        lines.push((w.weekly ? w.label.replace("Week", "Semana") : w.label) + " " + left + "%" +
                   (w.renewed ? " (renovado)" : " \u00b7 reinicia " + resetText(w.resets_at, w.weekly)));
      }
    }
    var mainLeft = main.renewed ? 100 : Math.max(0, 100 - Math.round(main.percent));
    return {
      big: mainLeft + "%", unit: "quedan",
      sub: (main.weekly ? "semana" : "5 horas") + (main.renewed ? " \u00b7 renovado" : " \u00b7 reinicia " + resetText(main.resets_at, main.weekly)),
      lines: lines, spend: subscriptionLine(), updated: c.limits_updated, low: low,
      note: low ? "CUOTA BAJA" : ""
    };
  }

  function antigravityCredit(ag) {
    if (ag && ag.error) return { big: "Sin datos", na: true, lines: ["Error al leer Antigravity"] };
    if (!ag || !ag.installed) return { big: "No se puede leer", na: true, lines: ["Antigravity: no se puede leer autom\u00e1ticamente"] };
    if (!ag.groups || !ag.groups.length) {
      return { big: AG_STATE[ag.state] || "Sin datos", na: true, updated: ag.updated_at };
    }
    var tight = null, tightGroup = null, lines = [];
    for (var i = 0; i < ag.groups.length; i++) {
      var g = ag.groups[i], gMin = null;
      for (var j = 0; j < g.windows.length; j++) {
        var w = g.windows[j];
        if (!tight || w.remaining < tight.remaining) { tight = w; tightGroup = g; }
        if (!gMin || w.remaining < gMin.remaining) gMin = w;
      }
      lines.push(g.name + " " + Math.round(gMin.remaining) + "%" + (gMin.resets_at ? " \u00b7 reinicia " + resetText(gMin.resets_at, gMin.weekly) : ""));
    }
    var stale = ag.state !== "ok" ? (AG_STATE[ag.state] || ag.state) + " \u00b7 dato de las " + hourMinute(ag.updated_at) : "";
    return {
      big: Math.round(tight.remaining) + "%", unit: "quedan",
      sub: tightGroup.name + " \u00b7 " + (tight.weekly ? "semana" : "5 horas"),
      lines: lines, spend: subscriptionLine(), updated: ag.updated_at, low: !!ag.low,
      note: stale || (ag.low ? "CUOTA BAJA" : "")
    };
  }

  function deepseekCredit(ds) {
    if (ds && ds.error) return { big: "Sin datos", na: true, lines: ["Error al leer DeepSeek"] };
    if (!ds || !ds.installed) return { big: "Sin configurar", na: true };
    var b = ds.balances && ds.balances.length ? ds.balances[0] : null;
    if (ds.state === "no_key") return { big: "Sin configurar", na: true, lines: ["Falta DEEPSEEK_API_KEY en .env"] };
    if (!b) return { big: ds.state === "ok" ? "Sin datos" : "--", na: true, lines: [DEEPSEEK_STATE[ds.state] || ds.state] };
    var stale = ds.state !== "ok" ? (DEEPSEEK_STATE[ds.state] || ds.state) + " \u00b7 dato de las " + hourMinute(ds.updated_at) : "";
    return {
      big: (CURRENCY_SIGN[b.currency] || "") + money(b.total), unit: b.currency,
      sub: "saldo total",
      lines: ["Otorgado " + money(b.granted) + " \u00b7 Recargado " + money(b.topped_up)], spend: spendLine(ds.spending),
      updated: ds.updated_at, low: !!ds.low,
      note: stale || (ds.low ? (ds.available === false ? "SIN SALDO DISPONIBLE" : "SALDO BAJO") : "")
    };
  }

  // Muse Code (Meta): 5-hour window and weekly allowance from `muse usage --json` (muse.py).
  // Big number = the tighter of the two; the other one goes in the detail line.
  function museCredit(m) {
    if (m && m.error) return { big: "Sin datos", na: true, lines: ["Error al leer Muse Code"] };
    if (!m || !m.installed) return { big: "No instalado", na: true, lines: ["Muse Code no est\u00e1 en esta PC"] };
    var ws = m.windows || [];
    if (!ws.length) return { big: AG_STATE[m.state] || "Sin datos", na: true, updated: m.updated_at };
    var tight = ws[0], lines = [];
    for (var i = 1; i < ws.length; i++) if (ws[i].remaining < tight.remaining) tight = ws[i];
    for (var j = 0; j < ws.length; j++) {
      var w = ws[j];
      if (w === tight) continue;
      lines.push(w.label + " " + Math.round(w.remaining) + "%" + (w.resets_at ? " \u00b7 reinicia " + resetText(w.resets_at, w.weekly) : ""));
    }
    var stale = m.state !== "ok" ? (AG_STATE[m.state] || m.state) + " \u00b7 dato de las " + hourMinute(m.updated_at) : "";
    return {
      big: Math.round(tight.remaining) + "%", unit: "quedan",
      sub: (tight.weekly ? "semana" : "5 horas") + (tight.resets_at ? " \u00b7 reinicia " + resetText(tight.resets_at, tight.weekly) : ""),
      lines: lines, spend: subscriptionLine(), updated: m.updated_at, low: !!m.low,
      note: stale || (m.low ? "CUOTA BAJA" : "")
    };
  }

  // AJOLOCODE fork (6.2): spending in pesos. DeepSeek: what the balance went down (spending.py).
  // Claude, Antigravity and Muse Code are subscriptions: nothing extra per use, so $0.
  // No data for a day is $0, never a made-up amount. The cut date is the Monday the week starts.
  function pesos(v) { return !v ? "$0" : "$" + money(v); }

  function cutDate(iso) {  // "2026-12-07" -> "07/12"
    var p = (iso || "").split("-");
    return p.length === 3 ? p[2] + "/" + p[1] : "--";
  }

  function two(n) { return (n < 10 ? "0" : "") + n; }

  function mondayIso() {
    var d = new Date();
    d.setDate(d.getDate() - (d.getDay() + 6) % 7);
    return d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate());
  }

  function spendText(today, week, start) {
    // One short line so it fits a third of the screen: "Hoy $0 / Semana $0 MXN · corte 07/12"
    return "Hoy " + pesos(today) + " / Semana " + pesos(week) + " MXN \u00b7 corte " + cutDate(start);
  }

  function spendLine(s) {
    return s ? spendText(s.today, s.week, s.week_start) : spendText(0, 0, mondayIso());
  }

  function subscriptionLine() {  // Claude and Antigravity: a subscription, no extra spending
    return spendText(0, 0, mondayIso());
  }

  var footerShown = null;

  // "Última actualización HH:MM • Claude X% • Antigravity Y% • DeepSeek $Z • Muse W%": "--" for a
  // value that isn't there; the time is the newest of the readings.
  function renderFooter(data) {
    var c = claudeCredit(data.claude), ag = antigravityCredit(data.antigravity), ds = deepseekCredit(data.deepseek);
    var mu = museCredit(data.muse);
    var newest = Math.max(c.updated || 0, ag.updated || 0, ds.updated || 0, mu.updated || 0);
    var text = !newest && c.na && ag.na && ds.na && mu.na ? "Sin datos" :
      "\u00daltima actualizaci\u00f3n " + (newest ? hourMinute(newest) : "--") +
      " \u2022 Claude " + (c.na ? "--" : c.big) +
      " \u2022 Antigravity " + (ag.na ? "--" : ag.big) +
      " \u2022 DeepSeek " + (ds.na ? "--" : ds.big) +
      " \u2022 Muse " + (mu.na ? "--" : mu.big);
    if (text === footerShown) return;
    footerShown = text;
    $("footer").textContent = text;
  }

  var creditsShown = null;  // what's on screen now, so an unchanged second rebuilds nothing

  function renderCredits(data) {
    var cards = [["CLAUDE", claudeCredit(data.claude)], ["ANTIGRAVITY", antigravityCredit(data.antigravity)],
                 ["DEEPSEEK", deepseekCredit(data.deepseek)], ["MUSE CODE", museCredit(data.muse)]];
    var shown = JSON.stringify(cards);
    if (shown === creditsShown) return;
    creditsShown = shown;
    var grid = $("credits-grid");
    grid.innerHTML = "";
    for (var i = 0; i < cards.length; i++) grid.appendChild(creditCard(cards[i][0], cards[i][1]));
    // Only now are they on the page, so their width can be measured: shrink the ones that don't fit.
    refitCredits();
  }

  // AJOLOCODE fork (tablet annex): also when the tablet turns (new widths), without a reload.
  var refitTimer = null;
  window.addEventListener("resize", function () {
    clearTimeout(refitTimer);
    refitTimer = setTimeout(refitCredits, 250);
  });

  function refitCredits() {
    var grid = $("credits-grid");
    if (!grid) return;
    setTimeout(function () {  // after this update is drawn: only then can widths be measured
      var bigs = grid.querySelectorAll(".cr-big");
      for (var j = 0; j < bigs.length; j++) fitBig(bigs[j]);
    }, 40);
  }
