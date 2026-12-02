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

  // Light or dark as the student's Telegram is: Telegram sends no "dark" as such, so (like its own script) we look
  // at the theme's background. Then our palette, not Telegram's colours (outside Telegram: the phone's setting).
  var dark = false;

  function applyTheme(theme) {
    var background = theme && /^#[0-9a-fA-F]{6}$/.test(theme.bg_color) ? theme.bg_color : "";
    if (background) {
      var rgb = [1, 3, 5].map(function (i) { return parseInt(background.substr(i, 2), 16); });
      dark = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] < 128;
    } else {
      dark = !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    }
    var root = document.documentElement.classList;
    if (dark) root.add("dark");
    else root.remove("dark");
    frameColours(route() === "today");
  }

  // Telegram's own header, background and bottom bar in our colours, where the client can (by its version: "7.10"
  // is after "7.2", so major and minor are compared apart).
  var version = [0, 0];

  function supports(major, minor) {
    return version[0] > major || (version[0] === major && version[1] >= minor);
  }

  function frameColours(navyHeader) {
    if (!bridge) return;
    var page = dark ? "#0B1230" : "#F4F6FB";
    if (supports(6, 1)) postEvent("web_app_set_background_color", { color: page });
    if (supports(6, 9)) postEvent("web_app_set_header_color", { color: navyHeader ? "#13205A" : page });
    if (supports(7, 10)) postEvent("web_app_set_bottom_bar_color", { color: dark ? "#141C40" : "#FFFFFF" });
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
      document.documentElement.classList.add("telegram-buttons");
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

  // Our own icons (emoji look different on every phone, and old Android shows boxes). One path each, 24 × 24.
  var ICONS = {
    today: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
    courses: "M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11",
    konkur: "M12 3a9 9 0 1 0 .01 0zM12 7a5 5 0 1 0 .01 0zM12 11.2a.8.8 0 1 0 .01 0z",
    progress: "M5 20V11M11 20V5M17 20v-6M3 20h18",
    profile: "M12 4a4 4 0 1 0 .01 0zM4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
    math: "M17 5H7l6 7-6 7h10",
    physics: "M2 12a10 4 0 1 0 20 0a10 4 0 1 0-20 0M12 2a4 10 0 1 0 0 20a4 10 0 1 0 0-20M12 11a1 1 0 1 0 .01 0z",
    chemistry: "M9 3h6M10 3v6l-5.5 10a1.5 1.5 0 0 0 1.3 2h12.4a1.5 1.5 0 0 0 1.3-2L14 9V3M7 15h10",
    biology: "M8 3c0 6 8 6 8 9s-8 3-8 9M16 3c0 6-8 6-8 9s8 3 8 9M9 7h6M9 17h6",
    ai: "M6 6h12v12H6zM9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4",
    astronomy: "M12 7a5 5 0 1 0 .01 0zM3 16c3 1 15-4 18-9",
    learn: "M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z",
    practice: "M4 20h4L19 9l-4-4L4 16zM13 7l4 4",
    tutor: "M4 5h16v11H9l-5 4z",
    solve: "M5 3h14v18H5zM8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01",
    plot: "M3 3v18h18M6 16c3-9 6-9 8-4s3 4 5-2",
    toolbox: "M3 7h18v13H3zM9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3 13h18",
    trophy: "M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8",
    send: "M12 19V5M5 12l7-7 7 7",
    hint: "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z",
    fire: "M12 2c1.2 3.6 5.5 5.5 5.5 10.6A5.5 5.5 0 0 1 6.5 12.6c0-2.2 1-3.6 2-4.6.3 1.9 1.2 3 2.5 3.3C10.7 8 10.8 4.8 12 2z",
    star: "M12 2.5l2.9 6 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.2 1.3-6.6-4.9-4.6 6.6-.8z",
    play: "M8 5v14l11-7z"
  };
  var FILLED = { fire: true, star: true, play: true };

  function icon(name, className) {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "icon i-" + name + (className ? " " + className : ""));
    svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", ICONS[name] || "");
    if (FILLED[name]) path.setAttribute("fill", "currentColor");
    else {
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.9");
      path.setAttribute("stroke-linecap", "round");
      path.setAttribute("stroke-linejoin", "round");
    }
    svg.appendChild(path);
    return svg;
  }

  // The bot's words without an emoji at their start or end, where the app draws an icon instead (the chat keeps them).
  var EMOJI = "(?:(?:[\\uD800-\\uDBFF][\\uDC00-\\uDFFF]|[\\u2190-\\u2BFF])[\\uFE0F\\u20E3]?\\u200D?)+";
  var EDGE_EMOJI = new RegExp("^" + EMOJI + "\\s*|\\s*" + EMOJI + "$", "g");

  function plain(text) {
    return String(text || "").replace(EDGE_EMOJI, "");
  }

  function skeleton() {
    var box = element("div", "");
    add(box, element("div", "sk line"), element("div", "sk block"), element("div", "sk block"));
    return box;
  }

  // A goal ring: done of target, in the given size.
  function ring(done, target, size, stroke) {
    var r = (size - stroke) / 2, length = 2 * Math.PI * r, svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 " + size + " " + size);
    svg.setAttribute("class", "ring");
    svg.setAttribute("aria-hidden", "true");
    [["track", length], ["done", length * Math.min(1, done / target)]].forEach(function (part) {
      if (!part[1]) return;  // nothing done yet: no dot
      var circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      circle.setAttribute("cx", size / 2);
      circle.setAttribute("cy", size / 2);
      circle.setAttribute("r", r);
      circle.setAttribute("class", part[0]);
      circle.setAttribute("stroke-dasharray", part[1].toFixed(1) + " " + length.toFixed(1));
      circle.setAttribute("transform", "rotate(-90 " + size / 2 + " " + size / 2 + ")");
      svg.appendChild(circle);
    });
    return svg;
  }

  // A right answer (and, bigger, the day's goal): a few gold stars for under a second, and the success haptic.
  function celebrate(big) {
    haptic("success");
    var burst = element("div", "burst"), count = big ? 12 : 7;
    for (var i = 0; i < count; i++) {
      var star = icon("star"), angle = 2 * Math.PI * i / count, reach = big ? 130 : 90;
      star.style.setProperty("--x", Math.round(Math.cos(angle) * reach) + "px");
      star.style.setProperty("--y", Math.round(Math.sin(angle) * reach) + "px");
      burst.appendChild(star);
    }
    document.body.appendChild(burst);
    setTimeout(function () { if (burst.parentNode) burst.parentNode.removeChild(burst); }, 1000);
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
  var TABS = ["today", "courses", "konkur", "progress", "profile"];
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
      var item = button("", "tab" + (tab === current ? " on" : ""), function () {
        if (tab !== route()) haptic("select");
        go(tab);
      });
      add(item, add(element("span", "pill"), icon(tab)), element("span", "", t("app.tab_" + tab)));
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

  // ---- 🏠 Today (S2-Today): a navy hero, ▶️ Continue over its edge, the courses, Konkur ----
  function today() {
    var day = data.today, next = day["continue"], me = data.profile;
    var level = me.levels.filter(function (item) { return item.id === me.level; })[0];
    var hero = element("section", "hero");
    add(hero, add(element("div", "hero-row"),
                  add(element("div", "grow"), element("h1", "", firstName ? t("app.hello", { name: firstName }) : t("app.hello_anon")),
                      element("div", "on-navy", plain(course("math").label) + (level ? " · " + level.label : ""))),
                  toolboxButton(["today"])));
    var goal = day.goal;
    add(hero, add(element("div", "hero-stats"),
                  add(element("div", "hero-row grow"), icon("fire"),
                      add(element("div", ""), element("div", "num", digits(day.streak_days)),
                          element("div", "on-navy", t(day.streak_days === 1 ? "app.day_in_row" : "app.days_in_row")))),
                  add(element("div", ""), element("div", "on-navy", t("app.goal_title")),
                      element("div", "strong", t("app.goal_count", { done: digits(goal.done), target: digits(goal.target) }))),
                  ring(goal.done, goal.target, 60, 7)));
    var week = element("div", "week");
    day.week.forEach(function (d) {
      add(week, add(element("div", "day" + (d.active ? " active" : "") + (d.today ? " today" : "")), element("span", "", d.label), element("i", "")));
    });
    add(main, add(hero, week));
    add(main, add(button("", "card next", function () { practice(next.topic); }), add(element("span", "play"), icon("play")),
                  add(element("span", "grow"), element("div", "small-accent", t(next.continuing ? "app.continue" : "app.start")),
                      element("div", "strong", next.name), element("div", "hint", next.where))));
    add(main, element("h2", "", plain(t("app.courses_title"))));
    var tiles = element("div", "tiles3"), exam = null;
    data.courses.forEach(function (item) {
      if (item.kind === "exam") return (exam = item);
      add(tiles, add(button("", "course" + (item.live ? " live" : ""), function () { openCourse(item); }),
                     add(element("span", "dot c-" + item.id), icon(item.id)), element("span", "", plain(item.label)),
                     item.live ? null : element("span", "hint", plain(t("app.soon")))));
    });
    add(main, tiles);
    if (exam) {
      add(main, add(button("", "navy-row", function () { openCourse(exam); }), icon("trophy"),
                    element("span", "grow strong", plain(exam.label)), element("span", "on-navy", plain(t("app.soon")))));
    }
    add(main, primary(plain(next.label), function () { practice(next.topic); }));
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
    add(main, skeleton());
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
    add(main, skeleton());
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
    // A new student answers the welcome's three questions first, one set up before grades their grade
    // (sections/welcome.js); afterwards it's gone.
    var welcome = data.setup_done === false, grade = !welcome && data.grade_needed === true;
    if ((welcome || grade) !== (tab === "welcome")) {
      return window.location.replace("#" + (welcome ? "welcome" : grade ? "welcome/grade" : "today"));
    }
    var live = tab === "courses" && course(sub) && course(sub).live;
    if (stale && !live) return refresh();
    main.textContent = "";
    setMainButton(null);
    setBackButton(!!sub);
    var tool = parts[2] === "tutor" || parts[2] === "solve" || parts[2] === "plot";
    var bar = element("div", "topbar");
    if (sub) add(bar, button("‹ " + t("app.back"), "link own-back", goBack));
    if (live && sub === "math" && !tool) add(bar, toolboxButton(parts));  // Today has it in its hero
    if (bar.firstChild) add(main, bar);
    drawTabs(tab);
    if (tab === "welcome") {
      tabs.hidden = true;
      section("welcome", parts.slice(1));
    } else if (live) section(sub, parts.slice(2));
    else if (tab === "courses" || tab === "konkur" || tab === "progress" || tab === "profile") section("me", parts);
    else today();
    footer.hidden = tab !== "today";
    frameColours(tab === "today");
    window.scrollTo(0, 0);
  }

  window.addEventListener("hashchange", function () {
    if (overlayClose) overlayClose();
    render();
  });

  // 🧰 Ask the tutor, Solve and Plot over any of these screens (sections/tools.js). From a lesson or a question,
  // the tutor is about its topic.
  function toolboxButton(parts) {
    var topic = parts[2] === "learn" || parts[2] === "practice" || parts[2] === "topic" ? parts[3] || "" : "";
    var node = button("", "toolbox", function () {
      loadSection("tools", function (ok) {
        if (ok) sections.tools.sheet(topic);
        else problem(0);
      });
    });
    node.setAttribute("aria-label", t("app.tools"));
    node.appendChild(icon("toolbox"));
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
    // A section's own texts, which the server puts at the start of its script.
    addTexts: function (more) {
      Object.keys(more).forEach(function (code) {
        texts[code] = texts[code] || {};
        Object.keys(more[code]).forEach(function (key) { texts[code][key] = more[code][key]; });
      });
    },
    t: t, digits: digits, element: element, button: button, add: add, bar: bar, toast: toast, haptic: haptic,
    primary: primary, change: change, request: request, problem: problem, go: go, goBack: goBack, render: render,
    route: route, main: main, section: section, load: loadSection, openOverlay: openOverlay, showMessage: showMessage,
    postEvent: postEvent, course: course, icon: icon, plain: plain, skeleton: skeleton, ring: ring,
    celebrate: celebrate,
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
  var theme = {};
  try { theme = JSON.parse(params.tgWebAppThemeParams || "{}"); } catch (e) { /* no theme */ }
  try {
    var user = JSON.parse(new URLSearchParams(initData).get("user") || "{}");
    firstName = String(user.first_name || "").slice(0, 40);
    setLanguage(String(user.language_code || "").indexOf("fa") === 0 ? "fa" : "en");
  } catch (e) { setLanguage("en"); }

  var bridge = postEvent("web_app_ready", {});
  version = String(params.tgWebAppVersion || "0.0").split(".").map(function (part) { return parseInt(part, 10) || 0; });
  applyTheme(theme);
  postEvent("web_app_expand", {});
  postEvent("web_app_request_theme", {});
  postEvent("web_app_request_viewport", {});  // a working client answers both, which shows its events reach us

  if (!initData) {
    showMessage("app.open_in_telegram", false);
    return;
  }
  var asked = now();  // index.html shows a skeleton of Today meanwhile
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
