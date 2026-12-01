/* DarsAI Mini App: five tabs (🏠 Today, 📚 Courses, 🎯 Konkur, 📊 Progress, 👤 Profile), and a section per live
 * course, loaded the first time it opens (sections/math.js: 📐 the Math room, 📘 Learn, ✍️ Practice).
 *
 * No telegram-web-app.js (telegram.org may be blocked where students are): the launch parameters come from the
 * page address (tgWebAppData, tgWebAppPlatform, tgWebAppThemeParams), and events go both ways through Telegram's
 * documented channel (TelegramWebviewProxy.postEvent, external.notify, or postMessage to the parent frame; events
 * back through Telegram.WebView.receiveEvent (Android), TelegramGameProxy.receiveEvent (iOS and macOS) or
 * "message" events (the web version)). The page's own ‹ Back link and main-action button stay until the first
 * event comes back, so a client that takes our events but sends none (an unofficial one, say) never leaves the
 * student stuck; then Telegram's buttons take over.
 *
 * One request when the app opens (GET /api/me) gives every tab; each change answers with the same data. The
 * page's own words are the app.* texts in index.html; the bot's words come with the data. Old phones: ES5 only.
 * A section registers itself with window.DarsAI.register(name, {render: function (parts) {...}}) and draws with
 * the helpers on window.DarsAI.
 */
