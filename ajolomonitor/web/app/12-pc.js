  // ---- PC: what is going on ------------------------------------------------

  function renderPc(sys, act, now) {
    if (act && !act.error) {
      var game = act.game;
      // With game mode on the game has its own screen, so the block would only repeat it.
      // AJOLOCODE fork (7): and with no game running it's just noise on a work PC.
      $("game-block").style.display = cfg.game_mode || !game ? "none" : "";
      $("game-name").textContent = game ? game.name : "No game running";
      $("game-name").className = "now-name" + (game ? "" : " none");
      $("game-meta").textContent = game
        ? "running for " + duration(now - game.since) + " · CPU " + Math.round(game.cpu) + "% · " + size(game.mem)
        : "";
      var focus = act.focus;
      // While playing, the app in focus is usually the game itself: skip the repeat to make room.
      $("focus-block").style.display = game && focus && focus.name === game.name ? "none" : "";
      $("focus-name").textContent = focus ? focus.name : "--";
      $("focus-meta").textContent = focus ? "CPU " + Math.round(focus.cpu) + "% · " + size(focus.mem) : "";
      fillList($("top-list"), act.top.map(function (p) {
        return row(p.name, Math.round(p.cpu) + "% · " + size(p.mem));
      }), "--");
    }
    if (!sys || sys.error) return;

    var fans = sys.fans || [];
    fanKeys = fans.map(function (f) { return f.name; });
    // AJOLOCODE fork (9): the Fans card only when turned on in settings AND there are real fan
    // sensors; otherwise Network and Disks take the whole width.
    $("fan-list").parentNode.style.display = cfg.show_fans && fans.length ? "" : "none";
    fillList($("fan-list"), fans.map(function (f) {
      if (f.gpu) {
        var stopped = !f.percent && !f.rpm;
        return row(fanName(f.name), stopped ? "stopped" : Math.round(f.percent || 0) + "%" + (f.rpm ? " · " + Math.round(f.rpm) + " rpm" : ""),
                   f.percent || 0);
      }
      // No % on the motherboard: the bar is the speed relative to 3000 rpm.
      return row(fanName(f.name), Math.round(f.rpm) + " rpm", f.percent !== null ? f.percent : f.rpm / 30);
    }), "no sensors (open LibreHardwareMonitor)");

    if (sys.net) {
      $("net-down").textContent = rate(sys.net.down);
      $("net-up").textContent = rate(sys.net.up);
    }
    $("uptime").textContent = sys.uptime ? "PC encendida hace " + duration(sys.uptime) : "";

    var drives = sys.drives || [];
    var temps = drives.filter(function (d) { return d.temp !== null; })
      .map(function (d) { return Math.round(d.temp) + "°"; }).join(" · ");
    // AJOLOCODE fork (4): a PC with many drives: the fullest ones first, and the rest counted
    // in one "+N" line, so the card never runs past its edge.
    var disks = (sys.disks || []).slice().sort(function (a, b) { return b.percent - a.percent; });
    var shown = disks.slice(0, 4);
    $("disk-list").className = "rows" + (disks.length > 2 ? " many" : "");
    var rows = shown.map(function (d) {
      var color = d.percent >= 95 ? "var(--hot)" : d.percent >= 85 ? "var(--warn)" : "var(--accent)";
      return row(d.name, size(d.free) + " libres", d.percent, color);
    });
    if (disks.length > shown.length) rows.push(row("+" + (disks.length - shown.length), "m\u00e1s"));
    if (temps) rows.push(row("Temp.", temps));
    fillList($("disk-list"), rows, "--");
  }
