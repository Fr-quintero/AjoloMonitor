  // ---- Agenda (AJOLOCODE fork, 6.3) ---------------------------------------------
  // What's left of today and all of tomorrow from Google Calendar (agenda.py, read-only).
  // All-day events first, then by time. Missing setup or network says so, never invents.

  var AGENDA_STATE = { no_key: "Sin configurar", bad_key: "Direcci\u00f3n del calendario inv\u00e1lida",
                       offline: "Sin conexi\u00f3n", error: "Error al leer el calendario", loading: "Cargando\u2026" };
  var agendaShown = null;

  function agendaRow(ev) {
    var li = document.createElement("li");
    li.className = "ag-row" + (!ev.all_day && ev.start * 1000 <= Date.now() ? " now" : "");
    var when = document.createElement("span");
    when.className = "ag-time";
    when.textContent = ev.all_day ? "D\u00eda" : hourMinute(ev.start);
    var what = document.createElement("span");
    what.className = "ag-title";
    what.textContent = ev.title;
    li.appendChild(when);
    li.appendChild(what);
    return li;
  }

  function renderAgenda(ag) {
    var shown = JSON.stringify(ag || null);
    if (shown === agendaShown) return;
    agendaShown = shown;
    var box = $("agenda-list");
    box.innerHTML = "";
    var stamp = "";
    if (!ag || ag.error || ag.state === "no_key" || (ag.state !== "ok" && !(ag.events || []).length)) {
      var msg = document.createElement("p");
      msg.className = "ag-empty";
      msg.textContent = !ag || ag.error ? "Sin datos" : (AGENDA_STATE[ag.state] || "Sin datos");
      box.appendChild(msg);
      if (ag && ag.state === "no_key") {
        var hint = document.createElement("p");
        hint.className = "ag-hint";
        hint.textContent = "Falta GOOGLE_CALENDAR_ICS en .env";
        box.appendChild(hint);
      }
    } else {
      var groups = [["today", "HOY"], ["tomorrow", "MA\u00d1ANA"]];
      for (var g = 0; g < groups.length; g++) {
        var col = document.createElement("div");  // today | tomorrow, side by side
        col.className = "ag-col";
        var head = document.createElement("h3");
        head.className = "ag-day";
        head.textContent = groups[g][1];
        col.appendChild(head);
        var list = document.createElement("ul");
        list.className = "rows ag-rows";
        for (var i = 0; i < ag.events.length; i++) {
          if (ag.events[i].day === groups[g][0]) list.appendChild(agendaRow(ag.events[i]));
        }
        if (!list.firstChild) {
          var none = document.createElement("li");
          none.className = "ag-row none";
          none.textContent = "Sin eventos";
          list.appendChild(none);
        }
        col.appendChild(list);
        box.appendChild(col);
      }
      if (ag.state !== "ok") stamp = (AGENDA_STATE[ag.state] || ag.state) + " \u00b7 ";
    }
    if (ag && ag.updated_at) stamp += "act. " + hourMinute(ag.updated_at);
    $("agenda-updated").textContent = stamp;
  }
