  // ---- PC control (AJOLOCODE fork, 6.4) ----------------------------------------
  // Small buttons on the PC screen: music (previous, play/pause, next), mute, lock, suspend.
  // First tap arms the button ("¿Seguro?"), a second tap within 4 s sends it; otherwise it
  // disarms by itself. The PC only accepts it from a paired device on the local network.

  var ARM_MS = 4000;
  var CONTROL_NAMES = { previous: "Anterior", play_pause: "Pausa / play", next: "Siguiente",
                        mute: "Silenciar", lock: "Bloquear", suspend: "Suspender" };
  var armed = null;       // the button waiting for its second tap
  var armedHtml = "";     // what it showed before (an icon or a word)
  var armTimer = null;

  function disarm() {
    if (armed) {
      armed.className = "ctl";
      armed.innerHTML = armedHtml;
    }
    armed = null;
    clearTimeout(armTimer);
  }

  function controlStatus(text, bad) {
    var box = $("control-status");
    box.textContent = text;
    box.style.color = bad ? "var(--hot)" : "";
    setTimeout(function () { if (box.textContent === text) box.textContent = ""; }, 4000);
  }

  function pressControl(button) {
    var action = button.getAttribute("data-action"), label = CONTROL_NAMES[action] || action;
    if (armed !== button) {
      disarm();
      armed = button;
      armedHtml = button.innerHTML;
      button.className = "ctl armed";
      button.textContent = "\u00bfSeguro?";
      controlStatus(label + ": toca otra vez");
      armTimer = setTimeout(disarm, ARM_MS);
      return;
    }
    disarm();
    request("POST", "control", { action: action }, function (status, answer) {
      if (status === 200 && answer && answer.ok) controlStatus(label + " \u2713");
      else controlStatus(label + ": " + ((answer && answer.error) || "no se pudo"), true);
    });
  }

  var ctlButtons = $("control-block").getElementsByTagName("button");
  for (var cb = 0; cb < ctlButtons.length; cb++) {
    (function (button) {
      button.addEventListener("click", function (e) {
        e.stopPropagation();  // a press on a button is not a tap on the screen
        unlockAudio();
        pressControl(button);
      });
    })(ctlButtons[cb]);
  }
