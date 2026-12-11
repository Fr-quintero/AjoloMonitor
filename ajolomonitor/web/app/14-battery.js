  // ---- Phone battery ---------------------------------------------------------
  // Over USB the agent reads level and temperature with adb. On Wi-Fi only the
  // level the browser itself reports is available (where the browser supports it).

  var BATTERY_WARM = 38;
  var BATTERY_HOT = 42;    // alert from here on
  var BATTERY_RESET = 39;  // and again only after it cooled down below this
  var batteryAlerted = false;
  var browserBattery = null;
  if (navigator.getBattery) {
    try {
      navigator.getBattery().then(function (b) {
        // Desktops without a battery report "full and charging": not worth showing.
        var noBattery = b.level === 1 && b.charging && b.chargingTime === 0;
        if (!noBattery) browserBattery = b;
      }, function () {});
    } catch (e) { /* not allowed here */ }
  }

  function known(value) { return value !== null && value !== undefined; }

  function renderPhone(phone) {
    var box = $("phone-batt");
    var devices = phone && phone.devices ? phone.devices : [];
    var d = null;  // the hottest phone, if several are plugged in
    for (var i = 0; i < devices.length; i++) {
      if (!d || (devices[i].temp || 0) > (d.temp || 0)) d = devices[i];
    }
    box.innerHTML = "";
    if (!d && !browserBattery) {
      box.style.display = "none";
      return;
    }
    box.style.display = "inline";
    box.appendChild(icon("battery"));
    if (!d) {
      box.className = "phone-batt";
      box.appendChild(document.createTextNode(Math.round(browserBattery.level * 100) + "%"));
      return;
    }
    var text = known(d.level) ? d.level + "%" : "--";
    if (known(d.temp)) text += " · " + Math.round(d.temp) + "°C";
    box.appendChild(document.createTextNode(text));

    var hot = (known(d.temp) && d.temp >= BATTERY_HOT) || d.health === "overheat";
    box.className = "phone-batt" + (hot ? " hot" : known(d.temp) && d.temp >= BATTERY_WARM ? " warm" : "");
    if (hot && !batteryAlerted) {
      batteryAlerted = true;
      chime();
      toast("attention", "Phone battery is hot",
            (known(d.temp) ? Math.round(d.temp) + "°C · " : "") + "unplug it or give it more air", "alert", 15);
    } else if (!hot && known(d.temp) && d.temp < BATTERY_RESET) {
      batteryAlerted = false;
    }
  }
