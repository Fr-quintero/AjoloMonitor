  // ---- DeepSeek balance helpers (AJOLOCODE fork) -------------------------------
  // Used by "Mis créditos" (27-credits.js); the old AI-screen card was removed in Fase 3.

  var CURRENCY_SIGN = { USD: "$", CNY: "\u00a5" };

  function money(n) {
    return n === null || n === undefined ? "--" : n.toFixed(2);
  }

  function hourMinute(epoch) {
    var d = new Date(epoch * 1000);
    return pad(d.getHours()) + ":" + pad(d.getMinutes());
  }

  var DEEPSEEK_STATE = {
    no_key: "Sin configurar",
    offline: "Sin conexi\u00f3n",
    bad_key: "Clave inv\u00e1lida",
    error: "Error",
    loading: "Consultando\u2026"
  };
