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

  function pressStart(x, y) {
    swiped = false;
    touchAt = { x: x, y: y, t: Date.now() };
    if (settingsOpen || pairingOpen) return;
    longPressed = false;
    clearTimeout(pressTimer);
    pressTimer = null;  // AJOLOCODE fork: no long-press action (it used to switch the theme)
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
    trySwipe(x, y);
  }

  function pressEnd(x, y) {
    clearTimeout(pressTimer);
    trySwipe(x, y);
    touchAt = null;
  }

  function point(e) {
    var t = (e.changedTouches && e.changedTouches[0]) || (e.touches && e.touches[0]) || e;
    return [t.clientX, t.clientY];
  }

  document.addEventListener("touchstart", function (e) { var p = point(e); pressStart(p[0], p[1]); });
  document.addEventListener("touchmove", function (e) { var p = point(e); pressMove(p[0], p[1]); });
  document.addEventListener("touchend", function (e) { var p = point(e); pressEnd(p[0], p[1]); });
  document.addEventListener("touchcancel", function () { clearTimeout(pressTimer); touchAt = null; });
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
    // Fullscreen is requested on the frame (index.html), so it survives reloads of this page.
    var doc = window.parent !== window ? parent.document : document;
    var root = doc.documentElement;
    var req = root.requestFullscreen || root.webkitRequestFullscreen;
    if (req && !(doc.fullscreenElement || doc.webkitFullscreenElement)) {
      try {
        var p = req.call(root);
        if (p && p.catch) p.catch(function () {});
      } catch (e) { /* no fullscreen in this browser */ }
    }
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
