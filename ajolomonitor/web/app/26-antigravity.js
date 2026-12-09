  // ---- Antigravity quota (AJOLOCODE fork) ------------------------------------
  // A card on the AI screen with what's left of each model group (antigravity.py, read
  // with the Antigravity CLI every two minutes). Big % left of the tightest window,
  // red when a window is almost spent.

  var AG_STATE = {
    loading: "Consultando\u2026",
    logged_out: "Inicia sesi\u00f3n en la PC",
    error: "No se puede leer autom\u00e1ticamente",
    stopped: "Lectura detenida por seguridad"
  };

  function agWhen(w) {
    if (!w.resets_at) return "";
    return " (" + (w.weekly ? weekdayTime(w.resets_at) : clockTime(w.resets_at)) + ")";
  }

  function antigravityCard(ag) {
    var card = el("div", "card ai-card ds-card ag-card" + (ag.low ? " low" : ""));
    var h2 = el("h2");
    // The time goes first: as a float it must come before the text, or it drops a line.
    if (ag.updated_at) h2.appendChild(el("span", "h2-right", "act. " + hourMinute(ag.updated_at)));
    h2.appendChild(icon("spark"));
    h2.appendChild(document.createTextNode("ANTIGRAVITY"));
    card.appendChild(h2);

    if (!ag.groups || !ag.groups.length) {
      card.appendChild(el("div", "ds-total na", AG_STATE[ag.state] || "Sin datos"));
      if (ag.state === "error") card.appendChild(el("div", "detail", "Antigravity: revisa el CLI agy"));
      return card;
    }
    for (var i = 0; i < ag.groups.length; i++) {
      var g = ag.groups[i];
      var tight = g.windows[0];
      for (var j = 1; j < g.windows.length; j++) if (g.windows[j].remaining < tight.remaining) tight = g.windows[j];
      var row = el("div", "ag-row" + (tight.remaining < 15 ? " low" : ""));
      var head = el("div", "ag-head");
      head.appendChild(el("span", "ag-name", g.name));
      head.appendChild(el("span", "ag-pct", Math.round(tight.remaining) + "%"));
      row.appendChild(head);
      var parts = [];
      for (var k = 0; k < g.windows.length; k++) {
        var w = g.windows[k];
        parts.push((w.weekly ? "Sem " : "5 h ") + Math.round(w.remaining) + "%" + agWhen(w));
      }
      row.appendChild(el("div", "detail small", parts.join(" \u00b7 ")));
      card.appendChild(row);
    }
    if (ag.state !== "ok") {
      card.appendChild(el("div", "ds-note stale", (AG_STATE[ag.state] || ag.state) + " \u00b7 dato de las " + hourMinute(ag.updated_at)));
    }
    return card;
  }
