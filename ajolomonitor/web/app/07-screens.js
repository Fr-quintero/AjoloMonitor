  // ---- Screens -------------------------------------------------------------

  var allScreens = Array.prototype.slice.call(document.querySelectorAll(".screen"));
  var current = 0;
  var rotateTimer = null;
  var fixed = params.get("screen");
  var pinned = false;   // AJOLOCODE fork: a tap pins the screen while rotation is on

  var gameOn = false;   // a game is running and game mode is on: only the game screen
  var musicOn = false;  // something is playing: the music screen joins the rotation
  var photosOn = false; // the PC has photos to show: the photos screen joins it

  // Screens in the rotation: the one pinned in the URL, the game screen in game mode,
  // or the ones turned on in the settings (music only while something plays).
  function enabledScreens() {
    var list = [];
    for (var i = 0; i < allScreens.length; i++) {
      var name = allScreens[i].getAttribute("data-name");
      var on;
      if (fixed) on = name === fixed;
      else if (gameOn) on = name === "game";
      else on = name !== "game" && cfg.screens.indexOf(name) >= 0 && (name !== "music" || musicOn) &&
                (name !== "photos" || photosOn);
      if (on) list.push(allScreens[i]);
    }
    return list.length ? list : [allScreens[0]];
  }

  // dir (AJOLOCODE fork): 1 = came by swiping left (next), -1 = right (previous); the new
  // screen slides in from that side. Without it (start, settings...) it just appears.
  function show(index, dir) {
    var screens = enabledScreens();
    current = (index + screens.length) % screens.length;
    var next = screens[current];
    var was = q(document, ".screen.active");
    for (var i = 0; i < allScreens.length; i++) {
      allScreens[i].className = "screen" + (allScreens[i] === next ? " active" : "");
    }
    if (dir && was && was !== next) {
      next.className = "screen active " + (dir > 0 ? "slide-next" : "slide-prev");  // starts off to one side
      void next.offsetWidth;  // apply it now, so the change below animates
      next.className = "screen active";
    }
    var tabs = $("tabs");
    tabs.innerHTML = "";
    if (screens.length > 1) {
      for (var j = 0; j < screens.length; j++) tabs.appendChild(el("i", j === current ? "on" : ""));
    }
    $("screen-title").textContent = next.getAttribute("data-title");
    // AJOLOCODE fork (tablet annex): a turn while it was hidden left the big amounts unmeasured
    if (next.getAttribute("data-name") === "credits") refitCredits();
  }

  function showNamed(name) {
    var screens = enabledScreens();
    for (var i = 0; i < screens.length; i++) {
      if (screens[i].getAttribute("data-name") === name) show(i);
    }
  }

  // The list of screens changed (music started, photos found...): stay on the same screen,
  // or its neighbor if that one just left.
  function screensChanged() {
    var active = q(document, ".screen.active");
    var name = active && active.getAttribute("data-name");
    show(current);
    if (name) showNamed(name);
    startRotation();
  }

  function stopRotation() {
    if (rotateTimer) clearInterval(rotateTimer);
    rotateTimer = null;
  }

  function startRotation() {
    stopRotation();
    if (!fixed && !pinned && cfg.rotate > 0 && !toastBusy && !settingsOpen && !pairingOpen && enabledScreens().length > 1) {
      rotateTimer = setInterval(function () { show(current + 1); }, cfg.rotate * 1000);
    }
  }
