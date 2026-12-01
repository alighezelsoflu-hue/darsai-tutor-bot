/* DarsAI Mini App, step 3: 📐 the Math room, 📘 Learn and ✍️ Practice. Loaded the first time Math opens.
 *
 * Routes after #courses/math: (none) the room, level, learn, learn/<topic>, practice, practice/<topic>.
 * Everything comes as finished text from /api/me/math… (modules/app_math.py). The server judges every answer:
 * this page never has the answer or the steps before the question is over. The keypad writes the answer (Persian
 * digits for Persian students; the server reads both), and Telegram's main button checks it. ES5 only.
 */
(function (app) {
  "use strict";

  var t = app.t, element = app.element, button = app.button, add = app.add, main = app.main;
  var room = null;      // GET /api/me/math (also the Learn and Practice lists)
  var lessons = {};     // "<lang>:<topic>" → GET /api/me/math/lesson/<topic>
  var practice = null;  // {topic, question} or {topic, result}
  var answer = "";      // what the student has typed
  var phoneKeyboard = false, focusInput = false;
  var shown = "";       // the route drawn last: a new route asks the server again

  function labels() { return app.data().labels; }
  function persian() { return app.lang() === "fa"; }
  function go(screen) { app.go("courses/math" + (screen ? "/" + screen : "")); }

  // ---- drawing ----
  function text(value, className) { return element("p", "text" + (className ? " " + className : ""), value); }

  // A formula in its own left-to-right box, so a minus sign before a Persian digit stays in its place.
  function formula(value, className) {
    var box = element("div", "formula" + (className ? " " + className : ""), value);
    box.dir = "ltr";
    return box;
  }

  function steps(list) {
    var box = element("ol", "steps");
    list.forEach(function (step) { add(box, add(element("li", ""), element("div", "", step.text), formula(step.formula))); });
    return box;
  }

  function topicList(kind) {
    var list = element("div", "");
    room.topics.forEach(function (topic) {
      var row = button("", "card", function () { go(kind + "/" + topic.id); });
      add(row, element("div", "strong", topic.name));
      if (kind === "practice") add(row, app.bar(topic.percent), element("div", "hint", topic.detail));
      add(list, row);
    });
    return list;
  }

  // ---- talking to the server ----
  function loading() { add(main, element("p", "status", t("app.loading"))); }

  // GET what a screen needs, then draw it if the student is still there.
  function load(path, keep) {
    var asked = app.route();
    loading();
    app.change(path, null, function (json) {
      keep(json);
      if (app.route() === asked) app.render();
    });
  }

  // A practice request: the answer is a question (new, or with a notice) or a result.
  function send(path, body, showLoading) {
    var asked = app.route();
    if (showLoading) loading();
    app.change(path, body, function (json) {
      took(json);
      if (app.route() === asked) app.render();
    }, over);
  }

  function took(json) {
    if (json.question) {
      var question = json.question;
      if (!practice || !practice.question || practice.question.id !== question.id) answer = "";
      practice = { topic: question.topic, question: question };
      if (json.status === "retry") app.haptic("error");
      else if (json.status === "unreadable") app.haptic("warning");
    } else if (json.result) {
      practice = { topic: json.result.question.topic, result: json.result };
      answer = "";
      room = null;       // mastery changed
      app.markStale();   // so did today's goal, ▶️ Continue and 📊 Progress
      app.haptic(json.result.right ? "success" : "error");
    }
  }

  // 409: the question was finished or replaced meanwhile (in the chat, or by another tap).
  function over(status) {
    if (status !== 409) return false;
    app.toast(labels().question_over);
    practice = null;
    shown = "";
    app.render();
    return true;
  }

  // ---- 📐 the room ----
  function roomScreen() {
    add(main, add(element("div", "room-head"), element("h1", "", room.title),
                  button(room.level.label + " ▾", "chip", function () { go("level"); })));
    var next = room.suggested;
    add(main, add(element("section", "card suggest"), element("div", "hint", next.title),
                  add(element("div", "badges"), element("span", "strong", next.name), element("span", "badge", next.difficulty)),
                  button(next.button, "", function () { go("practice/" + next.topic); })));
    var tiles = element("div", "tiles");
    room.tiles.forEach(function (tile) {
      add(tiles, add(button("", "tile" + (tile.soon ? " soon" : ""), function () { openTile(tile); }),
                     element("span", "strong", tile.label), element("span", "hint", tile.note)));
    });
    add(main, tiles, element("h2", "", room.topics_title), topicList("practice"));
  }

  function openTile(tile) {
    if (tile.id === "learn" || tile.id === "practice") go(tile.id);
    else if (tile.id === "konkur") app.go("konkur");
    else app.handoff(tile.id);  // 🧑‍🏫 🧮 📈 open in the chat until step 4
  }

  function levelScreen() {
    add(main, text(room.levels_title, "strong"));
    var box = element("div", "options");
    room.levels.forEach(function (level) {
      var on = level.id === room.level.id;
      add(box, button((on ? "✓ " : "") + level.label, "option" + (on ? " on" : ""), function () {
        if (on) return app.goBack();
        app.change("/api/me/settings", { name: "level", value: level.id }, function (json) {
          app.setData(json);
          room = null;
          app.haptic("success");
          app.toast(t("app.saved"));
          app.goBack();
        });
      }));
    });
    add(main, box);
  }

  // ---- 📘 Learn ----
  function lessonScreen(topic) {
    var key = app.lang() + ":" + topic, lesson = lessons[key];
    if (!lesson) return load("/api/me/math/lesson/" + topic, function (json) { lessons[key] = json; });
    app.hideTabs();
    add(main, element("h1", "", lesson.title));
    lesson.blocks.forEach(function (block) {
      add(main, text(block.text), block.formula ? formula(block.formula) : null);
    });
    var example = lesson.example, box = add(element("section", "card"), element("div", "strong", example.title), text(example.prompt));
    example.formula.forEach(function (line) { add(box, formula(line, "big")); });
    add(main, add(box, element("div", "strong", example.solution_title), steps(example.steps)));
    add(main, button(lesson.tutor, "wide secondary", function () { app.handoff("tutor", topic); }),
        element("p", "hint", lesson.tutor_note),
        app.primary(lesson.practice, function () { go("practice/" + topic); }));
  }

  // ---- ✍️ Practice ----
  function practiceScreen(topic, entering) {
    if (entering || !practice || practice.topic !== topic) {
      practice = null;
      return send("/api/me/math/practice/open", { topic: topic }, true);
    }
    app.hideTabs();
    if (practice.result) resultScreen(practice.result);
    else questionScreen(practice.question);
  }

  function newQuestion(topic, mode) {
    send("/api/me/math/practice/new", { topic: topic, mode: mode });
  }

  function badges(question) {
    return add(element("div", "badges"), element("span", "badge", question.difficulty),
               question.tries ? element("span", "badge", question.tries) : null);
  }

  function questionCard(question) {
    var card = add(element("section", "card"), text(question.prompt, "strong"));
    question.formula.forEach(function (line) { add(card, formula(line, "big")); });
    return card;
  }

  function otherDifficulty(question) {
    var row = element("div", "actions");
    if (question.easier) add(row, button(labels().easier, "secondary", function () { newQuestion(question.topic, question.easier); }));
    if (question.harder) add(row, button(labels().harder, "secondary", function () { newQuestion(question.topic, question.harder); }));
    return row;
  }

  function questionScreen(question) {
    add(main, element("p", "hint", question.where), badges(question));
    var card = questionCard(question);
    if (question.two_answers) add(card, element("p", "hint", question.two_answers.text), formula(question.two_answers.example));
    add(main, card);
    if (question.hints.length) {
      var hints = element("ol", "hints");
      question.hints.forEach(function (hint) { add(hints, element("li", "", hint)); });
      add(main, hints);
    }
    var row = otherDifficulty(question);
    if (question.hints_left) {
      var hint = button(t("app.hint"), "secondary", function () { send("/api/me/math/practice/hint", { id: question.id }); });
      row.insertBefore(hint, row.firstChild);
    }
    add(main, row, answerField(question));
    var notice = question.notice;
    if (notice) add(main, add(element("div", "notice " + notice.kind), element("div", "", notice.text), notice.formula ? formula(notice.formula) : null));
    if (!phoneKeyboard) add(main, keypad());
    add(main, button(labels().show_solution, "link solution", function () {
      send("/api/me/math/practice/solution", { id: question.id });
    }), app.primary(t("app.check"), function () { check(question); }));
  }

  function check(question) {
    if (!answer.replace(/\s/g, "")) {
      app.haptic("error");
      app.toast(labels().type_answer);
      return;
    }
    send("/api/me/math/practice/answer", { id: question.id, answer: answer });
  }

  // ---- the answer field and the keypad ----
  var display = null;
  var SUPERSCRIPT = "⁰¹²³⁴⁵⁶⁷⁸⁹", PERSIAN = "۰۱۲۳۴۵۶۷۸۹";

  // x^3 shows as x³ (the answer itself keeps "^").
  function pretty(value) {
    return value.replace(/\^([0-9۰-۹]+)/g, function (all, power) {
      return power.replace(/[0-9۰-۹]/g, function (d) {
        var at = PERSIAN.indexOf(d);
        return SUPERSCRIPT.charAt(at >= 0 ? at : Number(d));
      });
    });
  }

  function answerField(question) {
    var box = add(element("div", "answer-box"), element("div", "strong", t("app.answer")));
    if (!phoneKeyboard) {
      display = element("div", "answer", pretty(answer));
      display.dir = "ltr";
      display.setAttribute("role", "status");
      return add(box, display);
    }
    var input = element("input", "answer");
    input.type = "text";
    input.dir = "ltr";
    input.value = answer;
    input.maxLength = 200;
    input.setAttribute("autocomplete", "off");
    input.setAttribute("autocapitalize", "off");
    input.setAttribute("aria-label", t("app.answer"));
    input.addEventListener("input", function () { answer = input.value; });
    input.addEventListener("keydown", function (event) {
      if (event.keyCode === 13) {
        event.preventDefault();
        check(question);
      }
    });
    if (focusInput) {
      focusInput = false;
      setTimeout(function () { input.focus(); }, 0);
    }
    return add(box, input, button(t("app.keypad"), "link", function () {
      phoneKeyboard = false;
      app.render();
    }));
  }

  // The keys, left to right in both languages. "kb": the phone's keyboard; "del": delete the last character.
  var KEYS = ["7", "8", "9", "(", ")", "4", "5", "6", "x", "²", "1", "2", "3", "+", "−", "0", ".", ",", "/", "^",
              "√", "kb", "del"];

  function keyText(key) {
    if (/[0-9]/.test(key)) return persian() ? PERSIAN.charAt(Number(key)) : key;
    // "." in both languages: the Persian decimal mark ٫ looks like the "/" key next to it.
    if (key === ",") return persian() ? "، " : ", ";
    return key;
  }

  function press(key) {
    if (key === "del") answer = answer.replace(/\s+$/, "").slice(0, -1);
    else if (key === "kb") {
      phoneKeyboard = true;
      focusInput = true;
      return app.render();
    } else if (answer.length < 100) answer += keyText(key);
    if (display) display.textContent = pretty(answer);
  }

  function keypad() {
    var pad = element("div", "keypad");
    pad.dir = "ltr";
    KEYS.forEach(function (key) {
      var label = key === "kb" ? "⌨️" : key === "del" ? "⌫" : keyText(key).replace(/\s/g, "");
      var node = button(label, "key" + (/[0-9.]/.test(key) ? "" : " op") + (key === "kb" || key === "del" ? " two" : ""),
                        function () { press(key); });
      if (key === "kb") node.setAttribute("aria-label", t("app.keyboard"));
      if (key === "del") node.setAttribute("aria-label", t("app.erase"));
      add(pad, node);
    });
    return pad;
  }

  // ---- the result ----
  function resultScreen(result) {
    var question = result.question;
    add(main, element("p", "hint", question.where),
        element("div", "headline " + (result.right ? "right" : "wrong"), result.headline),
        questionCard(question), element("h2", "", result.solution_title), steps(result.steps));
    add(main, add(element("section", "card"), element("div", "", result.mastery.text), app.bar(result.mastery.percent),
                  result.next ? element("p", "hint", result.next) : null));
    add(main, add(element("section", "card"), element("div", "", result.goal.text), app.bar(result.goal.done, result.goal.target)));
    add(main, otherDifficulty(question), button(labels().topics, "wide secondary", function () { go("practice"); }),
        app.primary(labels().next, function () { newQuestion(question.topic, question.mode); }));
  }

  // ---- the screen for the route ----
  function render(parts) {
    var screen = parts[0] || "", topic = parts[1] || "";
    var here = app.route(), entering = here !== shown;
    shown = here;
    if (screen === "practice" && topic) return practiceScreen(topic, entering);
    if (screen === "learn" && topic) return lessonScreen(topic);
    if (room && (room.lang !== app.lang() || (entering && !screen))) room = null;  // the room shows what is saved now
    if (!room) return load("/api/me/math", function (json) { room = json; });
    if (screen === "level") levelScreen();
    else if (screen === "learn") add(main, text(room.learn_title, "strong"), topicList("learn"));
    else if (screen === "practice") add(main, text(room.practice_title, "strong"), topicList("practice"));
    else roomScreen();
  }

  app.register("math", { render: render });
})(window.DarsAI);
