  // ---- DeepSeek balance (AJOLOCODE fork) -------------------------------------
  // A card on the AI screen with the API balance, read on the PC at most once a minute
  // (deepseek.py). Big total, red when it's low; "Sin configurar" without a key.

  var CURRENCY_SIGN = { USD: "$", CNY: "\u00a5" };

  function money(n) {
    return n === null || n === undefined ? "--" : n.toFixed(2);
  }

  function hourMinute(epoch) {
    var d = new Date(epoch * 1000);
    return pad(d.getHours()) + ":" + pad(d.getMinutes());
  }

  var DEEPSEEK_STATE = {
    no_key: "Sin configurar",
    offline: "Sin conexi\u00f3n",
    bad_key: "Clave inv\u00e1lida",
    error: "Error",
    loading: "Consultando\u2026"
  };

  function deepseekCard(ds) {
    var low = !!ds.low;  // from the last good reading, also while it's stale
    var card = el("div", "card ai-card ds-card" + (low ? " low" : ""));
    var h2 = el("h2");
    if (ds.updated_at) h2.appendChild(el("span", "h2-right", "act. " + hourMinute(ds.updated_at)));  // float: first
    h2.appendChild(icon("spark"));
    h2.appendChild(document.createTextNode("DEEPSEEK"));
    card.appendChild(h2);

    var b = ds.balances && ds.balances.length ? ds.balances[0] : null;
    if (ds.state === "no_key") {
      card.appendChild(el("div", "ds-total na", DEEPSEEK_STATE.no_key));
      card.appendChild(el("div", "detail", "Falta DEEPSEEK_API_KEY en .env"));
      return card;
    }
    if (!b) {  // nothing read yet: just the state
      card.appendChild(el("div", "ds-total na", ds.state === "ok" ? "Sin datos" : "--"));
      card.appendChild(el("div", "detail ds-state", (DEEPSEEK_STATE[ds.state] || ds.state) +
                                                    (ds.message ? " \u00b7 " + ds.message : "")));
      return card;
    }
    var total = el("div", "ds-total");
    total.appendChild(document.createTextNode((CURRENCY_SIGN[b.currency] || "") + money(b.total)));
    total.appendChild(el("small", "ds-cur", b.currency));
    card.appendChild(total);
    card.appendChild(el("div", "detail ds-split",
                        "Otorgado " + money(b.granted) + " \u00b7 Recargado " + money(b.topped_up)));
    for (var i = 1; i < ds.balances.length; i++) {  // a second currency, when the account has one
      var o = ds.balances[i];
      card.appendChild(el("div", "detail", o.currency + " " + money(o.total)));
    }
    var note = low ? (ds.available === false ? "SIN SALDO DISPONIBLE" : "SALDO BAJO") : "";
    if (ds.state !== "ok") {  // the last good reading, with what went wrong since
      note = (DEEPSEEK_STATE[ds.state] || ds.state) + " \u00b7 dato de las " + hourMinute(ds.updated_at);
    }
    if (note) card.appendChild(el("div", "ds-note" + (ds.state !== "ok" ? " stale" : ""), note));
    return card;
  }
