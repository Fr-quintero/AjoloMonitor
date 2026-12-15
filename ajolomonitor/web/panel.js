// The PC window: polls /panel/state every 2 s and sends the buttons to /panel/action.
// Plain ES5 like the dashboard, so the same rules apply to every script of the page.
(function () {
  "use strict";

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  // AjoloMonitor opens this window as panel.html#key=...: the key goes back with every
  // request (a phone on USB reaches the PC as localhost too, but doesn't have it).
  var KEY = (/[#&]key=([\w-]+)/.exec(location.hash) || [])[1] || "";

  function request(method, path, body, done) {
    var xhr = new XMLHttpRequest();
    xhr.open(method, path);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.setRequestHeader("X-Panel-Key", KEY);
    xhr.onload = function () {
      var data = null;
      try { data = JSON.parse(xhr.responseText); } catch (e) { data = null; }
      if (done) done(xhr.status, data);
    };
    xhr.onerror = function () { if (done) done(0, null); };
    xhr.send(body ? JSON.stringify(body) : null);
  }

  function ago(seconds) {
    if (seconds < 60) return "just now";
    if (seconds < 3600) return Math.floor(seconds / 60) + " min";
    if (seconds < 86400) return Math.floor(seconds / 3600) + " h";
    return Math.floor(seconds / 86400) + " days";
  }

  function spaced(code) { return code ? code.slice(0, 3) + " " + code.slice(3) : "------"; }

  // The state comes every 2 s but the QR only changes with the code (or the address).
  var shownQr = null;

  function renderPairingQr(matrix, key) {
    if (!matrix || !matrix.length) key = "";
    if (key === shownQr) return;
    shownQr = key;
    var host = $("pairing-qr");
    host.innerHTML = "";
    $("qr-item").style.display = key ? "" : "none";  // Wi-Fi off: nothing to scan
    if (!key) return;
    var ns = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(ns, "svg");
    var size = matrix.length;
    svg.setAttribute("viewBox", "0 0 " + size + " " + size);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Scan to open and pair with AjoloMonitor");
    var bg = document.createElementNS(ns, "rect");
    bg.setAttribute("width", size);
    bg.setAttribute("height", size);
    bg.setAttribute("fill", "white");
    svg.appendChild(bg);
    var path = "";
    for (var y = 0; y < size; y++) {
      for (var x = 0; x < size; x++) if (matrix[y][x]) path += "M" + x + " " + y + "h1v1h-1z";
    }
    var dark = document.createElementNS(ns, "path");
    dark.setAttribute("d", path);
    dark.setAttribute("fill", "#111");
    svg.appendChild(dark);
    host.appendChild(svg);
  }

  function act(action, extra) {
    var body = extra || {};
    body.action = action;
    request("POST", "panel/action", body, function () { refresh(); });
  }

  function row(status, title, detail, button) {
    var li = el("li");
    li.appendChild(el("span", "dot " + (status || "")));
    var main = el("div", "main");
    main.appendChild(el("div", "title", title));
    if (detail) main.appendChild(el("div", "detail", detail));
    li.appendChild(main);
    if (button) {
      var btn = el("button", "btn small", button.label);
      btn.addEventListener("click", button.onclick);
      li.appendChild(btn);
    }
    return li;
  }

  function fill(list, items, empty) {
    list.innerHTML = "";
    if (!items.length) list.appendChild(el("li", "empty", empty));
    for (var i = 0; i < items.length; i++) list.appendChild(items[i]);
  }

  var KIND = { usb: "USB", wifi: "Wi-Fi", pc: "This PC" };

  function renderDevices(devices) {
    var items = [];
    var i;
    for (i = 0; i < devices.usb.length; i++) {
      var phone = devices.usb[i];
      var battery = [];
      if (phone.level !== null && phone.level !== undefined) battery.push(phone.level + "%");
      if (phone.temp !== null && phone.temp !== undefined) battery.push(Math.round(phone.temp) + " °C");
      items.push(row("ok", phone.model, "USB cable" + (battery.length ? " · battery " + battery.join(" · ") : "")));
    }
    for (i = 0; i < devices.paired.length; i++) {
      (function (paired, index) {
        var detail = "Paired over Wi-Fi" + (paired.address ? " · " + paired.address : "");
        if (paired.added) detail += " · since " + new Date(paired.added * 1000).toLocaleDateString();
        items.push(row("ok", paired.name, detail,
                       { label: "Remove", onclick: function () { act("unpair", { index: index }); } }));
      })(devices.paired[i], i);
    }
    for (i = 0; i < devices.open.length; i++) {
      var open = devices.open[i];
      if (open.kind === "usb" && devices.usb.length) continue;  // already listed by model
      items.push(row(open.kind === "pc" ? "" : "ok", open.name,
                     "Dashboard open · " + KIND[open.kind] + (open.kind === "wifi" ? " · " + open.address : "") +
                     " · " + ago(open.since)));
    }
    fill($("devices"), items, "No device connected yet.");
  }

  function renderChecks(checks) {
    var items = [];
    for (var i = 0; i < checks.length; i++) {
      (function (check) {
        var button = check.action ? { label: check.action.label, onclick: function () { act(check.action.id); } } : null;
        items.push(row(check.status, check.title, check.detail, button));
      })(checks[i]);
    }
    fill($("checks"), items, "");
  }

  // AJOLOCODE fork (6.3): Google sign-in for the "Hoy" screen
  function renderGoogle(g) {
    if (!g) return;
    var text;
    if (g.login === "waiting") text = "Esperando a Google en el navegador\u2026";
    else if (g.signed_in) text = "Conectado" + (g.account ? " como " + g.account : "") + ".";
    else if (!g.client) text = "Sin configurar.";
    else text = "Inicia sesi\u00f3n para ver tu agenda en el tel\u00e9fono.";
    if (g.login && g.login !== "waiting") text += " " + g.login;
    $("google-status").textContent = text;
    $("google-login").style.display = g.client && !g.signed_in ? "" : "none";
    $("google-logout").style.display = g.signed_in ? "" : "none";
    $("google-setup").style.display = g.client ? "none" : "";
    $("dot-agenda").className = "tab-dot" + (g.signed_in ? "" : " warn");
  }
  $("google-login").addEventListener("click", function () { act("google_login"); });
  $("google-logout").addEventListener("click", function () { act("google_logout"); });
  $("google-folder").addEventListener("click", function (e) { e.preventDefault(); act("google_client_folder"); });


  // ---- Tabs -------------------------------------------------------------------

  var TAB_KEY = "ajolomonitor_panel_tab";
  var tabs = document.querySelectorAll(".tab");
  var pages = document.querySelectorAll(".page");
  var currentTab = null;

  function showTab(name) {
    currentTab = name;
    for (var i = 0; i < tabs.length; i++) {
      tabs[i].className = "tab" + (tabs[i].getAttribute("data-tab") === name ? " on" : "");
    }
    for (var j = 0; j < pages.length; j++) {
      pages[j].className = "page" + (pages[j].getAttribute("data-page") === name ? " on" : "");
    }
    try { localStorage.setItem(TAB_KEY, name); } catch (e) { /* not saved, no harm */ }
  }

  for (var t = 0; t < tabs.length; t++) {
    tabs[t].addEventListener("click", function () { showTab(this.getAttribute("data-tab")); });
  }

  function dot(id, level) { $(id).className = "tab-dot" + (level ? " " + level : ""); }

  // The worst check on the Status tab; the Phone tab when a device asks to pair.
  function updateDots(state) {
    var worst = "";
    for (var i = 0; i < state.checks.length; i++) {
      if (state.checks[i].status === "error") worst = "error";
      else if (state.checks[i].status === "warn" && !worst) worst = "warn";
    }
    dot("dot-status", worst);
    dot("dot-phone", state.waiting ? "info" : "");
  }

  var wasWaiting = false;

  var messageTimer = null;

  function showMessage(text) {
    $("message").textContent = text;
    $("message").className = "message shown";
    clearTimeout(messageTimer);
    messageTimer = setTimeout(function () { $("message").className = "message"; }, 8000);
  }

  function render(state) {
    $("version").textContent = state.version ? "v" + state.version : "";
    $("running").textContent = "Running · " + state.local_url.replace("http://", "");
    // A name that a phone already reached survives the router changing the PC's IP: show it first.
    var names = state.names || [];
    var working = names.length && names[0].works ? names[0].url : null;
    $("phone-url").textContent = working || state.phone_url || "Wi-Fi off (this PC only)";
    if (working) {
      $("names").textContent = "Works on your phone and keeps working if the IP changes. By IP: " + state.phone_url;
    } else if (names.length) {
      var urls = [];
      for (var n = 0; n < names.length; n++) urls.push(names[n].url);
      $("names").textContent = "The phone also tries " + urls.join(" and ") +
        " and switches to it if it works (keeps working if the IP changes).";
    } else {
      $("names").textContent = "";
    }
    $("code").textContent = spaced(state.code);
    renderPairingQr(state.pairing_qr, state.phone_url + "#" + state.code);
    var waiting = state.waiting;
    $("waiting-card").className = "card" + (waiting ? " shown" : "");
    if (waiting) {
      $("waiting-name").textContent = waiting.name;
      $("waiting-address").textContent = waiting.address;
      $("waiting-code").textContent = spaced(state.code);
    }
    renderDevices(state.devices);
    renderGoogle(state.google);
    renderChecks(state.checks);
    $("autostart").checked = state.autostart;
    $("autostart-label").textContent = state.autostart_label;
    if (state.message) showMessage(state.message);
    updateDots(state);
    if (waiting && !wasWaiting) showTab("phone");  // someone needs the code: show it
    wasWaiting = !!waiting;
  }

  function refresh() {
    request("GET", "panel/state", null, function (status, state) {
      if (status === 200 && state) render(state);
      else if (status === 403) $("running").textContent = "Open this window from AjoloMonitor: its tray icon, or the address it prints.";
      else $("running").textContent = "AjoloMonitor isn't running. Start it again to use this window.";
    });
  }

  // Quitting AjoloMonitor (tray > Quit) drops this stream: close the window with it.
  // A quick restart (--dev) is back within a moment, so check once before closing.
  function watchAgent() {
    if (!window.EventSource) return;
    var alive = new EventSource("panel/events?key=" + encodeURIComponent(KEY));
    alive.onerror = function () {
      alive.close();
      setTimeout(function () {
        request("GET", "panel/state", null, function (status) {
          if (status === 200) {
            watchAgent();
            return;
          }
          if (status === 403) return;  // running, but this window has no key: refresh() says how to open it
          window.close();
          $("running").textContent = "AjoloMonitor was closed. You can close this window.";
        });
      }, 1500);
    };
  }

  $("open-dashboard").addEventListener("click", function () { act("dashboard"); });
  // Rotate the panel key: the answer carries the new one, and the window reloads
  // itself with it (the old key in the address/history stops working at once).
  $("rotate-key").addEventListener("click", function () {
    request("POST", "panel/action", { action: "rotate_key" }, function (status, data) {
      if (status === 200 && data && data.panel_key) {
        location.hash = "key=" + data.panel_key;
        location.reload();
      } else {
        showMessage("No se pudo rotar la llave.");
      }
    });
  });
  watchAgent();
  $("autostart").addEventListener("change", function () { act("autostart", { on: $("autostart").checked }); });

  var savedTab = null;
  try { savedTab = localStorage.getItem(TAB_KEY); } catch (e) { savedTab = null; }
  showTab(savedTab === "agenda" || savedTab === "status" ? savedTab : "phone");
  refresh();
  setInterval(refresh, 2000);
})();
