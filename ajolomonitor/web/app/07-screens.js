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

  // ---- Screen change animation (AJOLOCODE fork, animation annex) ----------
  // The screen that leaves slides a little toward the swipe and fades; the new one comes
  // from that side and fades in. Only transform and opacity (the GPU does it, no relayout),
  // 280 ms, no bounce. While a finger drags, 10-gestures.js moves both screens itself and
  // hands over here with where it left them (fromX). Reduced motion: an instant change.
  var SLIDE_MS = 280;
  var SLIDE_EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
  var SLIDE_SHIFT = 0.35;  // how far (share of the width) the screens travel
  var slideDone = null;    // ends the running animation at once (a new swipe, a new change)

  function reduceMotion() {
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function slideWidth() {
    var main = q(document, "main");
    return (main && main.clientWidth) || window.innerWidth;
  }

  // x in px, op = opacity, ms = 0 to place it right away
  function setFx(node, x, op, ms) {
    var t = ms ? "transform " + ms + "ms " + SLIDE_EASE + ", opacity " + ms + "ms " + SLIDE_EASE : "none";
    node.style.webkitTransition = t.replace("transform", "-webkit-transform");
    node.style.transition = t;
    node.style.webkitTransform = node.style.transform = "translate3d(" + Math.round(x) + "px,0,0)";
    node.style.opacity = op;
    node.style.willChange = "transform, opacity";
  }

  function clearFx(node) {
    node.style.webkitTransition = node.style.transition = "";
    node.style.webkitTransform = node.style.transform = "";
    node.style.opacity = node.style.willChange = "";
  }

  function finishSlide() {
    if (slideDone) slideDone();
  }

  // Runs both screens to their places; `done` cleans up once (by timer: transitionend can get lost)
  function runSlide(out, inn, outX, outOp, innX, innOp, done) {
    setFx(out, outX, outOp, SLIDE_MS);
    setFx(inn, innX, innOp, SLIDE_MS);
    var timer = setTimeout(end, SLIDE_MS + 40);
    function end() {
      clearTimeout(timer);
      slideDone = null;
      done();
    }
    slideDone = end;
  }

  // from `out` to `inn`; sign 1 = the new one comes from the right (next), -1 = from the left
  function slide(out, inn, sign, fromX) {
    var d = slideWidth() * SLIDE_SHIFT;
    out.className = "screen leaving";  // stays drawn, on top of the new one, until it's gone
    if (fromX === undefined) {          // not dragged: both start from their resting places
      setFx(out, 0, 1, 0);
      setFx(inn, sign * d, 0, 0);
      void inn.offsetWidth;             // apply it now, so the change below animates
    }
    runSlide(out, inn, -sign * Math.max(d, Math.abs(fromX || 0)), 0, 0, 1, function () {
      out.className = "screen";
      clearFx(out);
      clearFx(inn);
    });
  }

  // dir (AJOLOCODE fork): 1 = next (swipe left, or the rotation timer), -1 = previous; the new
  // screen slides in from that side. Without it (start, settings...) it just appears.
  // fromX: a finger already dragged the screens this far (10-gestures.js).
  function show(index, dir, fromX) {
    finishSlide();
    var screens = enabledScreens();
    current = (index + screens.length) % screens.length;
    var next = screens[current];
    var was = q(document, ".screen.active");
    for (var i = 0; i < allScreens.length; i++) {
      allScreens[i].className = "screen" + (allScreens[i] === next ? " active" : "");
      if (allScreens[i] !== was && allScreens[i] !== next) clearFx(allScreens[i]);  // no half-moved leftovers
    }
    if (dir && was && was !== next) {
      if (reduceMotion()) { clearFx(was); clearFx(next); }
      else slide(was, next, dir, fromX);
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
      rotateTimer = setInterval(function () { show(current + 1, 1); }, cfg.rotate * 1000);
    }
  }
