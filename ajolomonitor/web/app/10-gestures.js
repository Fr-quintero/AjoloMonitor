  // ---- Gestures (AJOLOCODE fork) -------------------------------------------
  // Screens change ONLY by swiping, anywhere on the screen: swipe left = next screen,
  // swipe right = previous one, in a loop. A swipe needs >= 50 px, mostly sideways and
  // fast enough, so a tap, a slow drag or a vertical move never changes the screen, and
  // one swipe is always one screen. A tap pins / unpins the screen (only matters when
  // automatic rotation is turned on in the settings). No long-press action: there's
  // only one theme. (Upstream: tap = next screen, long press = next theme.)

  var SWIPE_MIN = 50;      // px sideways
  var SWIPE_RATIO = 1.5;   // sideways must be this much more than up/down
  var SWIPE_SPEED = 0.2;   // px per ms (a slow drag isn't a swipe)
  var pressTimer = null;
  var longPressed = false;
  var touchAt = null;      // where and when the finger (or mouse) went down
  var swiped = false;      // this touch already changed the screen (and its click isn't a tap)

  // ---- The screen follows the finger (AJOLOCODE fork, animation annex) ----
  // Once a touch is clearly sideways, the current screen moves with the finger and the
  // neighbor on that side shows up fading in. On release: past DRAG_COMMIT of the width
  // (or a quick flick) it finishes into the new screen, otherwise it goes back softly.
  // Positions are applied once per frame. Not at night, with a toast or a panel open, with
  // ?screen= or reduced motion: there the swipe works as before (instant change).
  var DRAG_START = 12;     // px sideways before the screen starts to follow
  var DRAG_COMMIT = 0.22;  // share of the width that changes the screen on release
  var drag = null;         // {out, inn, sign, index, dx}
  var dragFrame = null;
  var dragIdle = null;     // the browser can lose the touchend: 2 s without news ends the drag

  function dragAllowed() {
    return !settingsOpen && !pairingOpen && !nightOn && !fixed && !toastBusy && !longPressed &&
           !reduceMotion() && enabledScreens().length > 1;
  }

  // As the finger goes down, both neighbors get drawn (1 % visible, off to their side): the
  // tablet's GPU takes ~80 ms to draw a whole screen the first time, better before it moves.
  var warm = [];

  function warmNeighbors() {
    if (!dragAllowed()) return;
    var screens = enabledScreens(), n = screens.length, w = slideWidth();
    screens[current].style.willChange = "transform, opacity";  // its own layer now, not mid-move
    for (var s = -1; s <= 1; s += 2) {
      var node = screens[(current + s + n) % n];
      if (node === screens[current] || node.className !== "screen") continue;
      node.className = "screen peek";
      setFx(node, s * w * SLIDE_SHIFT, 0.01, 0);  // 1 %: invisible, but Chrome skips drawing a 0
      warm.push(node);
    }
  }

  function coolNeighbors(keep) {
    for (var i = 0; i < warm.length; i++) {
      if (warm[i] !== keep && warm[i].className === "screen peek") { warm[i].className = "screen"; clearFx(warm[i]); }
    }
    warm = [];
    var active = q(document, ".screen.active");
    if (!keep && !slideDone && active && !active.style.transform) active.style.willChange = "";
  }

  function dragPeek(sign) {
    var screens = enabledScreens();
    if (drag.inn) { drag.inn.className = "screen"; clearFx(drag.inn); }
    drag.sign = sign;
    drag.index = current + sign;
    drag.inn = screens[(drag.index + screens.length) % screens.length];
    if (drag.inn === drag.out) { drag.inn = null; return; }
    drag.inn.className = "screen peek";
  }

  function dragApply() {
    dragFrame = null;
    if (!drag) return;
    var w = slideWidth(), dx = drag.dx;
    var sign = dx < 0 ? 1 : -1;
    if (sign !== drag.sign) dragPeek(sign);
    var p = Math.min(1, Math.abs(dx) / w);
    setFx(drag.out, dx, 1 - Math.min(1, p * 1.6) * 0.85, 0);
    // a gradual cross: at a third of the way each one is about half visible
    if (drag.inn) setFx(drag.inn, sign * w * SLIDE_SHIFT * (1 - p), Math.min(1, p * 1.5), 0);
  }

  function dragTo(dx) {
    if (!drag) {
      finishSlide();
      stopRotation();
      drag = { out: q(document, ".screen.active"), inn: null, sign: 0, index: current, dx: dx };
      if (!drag.out) { drag = null; return; }
    }
    drag.dx = dx;
    clearTimeout(dragIdle);
    dragIdle = setTimeout(function () {
      if (drag) { dragEnd(drag.dx, 2000); touchAt = null; }
    }, 2000);
    if (!dragFrame) dragFrame = (window.requestAnimationFrame || function (f) { return setTimeout(f, 16); })(dragApply);
  }

  // release: finish into the neighbor or go back
  function dragEnd(dx, dt) {
    var d = drag;
    drag = null;
    clearTimeout(dragIdle);
    coolNeighbors(d.inn);
    if (dragFrame && window.cancelAnimationFrame) window.cancelAnimationFrame(dragFrame);
    dragFrame = null;
    var w = slideWidth();
    var flick = Math.abs(dx) >= SWIPE_MIN && Math.abs(dx) / dt > SWIPE_SPEED * 2;
    if (d.inn && (dx < 0 ? 1 : -1) === d.sign && (Math.abs(dx) > w * DRAG_COMMIT || flick)) {
      swiped = true;
      unlockAudio();
      show(d.index, d.sign, dx);
    } else if (d.inn) {
      var inn = d.inn;
      runSlide(d.out, inn, 0, 1, d.sign * w * SLIDE_SHIFT, 0, function () {
        clearFx(d.out);
        if (inn.className === "screen peek") inn.className = "screen";
        clearFx(inn);
      });
    } else {
      clearFx(d.out);
    }
    startRotation();
  }

  function pressStart(x, y) {
    if (drag) dragEnd(0, 1);  // a second finger (or a lost touchend): the old drag goes back first
    coolNeighbors(null);
    swiped = false;
    touchAt = { x: x, y: y, t: Date.now() };
    if (settingsOpen || pairingOpen) return;
    longPressed = false;
    clearTimeout(pressTimer);
    pressTimer = null;  // AJOLOCODE fork: no long-press action (it used to switch the theme)
    warmNeighbors();
  }

  // The swipe fires as soon as the finger has gone far and fast enough, not at touchend:
  // it feels quicker, and works even if the browser loses the touchend. Once per touch.
  function trySwipe(x, y) {
    if (!touchAt || swiped || settingsOpen || pairingOpen || longPressed) return;
    var dx = x - touchAt.x, dy = y - touchAt.y, dt = Math.max(1, Date.now() - touchAt.t);
    if (Math.abs(dx) < SWIPE_MIN || Math.abs(dx) < Math.abs(dy) * SWIPE_RATIO || Math.abs(dx) / dt < SWIPE_SPEED) return;
    swiped = true;
    clearTimeout(pressTimer);
    unlockAudio();
    if (nightOn) {  // at night a swipe, like a tap, just wakes the dashboard up
      nightWakeUntil = Date.now() + 60000;
      updateNight(new Date());
      return;
    }
    if (toastBusy) hideToast();
    if (fixed) return;  // ?screen= in the URL pins one screen
    var dir = dx < 0 ? 1 : -1;  // left = next, right = previous
    show(current + dir, dir);
    startRotation();
  }

  function pressMove(x, y) {
    // a finger that moves isn't a long press
    if (touchAt && (Math.abs(x - touchAt.x) > 10 || Math.abs(y - touchAt.y) > 10)) clearTimeout(pressTimer);
    if (!touchAt || swiped) return;
    var dx = x - touchAt.x, dy = y - touchAt.y;
    if (drag || (Math.abs(dx) >= DRAG_START && Math.abs(dx) > Math.abs(dy) * SWIPE_RATIO && dragAllowed())) {
      dragTo(dx);
      return;
    }
    trySwipe(x, y);
  }

  function pressEnd(x, y) {
    clearTimeout(pressTimer);
    if (drag && touchAt) {
      dragEnd(x - touchAt.x, Math.max(1, Date.now() - touchAt.t));
      if (Math.abs(x - touchAt.x) > 10) swiped = true;  // a drag that went back isn't a tap either
    } else {
      coolNeighbors(null);
      trySwipe(x, y);
    }
    touchAt = null;
  }

  function point(e) {
    var t = (e.changedTouches && e.changedTouches[0]) || (e.touches && e.touches[0]) || e;
    return [t.clientX, t.clientY];
  }

  document.addEventListener("touchstart", function (e) { var p = point(e); pressStart(p[0], p[1]); });
  document.addEventListener("touchmove", function (e) { var p = point(e); pressMove(p[0], p[1]); });
  document.addEventListener("touchend", function (e) { var p = point(e); pressEnd(p[0], p[1]); });
  // the app went to the background mid-drag: back to the current screen
  document.addEventListener("visibilitychange", function () {
    if (document.hidden && drag) { dragEnd(0, 1); touchAt = null; }
  });
  document.addEventListener("touchcancel", function () {
    clearTimeout(pressTimer);
    if (drag) dragEnd(0, 1);  // the system took the touch: back to the current screen
    coolNeighbors(null);
    touchAt = null;
  });
  // The mouse does the same, for trying it on the PC (a phone's tap also sends mouse
  // events, but only after touchend has cleared touchAt, so they do nothing).
  document.addEventListener("mousedown", function (e) { if (!touchAt) pressStart(e.clientX, e.clientY); });
  document.addEventListener("mousemove", function (e) { if (touchAt) pressMove(e.clientX, e.clientY); });
  document.addEventListener("mouseup", function (e) { if (touchAt) pressEnd(e.clientX, e.clientY); });

  document.addEventListener("click", function () {
    unlockAudio();
    if (swiped) { swiped = false; return; }
    if (longPressed) { longPressed = false; return; }
    if (nightOn) {  // at night a tap just wakes the dashboard up for a minute
      nightWakeUntil = Date.now() + 60000;
      updateNight(new Date());
      return;
    }
    // AJOLOCODE fork (10.3): no immersive fullscreen on tap (it hid the status bar and put the
    // notch over the content). Use Chrome's "Add to home screen": it opens standalone.
    if (toastBusy) { hideToast(); return; }  // tap closes the toast
    // A tap never changes the screen; with automatic rotation on, it pins this one.
    if (!fixed && cfg.rotate > 0) {
      pinned = !pinned;
      toast("info", pinned ? "Pantalla fijada" : "Rotaci\u00f3n activa",
            pinned ? "Toca otra vez para que vuelva a rotar" : "", pinned ? "check" : "clock", 2);
      startRotation();
    }
  });

  applyTheme();
  show(0);
  startRotation();
