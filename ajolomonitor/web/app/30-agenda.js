  // ---- Hoy: today's agenda (AJOLOCODE fork, 6.3) ----------------------------------
  // Today's events from Google Calendar (agenda.py, read-only): time, duration and title.
  // All-day ones first. On Saturdays the workshop's maintenance jobs (Piedras Negras) get
  // their own group. Missing setup or network says so, never invents.

  var AGENDA_STATE = { no_key: "Sin configurar", no_login: "Inicia sesi\u00f3n en Google en la PC",
                       api_off: "Activa Google Calendar API", bad_key: "Direcci\u00f3n del calendario inv\u00e1lida",
                       offline: "Sin conexi\u00f3n", error: "Error al leer el calendario", loading: "Cargando\u2026" };
  var agendaShown = null;

  function agendaLength(ev) {
    if (ev.all_day) return "";
    var min = Math.round((ev.end - ev.start) / 60);
    if (min <= 0) return "";
    var h = Math.floor(min / 60), m = min % 60;
    return h ? h + " h" + (m ? " " + m : "") : m + " min";
  }

  function agendaRow(ev) {
    var li = document.createElement("li");
    li.className = "cal-row" + (!ev.all_day && ev.start * 1000 <= Date.now() ? " now" : "");
    var when = document.createElement("span");
    when.className = "cal-time";
    when.textContent = ev.all_day ? "Todo el d\u00eda" : hourMinute(ev.start);
    var length = document.createElement("span");
    length.className = "cal-len";
    length.textContent = agendaLength(ev);
    var what = document.createElement("span");
    what.className = "cal-title";
    what.textContent = ev.title;
    li.appendChild(when);
    li.appendChild(length);
    li.appendChild(what);
    return li;
  }

  function agendaGroup(box, title, events) {
    var head = document.createElement("h3");
    head.className = "cal-day";
    head.textContent = title;
    box.appendChild(head);
    var list = document.createElement("ul");
    list.className = "rows cal-rows";
    for (var i = 0; i < events.length; i++) list.appendChild(agendaRow(events[i]));
    box.appendChild(list);
  }

  function agendaMessage(box, big, small) {
    var msg = document.createElement("p");
    msg.className = "cal-empty";
    msg.textContent = big;
    box.appendChild(msg);
    if (small) {
      var hint = document.createElement("p");
      hint.className = "cal-hint";
      hint.textContent = small;
      box.appendChild(hint);
    }
  }

  function renderAgenda(ag) {
    var shown = JSON.stringify(ag || null);
    if (shown === agendaShown) return;
    agendaShown = shown;
    var box = $("agenda-list");
    box.innerHTML = "";
    var stamp = "";
    if (!ag || ag.error) {
      agendaMessage(box, "Sin datos");
    } else if (ag.state === "no_login") {
      agendaMessage(box, "Inicia sesi\u00f3n en Google en la PC", "Ventana de AjoloMonitor en la PC \u203a pesta\u00f1a Agenda");
    } else if (ag.state === "api_off") {
      agendaMessage(box, "Activa Google Calendar API", "En tu proyecto de Google Cloud \u203a APIs y servicios");
    } else if (ag.state !== "ok" && !ag.updated_at) {
      agendaMessage(box, AGENDA_STATE[ag.state] || "Sin datos");
    } else {
      var shop = [], other = [];
      for (var i = 0; i < ag.events.length; i++) {
        var ev = ag.events[i];
        if (ev.day !== "today") continue;
        (ev.workshop ? shop : other).push(ev);
      }
      if (!shop.length && !other.length) agendaMessage(box, "Sin citas hoy");
      if (shop.length) agendaGroup(box, "TALLER \u00b7 PIEDRAS NEGRAS", shop);
      if (other.length) agendaGroup(box, shop.length ? "OTRAS CITAS" : "CITAS Y PENDIENTES", other);
      if (ag.state !== "ok") stamp = (AGENDA_STATE[ag.state] || ag.state) + " \u00b7 ";
    }
    if (ag && ag.updated_at) stamp += "act. " + hourMinute(ag.updated_at);
    $("agenda-updated").textContent = stamp;
  }