(function () {
  "use strict";

  var texts = {};
  try { texts = JSON.parse(document.getElementById("texts").textContent); } catch (e) { texts = {}; }
  var lang = "en";

  function t(key, params) {
    var text = (texts[lang] && texts[lang][key]) || (texts.en && texts.en[key]) || key;
    Object.keys(params || {}).forEach(function (name) { text = text.split("{" + name + "}").join(params[name]); });
    return text;
  }

  function digits(value) {
    var text = String(value);
    return lang === "fa" ? text.replace(/[0-9]/g, function (d) { return "۰۱۲۳۴۵۶۷۸۹"[d]; }).replace(".", "٫") : text;
  }

  function setLanguage(code) {
    lang = code === "fa" ? "fa" : "en";
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "fa" ? "rtl" : "ltr";
  }

  // ---- launch parameters (kept for a reload inside Telegram) ----
  function readParams() {
    var params = {};
    [window.location.hash.slice(1), window.location.search.slice(1)].forEach(function (part) {
      part.split("&").forEach(function (pair) {
        var at = pair.indexOf("=");
        if (at < 1) return;
        try {
          var key = decodeURIComponent(pair.slice(0, at));
          if (!(key in params)) params[key] = decodeURIComponent(pair.slice(at + 1).replace(/\+/g, "%20"));
        } catch (e) { /* a malformed part: skip it */ }
      });
    });
    try {
      if (params.tgWebAppData) sessionStorage.setItem("darsai_launch", JSON.stringify(params));
      else params = JSON.parse(sessionStorage.getItem("darsai_launch") || "{}");
    } catch (e) { /* storage may be off */ }
    return params;
  }

  // ---- Telegram's event channel ----
  function postEvent(type, data) {
    try {
      if (window.TelegramWebviewProxy && window.TelegramWebviewProxy.postEvent) {
        window.TelegramWebviewProxy.postEvent(type, JSON.stringify(data || {}));
        return true;
      }
      if (window.external && "notify" in window.external) {
        window.external.notify(JSON.stringify({ eventType: type, eventData: data || {} }));
        return true;
      }
      if (window.parent && window.parent !== window) {
        window.parent.postMessage(JSON.stringify({ eventType: type, eventData: data || {} }), "*");
        return true;
      }
    } catch (e) { /* no channel */ }
    return false;
  }

  function applyTheme(theme) {
    if (!theme || typeof theme !== "object") return;
    var style = document.documentElement.style;
    Object.keys(theme).forEach(function (name) {
      if (/^#[0-9a-fA-F]{3,8}$/.test(theme[name])) style.setProperty("--tg-" + name.replace(/_/g, "-"), theme[name]);
    });
  }

  function haptic(kind) {
    if (!bridge) return;
    if (kind === "select") postEvent("web_app_trigger_haptic_feedback", { type: "selection_change" });
    else postEvent("web_app_trigger_haptic_feedback", { type: "notification", notification_type: kind });
  }

  // An event from Telegram. The first one shows that the channel works both ways: from then on the page's own
  // back link and main button are hidden (the "telegram-buttons" class) and Telegram's are the ones to press.
  var heard = false;

  function receiveEvent(type, data) {
    if (typeof data === "string") {
      try { data = JSON.parse(data); } catch (e) { data = null; }
    }
    if (!heard) {
      heard = true;
      document.documentElement.className = "telegram-buttons";
    }
    if (type === "theme_changed" && data) applyTheme(data.theme_params);
    else if (type === "main_button_pressed") runMain();
    else if (type === "back_button_pressed") goBack();
  }
  window.Telegram = window.Telegram || {};
  window.Telegram.WebView = window.Telegram.WebView || {};
  window.Telegram.WebView.receiveEvent = receiveEvent;  // Android
  window.TelegramGameProxy = window.TelegramGameProxy || {};
  window.TelegramGameProxy.receiveEvent = receiveEvent;  // iOS and macOS
  window.TelegramGameProxy_receiveEvent = receiveEvent;
  window.addEventListener("message", function (event) {
    if (event.source !== window.parent) return;  // only Telegram's frame around the app may send events
    try {
      var message = typeof event.data === "string" ? JSON.parse(event.data) : event.data;
      if (message && message.eventType) receiveEvent(message.eventType, message.eventData);
    } catch (e) { /* not for us */ }
  });

  // ---- drawing helpers ----
  var main = document.getElementById("app");
  var tabs = document.getElementById("tabs");
  var footer = document.getElementById("footer");

  function element(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function button(label, className, action) {
    var node = element("button", className, label);
    node.type = "button";
    node.addEventListener("click", function () { if (!busy) action(); });
    return node;
  }

  function add(parent) {
    for (var i = 1; i < arguments.length; i++) if (arguments[i]) parent.appendChild(arguments[i]);
    return parent;
  }

  function bar(done, target) {
    var track = element("div", "bar");
    var fill = add(track, element("div", "fill")).firstChild;
    fill.style.width = Math.max(0, Math.min(100, target ? 100 * done / target : Number(done) || 0)) + "%";
    return track;
  }

  function showMessage(key, retry) {
    main.textContent = "";
    tabs.hidden = true;
    footer.hidden = true;
    setMainButton(null);
    setBackButton(false);
    main.appendChild(element("p", "status", t(key)));
    if (retry) main.appendChild(button(t("app.retry"), "", function () { window.location.reload(); }));
  }

  var toastTimer = null;
  function toast(text) {
    var box = document.getElementById("toast");
    box.textContent = text;
    box.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { box.hidden = true; }, 2600);
  }

  // ---- Telegram's main and back buttons (and the page's own, until Telegram's are known to work) ----
  var mainAction = null, mainLabel = "", mainDanger = false;

  function setMainButton(action, label, danger) {
    if (overlaySaved) {
      // A sheet is open: the screen's main button waits until it closes.
      overlaySaved = [action, label || "", !!danger];
      return;
    }
    mainAction = action;
    mainLabel = label || "";
    mainDanger = !!danger;
    if (!bridge) return;
    var setup = { is_visible: !!action, is_active: !!action, text: label || "" };
    if (danger) { setup.color = "#e53935"; setup.text_color = "#ffffff"; }
    postEvent("web_app_setup_main_button", setup);
  }

  // The screen's one main action: Telegram's main button, and the page's own button at the end of the screen until
  // Telegram's is known to work (an event came back). Both run runMain(), so one tap runs it once.
  function primary(label, action, danger) {
    setMainButton(action, label, danger);
    return button(label, (danger ? "wide danger" : "wide") + " own-main", runMain);
  }

  var lastMain = 0;

  function runMain() {
    var now = new Date().getTime();
    if (!mainAction || busy || now - lastMain < 700) return;
    lastMain = now;
    mainAction();
  }

  function setBackButton(visible) {
    if (bridge && !overlaySaved) postEvent("web_app_setup_back_button", { is_visible: visible });
  }

  // A sheet over the screen (the 🧰 toolbox): while it is open the screen's main button is hidden and back closes
  // it. Returns the function that closes it (close: what the sheet does to go away).
  var overlayClose = null, overlaySaved = null;

  function openOverlay(close) {
    var saved = [mainAction, mainLabel, mainDanger];
    setMainButton(null);
    setBackButton(true);
    overlaySaved = saved;
    overlayClose = function () {
      var restore = overlaySaved;
      overlayClose = overlaySaved = null;
      close();
      setMainButton(restore[0], restore[1], restore[2]);
      setBackButton(route().split("/").length > 1);
    };
    return overlayClose;
  }

  // ---- routes: #today, #courses, #courses/<id>, #courses/math/…, #konkur, #progress, #profile, #profile/privacy,
  // #profile/delete. Back goes to the screen the student came from (or one level up when the app opened there).
  var TABS = [["today", "🏠"], ["courses", "📚"], ["konkur", "🎯"], ["progress", "📊"], ["profile", "👤"]];
  var depth = 0;  // screens opened in the app, so back can go to the one before

  function route() {
    var hash = window.location.hash.slice(1);
    return !hash || hash.indexOf("tgWebApp") >= 0 ? "today" : hash;
  }

  function go(to) {
    if (route() === to) return render();
    depth++;
    window.location.hash = to;
  }

  var lastBack = 0;

  function goBack() {
    var now = new Date().getTime();
    if (now - lastBack < 500) return;  // the page's ‹ Back and Telegram's back arrow, both pressed
    lastBack = now;
    if (overlayClose) return overlayClose();
    var parts = route().split("/");
    if (parts.length < 2) return;
    if (depth > 0) {
      depth--;
      window.history.back();
    } else {
      window.location.hash = parts.slice(0, -1).join("/");
    }
  }

  function drawTabs(current) {
    tabs.textContent = "";
    tabs.hidden = false;
    TABS.forEach(function (tab) {
      var item = button("", "tab" + (tab[0] === current ? " on" : ""), function () {
        if (tab[0] !== route()) haptic("select");
        go(tab[0]);
      });
      add(item, element("span", "icon", tab[1]), element("span", "", t("app.tab_" + tab[0])));
      tabs.appendChild(item);
    });
  }

  // ---- the server ----
  var data = null;
  var busy = false;

  function request(path, body) {
    var options = { headers: { "Authorization": "tma " + initData } };
    if (body) {
      options.method = "POST";
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    return fetch(path, options).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (json) {
        return { status: response.status, json: json };
      });
    });
  }

  // A request (a change, or with no body a GET): done() gets what the server answered, failed(status, json) may
  // handle an error itself (returning true), else the student hears what went wrong.
  function change(path, body, done, failed) {
    if (busy) return;
    busy = true;
    document.body.className = "busy";
    request(path, body).then(function (result) {
      busy = false;
      document.body.className = "";
      if (result.status === 200) return done(result.json);
      if (failed && failed(result.status, result.json)) return;
      problem(result.status);
    }).catch(function () {
      busy = false;
      document.body.className = "";
      problem(0);
    });
  }

  // What the student hears when a request fails (status 0: no connection).
  function problem(status) {
    if (status === 401) return showMessage("app.reopen", false);
    if (status === 403) return showMessage("app.closed", false);
    haptic("error");
    toast(t(status === 0 ? "app.offline" : status === 429 ? "app.slow" : "app.failed"));
  }

  function update(path, body) {
    change(path, body, function (json) {
      data = json;
      haptic("success");
      toast(t("app.saved"));
      render();
    });
  }

  function course(id) {
    for (var i = 0; i < data.courses.length; i++) if (data.courses[i].id === id) return data.courses[i];
    return null;
  }

  function openCourse(item) {
    go("courses/" + item.id);
  }

  function practice(topic) {
    go("courses/math/practice/" + topic);
  }

  // ---- 🏠 Today ----
  function today() {
    var day = data.today, next = day["continue"];
    add(main, element("h1", "", firstName ? t("app.hello", { name: firstName }) : t("app.hello_anon")));

    var week = element("div", "week");
    day.week.forEach(function (d) {
      week.appendChild(element("span", "day" + (d.active ? " active" : "") + (d.today ? " today" : "") + (d.future ? " future" : ""), d.label));
    });
    add(main, add(element("section", "card"), element("div", "big", day.streak), week, element("p", "hint", day.streak_hint)));
    add(main, add(element("section", "card"), element("div", "", day.goal.text), bar(day.goal.done, day.goal.target)));
    add(main, add(button("", "card next", function () { practice(next.topic); }),
                  element("div", "strong", next.label), element("div", "hint", next.where)));

    add(main, element("h2", "", t("app.courses_title")));
    var chips = element("div", "chips");
    data.courses.forEach(function (item) {
      chips.appendChild(button(item.label + (item.live ? "" : " 🔜"), "chip", function () { openCourse(item); }));
    });
    add(main, chips, element("h2", "", t("app.tools")));
    var tools = element("div", "tools");
    day.tools.forEach(function (tool) {
      tools.appendChild(button(tool.label, "secondary", function () { go("courses/math/" + tool.action); }));
    });
    add(main, tools, primary(next.label, function () { practice(next.topic); }));
  }

  // ---- 📚 Courses and 🎯 Konkur ----
  function courses() {
    add(main, element("h1", "", t("app.courses_title")));
    data.courses.forEach(function (item) {
      if (item.kind === "exam") return;
      add(main, add(button("", "row", function () { openCourse(item); }), element("span", "strong", item.label),
                    element("span", "hint", item.live ? "" : (item.notified ? "✅ " : "") + t("app.soon"))));
    });
  }

  function soon(item) {
    add(main, element("p", "text", item.soon), element("p", "hint", item.notified ? data.labels.soon_saved : data.labels.soon_ask));
    if (!item.notified) add(main, primary(data.labels.notify, function () { update("/api/me/notify", { course: item.id }); }));
  }

  // ---- 📊 Progress (step 1's page) ----
  function progress() {
    var page = data.progress;
    add(main, element("h1", "", page.title));
    if (page.empty) add(main, element("p", "status", page.empty));
    (page.sections || []).forEach(function (section) {
      var list = element("ul", "topics");
      section.topics.forEach(function (topic) {
        list.appendChild(add(element("li", "card"), element("div", "strong", topic.name), bar(topic.percent), element("div", "hint", topic.detail)));
      });
      add(main, element("h2", "", section.level), list);
    });
    if (page.suggest && !page.empty) add(main, element("p", "", page.suggest));
  }

  // ---- 👤 Profile ----
  function choices(items, isOn, choose) {
    var box = element("div", "options");
    items.forEach(function (item) {
      var on = isOn(item);
      box.appendChild(button((on ? "✓ " : "") + item.label, "option" + (on ? " on" : ""), function () { choose(item, on); }));
    });
    return box;
  }

  function profile() {
    var me = data.profile, premium = me.premium;
    function setting(name) {
      return function (item, on) { if (!on) update("/api/me/settings", { name: name, value: item.id }); };
    }
    add(main, element("h1", "", t("app.profile_title")),
        element("h2", "", data.labels.level), choices(me.levels, function (item) { return item.id === me.level; }, setting("level")),
        element("h2", "", data.labels.language), choices(me.languages, function (item) { return item.id === me.language; }, setting("language")),
        element("h2", "", premium.title), element("p", "text", premium.text), element("p", "", premium.question),
        choices(premium.choices, function (item) { return item.picked; }, function (item, on) {
          update("/api/me/premium", { choice: item.id, picked: !on });
        }),
        premium.thanks ? element("p", "hint", premium.thanks) : null,
        element("hr", ""),
        button(data.labels.privacy, "row", function () { go("profile/privacy"); }),
        button(data.labels["delete"], "row danger-text", function () { go("profile/delete"); }));
  }

  function deleteMyData() {
    add(main, element("p", "text", data.profile.delete_confirm));
    add(main, primary(data.labels.delete_yes, function () {
      change("/api/me/delete", { confirm: true }, function (json) {
        haptic("success");
        data = null;  // nothing from before is shown again
        showMessage("app.close", false);
        main.firstChild.className = "text";
        main.firstChild.textContent = json.text;
        add(main, primary(t("app.close"), function () { if (!postEvent("web_app_close", {})) window.location.reload(); }));
      });
    }, true));
    add(main, button(data.labels.cancel, "wide secondary", goBack));
  }

  // ---- a math field: the keypad, or the phone's keyboard (⌨️). Practice's answer and Solve's equation ----
  var SUPERSCRIPT = "⁰¹²³⁴⁵⁶⁷⁸⁹", PERSIAN = "۰۱۲۳۴۵۶۷۸۹";
  // The keys, left to right in both languages. "kb": the phone's keyboard; "del": delete the last character.
  var KEYS = ["7", "8", "9", "(", ")", "4", "5", "6", "x", "²", "1", "2", "3", "+", "−", "0", ".", ",", "/", "^",
              "√", "kb", "del"];

  // x^3 shows as x³ (the text itself keeps "^").
  function pretty(value) {
    return value.replace(/\^([0-9۰-۹]+)/g, function (all, power) {
      return power.replace(/[0-9۰-۹]/g, function (d) {
        var at = PERSIAN.indexOf(d);
        return SUPERSCRIPT.charAt(at >= 0 ? at : Number(d));
      });
    });
  }

  function keyText(key) {
    if (/[0-9]/.test(key)) return lang === "fa" ? PERSIAN.charAt(Number(key)) : key;
    if (key === ",") return lang === "fa" ? "، " : ", ";
    if (key === "=") return " = ";
    return key;  // "." in both languages: the Persian decimal mark ٫ looks like the "/" key beside it
  }

  // state: {value, phone, focus}, kept by the screen across redraws. options: {label, equals ("=" in place of ","),
  // enter: what Enter on the phone's keyboard does}.
  function mathInput(state, options) {
    var box = add(element("div", "answer-box"), element("div", "strong", options.label));
    if (!state.phone) {
      var display = element("div", "answer", pretty(state.value));
      display.dir = "ltr";
      display.setAttribute("role", "status");
      return add(box, display, keypad(state, display, options.equals));
    }
    var input = element("input", "answer");
    input.type = "text";
    input.dir = "ltr";
    input.value = state.value;
    input.maxLength = 200;
    input.setAttribute("autocomplete", "off");
    input.setAttribute("autocapitalize", "off");
    input.setAttribute("aria-label", options.label);
    input.addEventListener("input", function () { state.value = input.value; });
    input.addEventListener("keydown", function (event) {
      if (event.keyCode === 13) {
        event.preventDefault();
        options.enter();
      }
    });
    if (state.focus) {
      state.focus = false;
      setTimeout(function () { input.focus(); }, 0);
    }
    return add(box, input, button(t("app.keypad"), "link", function () {
      state.phone = false;
      render();
    }));
  }

  function keypad(state, display, equals) {
    var pad = element("div", "keypad");
    pad.dir = "ltr";
    KEYS.forEach(function (key) {
      if (equals && key === ",") key = "=";
      var label = key === "kb" ? "⌨️" : key === "del" ? "⌫" : keyText(key).replace(/\s/g, "");
      var node = button(label, "key" + (/[0-9.]/.test(key) ? "" : " op") + (key === "kb" || key === "del" ? " two" : ""), function () {
        if (key === "kb") {
          state.phone = true;
          state.focus = true;
          return render();
        }
        if (key === "del") state.value = state.value.replace(/\s+$/, "").slice(0, -1);
        else if (state.value.length < 100) state.value += keyText(key);
        display.textContent = pretty(state.value);
      });
      if (key === "kb") node.setAttribute("aria-label", t("app.keyboard"));
      if (key === "del") node.setAttribute("aria-label", t("app.erase"));
      add(pad, node);
    });
    return pad;
  }

  // ---- sections: a live course's screens, loaded the first time they open ----
  // Its styles (sections/<name>.css) and its script (sections/<name>.js); done(ok) when both are there.
  var sections = {}, loading = {}, styled = {};

  function loadSection(name, done) {
    if (loading[name]) return;
    loading[name] = true;
    var pending = 0, ok = true;
    function fetchFile(node, failed) {
      pending++;
      node.onload = function () { loaded(); };
      node.onerror = function () {
        ok = false;
        node.parentNode.removeChild(node);
        failed();
        loaded();
      };
      document.head.appendChild(node);
    }
    function loaded() {
      if (--pending) return;
      loading[name] = false;
      done(ok && !!sections[name]);
    }
    if (!styled[name]) {
      var sheet = document.createElement("link");
      sheet.rel = "stylesheet";
      sheet.href = "/app/sections/" + name + ".css";
      styled[name] = true;
      fetchFile(sheet, function () { styled[name] = false; });
    }
    if (!sections[name]) {
      var script = document.createElement("script");
      script.src = "/app/sections/" + name + ".js";
      fetchFile(script, function () {});
    }
    if (!pending) {
      loading[name] = false;
      done(!!sections[name]);
    }
  }

  function section(name, parts) {
    if (sections[name]) return sections[name].render(parts);
    var asked = route();
    add(main, element("p", "status", t("app.loading")));
    loadSection(name, function (ok) {
      if (route() !== asked) return;
      if (ok) return render();
      main.textContent = "";
      add(main, element("p", "status", t("app.offline")), button(t("app.retry"), "", render));
    });
  }

  // After practice the tabs' data (goal, ▶️ Continue, progress) is old: it is loaded again before they show.
  var stale = false;

  function refresh() {
    stale = false;
    setMainButton(null);  // the last screen's main action is gone while this loads
    main.textContent = "";
    add(main, element("p", "status", t("app.loading")));
    request("/api/me").then(function (result) {
      if (result.status === 200) data = result.json;
      render();
    }).catch(render);
  }

  // ---- the current screen ----
  function render() {
    if (!data) return;
    setLanguage(data.lang);
    var parts = route().split("/"), tab = parts[0], sub = parts[1] || "";
    var live = tab === "courses" && course(sub) && course(sub).live;
    if (stale && !live) return refresh();
    main.textContent = "";
    setMainButton(null);
    setBackButton(!!sub);
    var tool = parts[2] === "tutor" || parts[2] === "solve" || parts[2] === "plot";
    var bar = element("div", "topbar");
    if (sub) add(bar, button("‹ " + t("app.back"), "link own-back", goBack));
    if (tab === "today" || (live && sub === "math" && !tool)) add(bar, toolboxButton(parts));
    if (bar.firstChild) add(main, bar);
    drawTabs(tab);
    if (live) section(sub, parts.slice(2));
    else if (tab === "courses" && course(sub)) soon(course(sub));
    else if (tab === "courses") courses();
    else if (tab === "konkur" && course("konkur")) soon(course("konkur"));
    else if (tab === "progress") progress();
    else if (tab === "profile" && sub === "privacy") add(main, element("p", "text", data.profile.privacy));
    else if (tab === "profile" && sub === "delete") deleteMyData();
    else if (tab === "profile") profile();
    else today();
    footer.hidden = tab !== "today";
    window.scrollTo(0, 0);
  }

  window.addEventListener("hashchange", function () {
    if (overlayClose) overlayClose();
    render();
  });

  // 🧰 Ask the tutor, Solve and Plot over any of these screens (sections/tools.js). From a lesson or a question,
  // the tutor is about its topic.
  function toolboxButton(parts) {
    var topic = parts[2] === "learn" || parts[2] === "practice" ? parts[3] || "" : "";
    var node = button("🧰", "toolbox", function () {
      loadSection("tools", function (ok) {
        if (ok) sections.tools.sheet(topic);
        else problem(0);
      });
    });
    node.setAttribute("aria-label", t("app.tools"));
    return node;
  }

  // ---- how long it took ----
  function now() { return window.performance && performance.now ? performance.now() : 0; }

  function timings() {
    var result = {};
    var entry = window.performance && performance.getEntriesByType && performance.getEntriesByType("navigation")[0];
    if (entry) {
      result.dns_ms = entry.domainLookupEnd - entry.domainLookupStart;
      result.connect_ms = entry.connectEnd - entry.connectStart;
      result.ttfb_ms = entry.responseStart - entry.startTime;
      result.dom_ms = entry.domContentLoadedEventEnd > 0 ? entry.domContentLoadedEventEnd - entry.startTime : null;
    } else if (window.performance && performance.timing) {
      var old = performance.timing;
      result.dns_ms = old.domainLookupEnd - old.domainLookupStart;
      result.connect_ms = old.connectEnd - old.connectStart;
      result.ttfb_ms = old.responseStart - old.navigationStart;
      result.dom_ms = old.domContentLoadedEventEnd > 0 ? old.domContentLoadedEventEnd - old.navigationStart : null;
    }
    return result;
  }

  function report(apiMs, totalMs) {
    var body = timings();
    body.platform = params.tgWebAppPlatform || "unknown";
    body.bridge = bridge;
    body.api_ms = apiMs;
    body.total_ms = totalMs;
    try {
      fetch("/api/miniapp/ping", {
        method: "POST",
        keepalive: true,
        headers: { "Authorization": "tma " + initData, "Content-Type": "application/json" },
        body: JSON.stringify(body)
      }).catch(function () { /* the measurement is best effort */ });
    } catch (e) { /* no fetch */ }
  }

  // ---- what sections draw with ----
  window.DarsAI = {
    register: function (name, drawer) { sections[name] = drawer; },
    t: t, digits: digits, element: element, button: button, add: add, bar: bar, toast: toast, haptic: haptic,
    primary: primary, change: change, request: request, problem: problem, go: go, goBack: goBack, render: render,
    route: route, main: main, section: section, mathInput: mathInput, pretty: pretty, openOverlay: openOverlay,
    data: function () { return data; },
    setData: function (json) { data = json; },
    lang: function () { return lang; },
    busy: function () { return busy; },
    hideTabs: function () { tabs.hidden = true; },
    markStale: function () { stale = true; },
    update: update
  };

  // ---- start ----
  var params = readParams();
  var initData = params.tgWebAppData || "";
  var firstName = "";  // shown on this page only: never sent on its own or stored
  try { applyTheme(JSON.parse(params.tgWebAppThemeParams || "{}")); } catch (e) { /* no theme */ }
  try {
    var user = JSON.parse(new URLSearchParams(initData).get("user") || "{}");
    firstName = String(user.first_name || "").slice(0, 40);
    setLanguage(String(user.language_code || "").indexOf("fa") === 0 ? "fa" : "en");
  } catch (e) { setLanguage("en"); }

  var bridge = postEvent("web_app_ready", {});
  postEvent("web_app_expand", {});
  postEvent("web_app_request_theme", {});
  postEvent("web_app_request_viewport", {});  // a working client answers both, which shows its events reach us

  if (!initData) {
    showMessage("app.open_in_telegram", false);
    return;
  }
  showMessage("app.loading", false);
  var asked = now();
  request("/api/me").then(function (result) {
    if (result.status === 401) throw new Error("app.reopen");
    if (result.status === 403) throw new Error("app.closed");
    if (result.status === 429) throw new Error("app.slow");
    if (result.status !== 200) throw new Error("app.offline");
    var apiMs = now() - asked;
    data = result.json;
    render();
    var totalMs = now();
    footer.textContent = t("app.opened_in", { seconds: digits((totalMs / 1000).toFixed(1)) });
    report(apiMs, totalMs);
  }).catch(function (error) {
    var key = error && /^app\./.test(error.message) ? error.message : "app.offline";
    showMessage(key, key !== "app.closed");
  });
})();
