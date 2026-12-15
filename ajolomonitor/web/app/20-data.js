  // ---- Data from the PC ----------------------------------------------------

  // The agent restarted (an update, quitting and starting again) or, in dev mode, a page
  // file changed: reload so the page matches the agent's code. Its "dev" field changes
  // then (agents before 0.16 only sent it in dev mode).
  var codeVersion = null;
  function checkVersion(version) {
    if (!version) return;
    if (codeVersion === null) codeVersion = version;
    else if (version !== codeVersion) location.reload();
  }

  function render(data) {
    lastData = Date.now();
    var wasAsleep = pcAsleep;
    pcAsleep = !!(data.power && data.power.asleep);
    if (offlineOn || pcAsleep !== wasAsleep) updateOffline(new Date());
    if (!namesTried) {
      namesTried = true;
      tryNames();
    }
    checkVersion(data.dev);
    onServerConfig(data.config);
    renderHardware(data.system);
    checkHeat(data.system);
    watchClaudeSessions(data.claude);  // AJOLOCODE fork: session alerts, no AI screen (Fase 3)
    renderCredits(data);  // AJOLOCODE fork
    checkAlerts(data);    // AJOLOCODE fork (6.1)
    if (cfg.screens.indexOf("agenda") >= 0) renderAgenda(data.agenda);  // AJOLOCODE fork (6.3); off = not drawn
    renderPc(data.system, data.activity, data.time);
    recordTrend(data);
    renderPhone(data.phone);
    renderFooter(data);  // AJOLOCODE fork: fixed footer instead of the scrolling banner
  }

  function request(method, url, body, done) {
    var xhr = new XMLHttpRequest();
    xhr.open(method, url);
    xhr.onload = function () {
      var data = {};
      try { data = JSON.parse(xhr.responseText); } catch (e) { /* not JSON */ }
      done(xhr.status, data);
    };
    xhr.onerror = function () { done(0, {}); };
    if (body) xhr.setRequestHeader("Content-Type", "application/json");
    xhr.send(body ? JSON.stringify(body) : null);
  }
