  // ---- Alerts (AJOLOCODE fork, 6.1) ------------------------------------------
  // CPU or GPU too hot, system disk almost full, or Claude / Antigravity / DeepSeek low,
  // always in that order. While a problem lasts: its card is red and pulses gently, a red
  // label in the top bar (in place of the date) lists the reason on EVERY screen, "Mis
  // créditos" included (it doesn't go away when you swipe). A new alert chimes once (the browser
  // only lets it after the first touch). Thresholds: ALERT_* in config.py.

  var alertsOn = {};  // key -> true, the alerts active on the last reading

  function limits() {
    var l = cfg.alert_limits || {};
    return { temp: l.temp || 85, disk_free: l.disk_free || 10, credit_pct: l.credit_pct || 15 };
  }

  function currentAlerts(data) {
    var lim = limits(), list = [];
    var sys = data.system && !data.system.error ? data.system : null;
    if (sys) {
      if (sys.cpu && sys.cpu.temp !== null && sys.cpu.temp >= lim.temp) {
        list.push({ key: "cpu", card: "cpu", text: "CPU caliente: " + Math.round(sys.cpu.temp) + "\u00b0C" });
      }
      if (sys.gpu && sys.gpu.temp !== null && sys.gpu.temp >= lim.temp) {
        list.push({ key: "gpu", card: "gpu", text: "GPU caliente: " + Math.round(sys.gpu.temp) + "\u00b0C" });
      }
      var disks = sys.disks || [], main = null;
      for (var i = 0; i < disks.length; i++) if (disks[i].system) main = disks[i];
      if (!main && disks.length) main = disks[0];
      if (main && 100 - main.percent < lim.disk_free) {
        list.push({ key: "disk", card: "io-card",
                    text: "Disco " + main.name + " lleno: " + Math.round(100 - main.percent) + "% libre" });
      }
    }
    var c = claudeCredit(data.claude), ag = antigravityCredit(data.antigravity), ds = deepseekCredit(data.deepseek);
    if (c.low) list.push({ key: "claude", text: "Claude bajo: " + c.big });
    if (ag.low) list.push({ key: "antigravity", text: "Antigravity bajo: " + ag.big });
    if (ds.low) list.push({ key: "deepseek", text: "DeepSeek bajo: " + ds.big });
    var mu = museCredit(data.muse);
    if (mu.low) list.push({ key: "muse", text: "Muse Code bajo: " + mu.big });
    return list;
  }

  var ALERT_CARDS = ["cpu", "gpu", "io-card"];
  var alertsShown = null;

  function checkAlerts(data) {
    var list = currentAlerts(data), now = {}, fresh = false, cards = {};
    for (var i = 0; i < list.length; i++) {
      now[list[i].key] = true;
      if (!alertsOn[list[i].key]) fresh = true;
      if (list[i].card) cards[list[i].card] = true;
    }
    alertsOn = now;
    if (fresh) chime();  // only new ones: a lasting alert doesn't ring every second
    for (var j = 0; j < ALERT_CARDS.length; j++) {
      var card = $(ALERT_CARDS[j]);
      var base = card.className.replace(/ ?alerting/g, "");
      card.className = base + (cards[ALERT_CARDS[j]] ? " alerting" : "");
    }
    var text = list.map(function (a) { return a.text; }).join(" \u2022 ");
    if (text === alertsShown) return;
    alertsShown = text;
    $("alert-bar").textContent = text;
    $("alert-bar").className = "alert-bar" + (text ? " on" : "");
    $("date").style.display = text ? "none" : "";  // the alert takes the date's place
  }

  // Claude session alerts (moved from the removed AI screen, Fase 3): compare each
  // session's status with the previous reading; a busy session that stops chimes and
  // shows a toast, on whatever screen is showing. Toggle: "Alertas de Claude".
  var lastSessionStatus = {};

  function watchClaudeSessions(tool) {
    if (!tool || !tool.installed || !tool.sessions) return;
    for (var i = 0; i < tool.sessions.length; i++) {
      var s = tool.sessions[i];
      if (lastSessionStatus[s.id] === "busy" && s.status !== "busy" && cfg.notify) {
        var done = s.status === "idle";
        chime();
        toast(done ? "done" : "attention",
              (tool.name || "Claude Code") + (done ? " \u00b7 session finished" : " \u00b7 session needs you"),
              s.name, done ? "check" : "alert");
      }
      lastSessionStatus[s.id] = s.status;
    }
  }
