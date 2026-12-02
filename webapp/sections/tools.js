/* DarsAI Mini App, step 4: 🧑‍🏫 Ask the tutor, 🧮 Solve, 📈 Plot and the 🧰 toolbox. Loaded the first time one opens.
 *
 * Routes after #courses/math: tutor[/<topic>], solve, plot (math.js passes them here). The toolbox is a sheet over
 * any screen (app.js's 🧰 button calls sheet()); closing it changes nothing on the screen.
 *
 * The tutor's answers are untrusted text: every block is put on the page with textContent, never as HTML. The
 * server splits answers into prose and formula blocks (modules/app_tools.py). Plot's points come from the server
 * (this page never evaluates anything) and are drawn as an SVG. ES5 only.
 */
(function (app) {
  "use strict";

  var t = app.t, element = app.element, button = app.button, add = app.add, main = app.main, plain = app.plain;

  // A title with its icon (the tutor, Solve, Plot, the toolbox).
  function titled(name, label, className) {
    return add(element("div", className || "tool-title"), add(element("span", "head-icon"), app.icon(name)), element("h1", "", plain(label)));
  }
  var SVG = "http://www.w3.org/2000/svg";
  var words = null;     // GET /api/me/tools: Solve's and Plot's words and examples, the topics' names
  var chats = {};       // topic ("" = any math) → GET /api/me/tutor, plus what happened since
  var waiting = {};     // topic → a question is out
  var solving = { input: { value: "", phone: false, focus: false }, result: null, explain: null };
  var sheetSolving = { input: { value: "", phone: true, focus: false }, result: null, explain: null };
  var plotting = { fn: "", graph: null, error: null };
  var shown = "";

  function go(screen) { app.go("courses/math/" + screen); }
  function text(value, className) { return element("p", "text" + (className ? " " + className : ""), value); }

  function formula(value, className) {
    var box = element("div", "formula" + (className ? " " + className : ""), value);
    box.dir = "ltr";
    return box;
  }

  // GET what a screen needs, then draw it if the student is still there.
  function load(path, keep) {
    var asked = app.route();
    add(main, app.skeleton());
    app.change(path, null, function (json) {
      keep(json);
      if (app.route() === asked) app.render();
    });
  }

  function examples(list, use) {
    var box = element("div", "chips wrap");
    list.forEach(function (item) {
      var chip = button(item.label, "chip formula-chip", function () { use(item.text); });
      chip.dir = "ltr";
      add(box, chip);
    });
    return box;
  }

  // ---- the tutor's words: text only ----
  function blocks(list) {
    var box = element("div", "blocks");
    list.forEach(function (block) {
      if (block.ltr) return add(box, formula(block.text));
      var prose = element("p", "text", block.text);
      prose.dir = "auto";
      add(box, prose);
    });
    return box;
  }

  function dots() {
    var bubble = add(element("div", "bubble tutor typing"), element("span", ""), element("span", ""), element("span", ""));
    bubble.setAttribute("role", "status");
    bubble.setAttribute("aria-label", t("app.typing"));
    return bubble;
  }

  // A failed question: the chat's text, and under the daily limit the 💎 Premium picks (saved with source "limit").
  function noticeBox(notice) {
    var box = add(element("div", "notice wrong"), text(plain(notice.text)));
    if (notice.offer) {
      var picked = notice.picked || (notice.picked = {});
      add(box, text(notice.offer.text));
      var options = element("div", "options");
      notice.offer.choices.forEach(function (choice) {
        var on = !!picked[choice.id];
        add(options, button((on ? "✓ " : "") + choice.label, "option" + (on ? " on" : ""), function () {
          app.change("/api/me/premium", { choice: choice.id, picked: !on, source: "limit" }, function (json) {
            app.setData(json);
            picked[choice.id] = !on;
            app.haptic("success");
            app.toast(t("app.saved"));
            app.render();
          });
        }));
      });
      add(box, options);
    }
    return box;
  }

  // Ask the tutor (a question, a chip, or 🧑‍🏫 Explain). state gets "answer" (blocks), or "notice"; then redraw()
  // (the screen, or the toolbox sheet). One at a time: the server answers 409 to a second question while one is out.
  function askTutor(key, path, body, state, done, redraw) {
    if (waiting[key]) return;
    waiting[key] = true;
    redraw = redraw || app.render;
    var asked = app.route();
    redraw();
    function finish(failed) {
      waiting[key] = false;
      done(failed);
      if (app.route() === asked) redraw();
    }
    app.request(path, body).then(function (result) {
      if (result.status !== 200) {
        if (result.status === 409) app.toast(t("app.tutor_waiting"));
        else app.problem(result.status);
        return finish(true);
      }
      var json = result.json;
      if (json.status === "answer") {
        state.answer = json.message;
        if (json.left) state.left = json.left;
        app.haptic("success");
        return finish(false);
      }
      state.notice = json;
      app.haptic("error");
      finish(true);
    }).catch(function () {
      app.problem(0);
      finish(true);
    });
  }

  // ---- 🧑‍🏫 Ask the tutor ----
  function tutorScreen(topic, entering) {
    var chat = chats[topic];
    if (chat && app.tutorDraft) {  // search's "Didn't find it? Ask the tutor": its text in the field, not sent
      chat.draft = app.tutorDraft;
      app.tutorDraft = "";
    }
    if (!chat || (entering && !waiting[topic])) {
      return load("/api/me/tutor?topic=" + encodeURIComponent(topic), function (json) {
        chats[topic] = json;
        // A draft: what the student had typed, or the search text from "Didn't find it? Ask the tutor".
        json.draft = chat ? chat.draft : app.tutorDraft || "";
        app.tutorDraft = "";
      });
    }
    app.hideTabs();
    var head = add(element("div", "tutor-head"), titled("tutor", chat.title, "tutor-title"),
                   button("⋯", "secondary more", function () { chat.menu = !chat.menu; app.render(); }));
    head.lastChild.setAttribute("aria-label", t("app.more"));
    add(main, head, element("p", "hint", chat.where), chat.left ? element("span", "badge gold", chat.left) : null);
    if (chat.menu) add(main, clearMenu(chat));

    var list = element("div", "messages");
    if (!chat.messages.length) add(list, text(chat.intro, "hint"));
    chat.messages.forEach(function (message) {
      if (message.from === "student") {
        var mine = element("div", "bubble student", message.text);
        mine.dir = "auto";
        add(list, mine);
      } else {
        add(list, add(element("div", "bubble tutor"), blocks(message.blocks)));
      }
    });
    if (waiting[topic]) add(list, dots());
    add(main, list);
    if (chat.notice) add(main, noticeBox(chat.notice));
    var last = chat.messages[chat.messages.length - 1];
    if (!waiting[topic] && last && last.from === "tutor") {
      var chips = element("div", "chips wrap");
      chat.chips.forEach(function (chip) { add(chips, button(chip, "chip", function () { send(topic, chip); })); });
      add(main, chips);
    }
    add(main, composer(topic, chat));
    setTimeout(function () { window.scrollTo(0, document.body.scrollHeight); }, 0);
  }

  function composer(topic, chat) {
    var box = element("div", "composer");
    var field = element("textarea", "");
    field.rows = 2;
    field.maxLength = 1500;
    field.dir = "auto";
    field.value = chat.draft || "";
    field.setAttribute("placeholder", t("app.tutor_placeholder"));
    field.setAttribute("aria-label", t("app.tutor_placeholder"));
    field.addEventListener("input", function () { chat.draft = field.value; });
    var sendButton = add(button("", "send", function () { send(topic, field.value); }), app.icon("send"));
    sendButton.setAttribute("aria-label", t("app.send"));
    sendButton.disabled = !!waiting[topic];
    return add(box, field, sendButton);
  }

  function send(topic, question) {
    var chat = chats[topic];
    question = (question || "").replace(/^\s+|\s+$/g, "");
    if (!question || waiting[topic]) return;
    chat.messages.push({ from: "student", text: question });
    chat.notice = null;
    chat.draft = "";
    var state = {};
    askTutor(topic, "/api/me/tutor", { question: question, topic: topic }, state, function (failed) {
      if (failed) {
        chat.messages.pop();  // not answered: the question goes back in the field
        chat.draft = question;
        chat.notice = state.notice || null;
        return;
      }
      chat.messages.push(state.answer);
      if (state.left) chat.left = state.left;
    });
  }

  function clearMenu(chat) {
    var box = element("div", "card");
    if (!chat.confirm) {
      add(box, button(chat.clear.label, "wide secondary", function () { chat.confirm = true; app.render(); }));
      return box;
    }
    add(box, text(chat.clear.confirm), button(chat.clear.yes, "wide danger", function () {
      app.change("/api/me/tutor/clear", { confirm: true }, function (json) {
        chats = {};  // every topic's conversation is gone
        app.haptic("success");
        app.toast(json.text);
        app.render();
      });
    }), button(chat.clear.no, "wide secondary", function () { chat.menu = chat.confirm = false; app.render(); }));
    return box;
  }

  // ---- 🧮 Solve (its screen, and inside the toolbox) ----
  function solve(state, redraw) {
    var equation = state.input.value.replace(/^\s+|\s+$/g, "");
    if (!equation) return app.haptic("error");  // the field's label says what to type
    app.change("/api/me/solve", { equation: equation }, function (json) {
      state.result = json;
      state.explain = null;
      redraw();
    });
  }

  function solveResult(state, redraw) {
    var result = state.result, box = element("section", "card result");
    result.parts.forEach(function (part) { add(box, part.formula ? formula(part.formula) : text(part.text)); });
    var explain = state.explain;
    if (explain && explain.answer) add(box, add(element("div", "bubble tutor"), blocks(explain.answer.blocks)));
    else if (waiting.explain) add(box, dots());
    else if (result.explain) {
      add(box, add(button("", "wide secondary ico", function () {
        state.explain = {};
        askTutor("explain", "/api/me/solve/explain", { equation: result.equation }, state.explain, function (failed) {
          if (failed && !state.explain.notice) state.explain = null;  // e.g. no connection: Explain can be pressed again
        }, redraw);
      }), app.icon("tutor"), element("span", "", plain(words.explain))));
    }
    if (explain && explain.notice) add(box, noticeBox(explain.notice));
    return box;
  }

  function solveScreen() {
    app.hideTabs();
    var solveWords = words.solve;
    add(main, titled("solve", solveWords.title), text(plain(solveWords.intro), "hint"),
        examples(solveWords.examples, function (equation) {
          solving.input.value = equation;
          solve(solving, app.render);
        }));
    add(main, app.mathInput(solving.input, { label: t("app.equation"), equals: true,
                                             enter: function () { solve(solving, app.render); } }));
    if (solving.result) add(main, solveResult(solving, app.render));
    add(main, app.primary(t("app.solve"), function () { solve(solving, app.render); }));
  }

  // ---- 📈 Plot ----
  function draw(range) {
    var fn = plotting.fn.replace(/^\s+|\s+$/g, "");
    if (!fn) return app.haptic("error");
    var body = { "function": fn };
    if (range) {
      body.xmin = range[0];
      body.xmax = range[1];
    }
    app.change("/api/me/plot", body, function (json) {
      plotting.graph = json.status === "plot" ? json : null;
      plotting.error = json.status === "plot" ? null : json;
      app.render();
    });
  }

  // The axes' values: round steps of 1, 2 or 5 × 10ⁿ (about 4 to 6 of them), e.g. 0, 50, 100, 150.
  function ticks(low, high) {
    var rough = (high - low) / 4, power = Math.pow(10, Math.floor(Math.log(rough) / Math.LN10)), step = power;
    [1, 2, 5, 10].some(function (times) {
      step = times * power;
      return step >= rough;
    });
    var first = Math.ceil(low / step), values = [];
    for (var i = first; i * step <= high + step * 1e-9; i++) values.push(i * step);
    return { values: values, decimals: Math.max(0, -Math.floor(Math.log(step) / Math.LN10 + 1e-9)) };
  }

  function tickLabel(value, decimals) {
    var text = Number(value.toFixed(decimals)) === 0 ? "0" : value.toFixed(decimals);
    return app.digits(text).replace("-", "−");
  }

  function svg(name, attributes) {
    var node = document.createElementNS(SVG, name);
    Object.keys(attributes).forEach(function (key) { node.setAttribute(key, attributes[key]); });
    return node;
  }

  // The graph: grid lines with their values, the axes, and the curve, broken where the function isn't defined or
  // jumps (as the chat's image does).
  function graphBox(graph) {
    var width = 360, height = 250, left = 44, right = 10, top = 10, bottom = 26;
    var w = width - left - right, h = height - top - bottom;
    function px(x) { return left + (x - graph.xmin) / (graph.xmax - graph.xmin) * w; }
    function py(y) { return top + (graph.ymax - y) / (graph.ymax - graph.ymin) * h; }
    var picture = svg("svg", { viewBox: "0 0 " + width + " " + height, "class": "plot", role: "img", "aria-label": graph.function });
    var xTicks = ticks(graph.xmin, graph.xmax), yTicks = ticks(graph.ymin, graph.ymax);
    xTicks.values.forEach(function (x) {
      picture.appendChild(svg("line", { x1: px(x), y1: top, x2: px(x), y2: top + h, "class": "plot-grid" }));
      var label = svg("text", { x: px(x), y: height - 8, "text-anchor": "middle", "class": "plot-label" });
      label.textContent = tickLabel(x, xTicks.decimals);
      picture.appendChild(label);
    });
    yTicks.values.forEach(function (y) {
      picture.appendChild(svg("line", { x1: left, y1: py(y), x2: left + w, y2: py(y), "class": "plot-grid" }));
      var label = svg("text", { x: left - 4, y: py(y) + 4, "text-anchor": "end", "class": "plot-label" });
      label.textContent = tickLabel(y, yTicks.decimals);
      picture.appendChild(label);
    });
    if (graph.xmin <= 0 && graph.xmax >= 0) picture.appendChild(svg("line", { x1: px(0), y1: top, x2: px(0), y2: top + h, "class": "plot-axis" }));
    if (graph.ymin <= 0 && graph.ymax >= 0) picture.appendChild(svg("line", { x1: left, y1: py(0), x2: left + w, y2: py(0), "class": "plot-axis" }));
    var path = "", last = null, count = graph.ys.length;
    graph.ys.forEach(function (y, index) {
      if (y === null) {
        last = null;
        return;
      }
      var point = [px(graph.xmin + (graph.xmax - graph.xmin) * index / (count - 1)), py(y)];
      path += (last && Math.abs(point[1] - last[1]) < h ? " L" : " M") + point[0].toFixed(1) + " " + point[1].toFixed(1);
      last = point;
    });
    picture.appendChild(svg("path", { d: path, "class": "plot-curve" }));
    var box = add(element("div", "plot-box"), formula(graph.function), picture);
    box.dir = "ltr";
    return box;
  }

  function rangeControls(graph) {
    var low = graph.xmin, high = graph.xmax, span = high - low, middle = (low + high) / 2;
    function move(newLow, newHigh) {
      if (newHigh - newLow > 10000 || newHigh - newLow < 1e-6) return;
      draw([Number(newLow.toPrecision(6)), Number(newHigh.toPrecision(6))]);
    }
    function field(value, label) {
      var input = element("input", "range-field");
      input.type = "text";  // the phone's normal keyboard: its number keyboards may have no minus sign
      input.dir = "ltr";
      input.value = app.digits(String(Number(value.toPrecision(6))));
      input.setAttribute("aria-label", label);
      return input;
    }
    var from = field(low, t("app.range_from")), to = field(high, t("app.range_to"));
    // Either digit style, "." or "٫", "-" or "−".
    function number(text) {
      return Number(text.replace(/[۰-۹]/g, function (d) { return "۰۱۲۳۴۵۶۷۸۹".indexOf(d); }).replace("٫", ".").replace("−", "-"));
    }
    function apply() {
      var a = number(from.value), b = number(to.value);
      if (isFinite(a) && isFinite(b) && b > a) move(a, b);
      else app.toast(t("app.failed"));
    }
    [from, to].forEach(function (input) {
      input.addEventListener("change", apply);
      input.addEventListener("keydown", function (event) { if (event.keyCode === 13) apply(); });
    });
    var row = add(element("div", "range"), element("span", "hint", t("app.range_from")), from, element("span", "hint", t("app.range_to")), to);
    row.dir = "ltr";
    var buttons = element("div", "actions");
    [["−", "app.zoom_out", function () { move(middle - span, middle + span); }],
     ["+", "app.zoom_in", function () { move(middle - span / 4, middle + span / 4); }],
     ["←", "app.move_left", function () { move(low - span / 4, high - span / 4); }],
     ["→", "app.move_right", function () { move(low + span / 4, high + span / 4); }]].forEach(function (item) {
      var node = button(item[0], "secondary", item[2]);
      node.setAttribute("aria-label", t(item[1]));
      add(buttons, node);
    });
    buttons.dir = "ltr";
    return add(element("div", ""), row, buttons);
  }

  function plotScreen() {
    app.hideTabs();
    var plotWords = words.plot;
    add(main, titled("plot", plotWords.title), text(plain(plotWords.intro), "hint"),
        examples(plotWords.examples, function (fn) {
          plotting.fn = fn;
          draw(null);
        }));
    var input = element("input", "answer");
    input.type = "text";
    input.dir = "ltr";
    input.value = plotting.fn;
    input.maxLength = 200;
    input.setAttribute("autocomplete", "off");
    input.setAttribute("autocapitalize", "off");
    input.setAttribute("aria-label", t("app.function"));
    input.addEventListener("input", function () { plotting.fn = input.value; });
    input.addEventListener("keydown", function (event) { if (event.keyCode === 13) draw(null); });
    add(main, add(element("div", "answer-box"), element("div", "strong", t("app.function")), input));
    if (plotting.error) {
      var problem = add(element("div", "notice wrong"), text(plotting.error.text));
      plotting.error.examples.forEach(function (item) { add(problem, formula(item.label)); });
      add(main, problem);
    }
    if (plotting.graph) add(main, graphBox(plotting.graph), rangeControls(plotting.graph));
    add(main, app.primary(t("app.draw"), function () { draw(null); }));
  }

  // ---- 🧰 the toolbox: a sheet over the screen ----
  function sheet(topic) {
    if (!words) {
      return app.change("/api/me/tools", null, function (json) {
        words = json;
        sheet(topic);
      });
    }
    var backdrop = element("div", "sheet-backdrop");
    var panel = element("section", "sheet");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", t("app.tools"));
    add(backdrop, panel);
    document.body.appendChild(backdrop);
    var close = app.openOverlay(function () { document.body.removeChild(backdrop); });
    backdrop.addEventListener("click", function (event) { if (event.target === backdrop) close(); });

    function leave(screen) {
      close();
      go(screen);
    }

    function fill() {
      panel.textContent = "";
      var head = add(element("div", "tutor-head"), titled("toolbox", t("app.tools"), "tutor-title"), button("✕", "secondary more", close));
      head.lastChild.setAttribute("aria-label", t("app.close"));
      add(panel, head, element("p", "hint", t("app.toolbox_hint")));
      var about = topic && words.topics[topic] ? t("app.tutor_about", { topic: words.topics[topic] }) : "";
      add(panel, add(button("", "card", function () { leave("tutor" + (topic ? "/" + topic : "")); }),
                     add(element("div", "ico strong"), app.icon("tutor"), element("span", "", plain(words.tutor))),
                     about ? element("div", "hint", about) : null));
      var solveBox = add(element("section", "card"), add(element("div", "ico strong"), app.icon("solve"), element("span", "", plain(words.solve.title))));
      var field = element("input", "answer");
      field.type = "text";
      field.dir = "ltr";
      field.value = sheetSolving.input.value;
      field.setAttribute("placeholder", words.solve.examples[1].label);
      field.setAttribute("aria-label", t("app.equation"));
      field.addEventListener("input", function () { sheetSolving.input.value = field.value; });
      field.addEventListener("keydown", function (event) { if (event.keyCode === 13) solve(sheetSolving, fill); });
      add(solveBox, field, button(t("app.solve"), "wide", function () { solve(sheetSolving, fill); }));
      if (sheetSolving.result) add(solveBox, solveResult(sheetSolving, fill));
      add(panel, solveBox);
      add(panel, add(button("", "card", function () { leave("plot"); }),
                     add(element("div", "ico strong"), app.icon("plot"), element("span", "", plain(words.plot.title)))));
    }

    fill();
  }

  // ---- the screen for the route ----
  function render(parts) {
    var screen = parts[0], topic = parts[1] || "";
    var here = app.route(), entering = here !== shown;
    shown = here;
    if (!words || words.lang !== app.lang()) {
      chats = {};
      return load("/api/me/tools", function (json) { words = json; });
    }
    if (screen === "tutor") tutorScreen(topic, entering);
    else if (screen === "solve") solveScreen();
    else plotScreen();
  }

  app.register("tools", { render: render, sheet: sheet });
})(window.DarsAI);
