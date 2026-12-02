/* DarsAI Mini App, step 3: 📘 Learn and ✍️ Practice, and the math field. Loaded the first time Math opens.
 *
 * Routes after #courses/math: learn/<topic>, practice/<topic>. The room, chapters, topics and search (step 5) are
 * sections/book.js; the tools are sections/tools.js (this section passes their routes on).
 * Everything comes as finished text from /api/me/math… (modules/app_math.py). The server judges every answer:
 * this page never has the answer or the steps before the question is over. The keypad writes the answer (Persian
 * digits for Persian students; the server reads both), and Telegram's main button checks it. ES5 only.
 */
(function (app) {
  "use strict";

  var t = app.t, element = app.element, button = app.button, add = app.add, main = app.main, plain = app.plain;
  var lessons = {};     // "<lang>:<topic>" → GET /api/me/math/lesson/<topic>
  var practice = null;  // {topic, question} or {topic, result}
  var answer = { value: "", phone: false, focus: false };  // what the student has typed (app.mathInput)
  var shown = "";       // the route drawn last: a new route asks the server again
  var TOOLS = { tutor: true, solve: true, plot: true };  // sections/tools.js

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

  // A figure (sections/figures.js, loaded the first time one shows): drawn when the drawer is there.
  var figures = [];
  function figure(spec) {
    var box = element("div", "figure");
    figures.push([box, spec]);
    drawFigures();
    return box;
  }

  function drawFigures() {
    if (!app.drawFigure) return app.load("figures", function (ok) { if (ok) drawFigures(); });
    while (figures.length) {
      var item = figures.shift();
      item[0].appendChild(app.drawFigure(item[1]));
    }
  }

  // A multiple-choice option: its label, then its formula, text or graph.
  function optionContent(option) {
    return option.formula ? formula(option.formula) : option.figure ? figure(option.figure) : element("span", "", option.text);
  }

  function steps(list) {
    var box = element("ol", "steps");
    list.forEach(function (step, index) {
      add(box, add(element("li", ""), element("span", "n", app.digits(index + 1)),
                   add(element("div", "grow"), element("div", "", step.text), formula(step.formula))));
    });
    return box;
  }

  // ---- talking to the server ----
  function loading() { add(main, app.skeleton()); }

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
      if (!practice || !practice.question || practice.question.id !== question.id) answer.value = "";
      practice = { topic: question.topic, question: question };
      if (json.status === "retry") app.haptic("error");
      else if (json.status === "unreadable") app.haptic("warning");
    } else if (json.result) {
      practice = { topic: json.result.question.topic, result: json.result };
      answer.value = "";
      app.markStale();   // today's goal, ▶️ Continue and 📊 Progress changed (the room reloads by itself)
      if (json.result.right) app.celebrate(json.result.goal.reached);  // stars and the success haptic
      else app.haptic("error");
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

  // ---- 📘 Learn ----
  function lessonScreen(topic) {
    var key = app.lang() + ":" + topic, lesson = lessons[key];
    if (!lesson) return load("/api/me/math/lesson/" + topic, function (json) { lessons[key] = json; });
    app.hideTabs();
    add(main, element("h1", "", plain(lesson.title)));
    lesson.blocks.forEach(function (block) {
      add(main, text(block.text), block.formula ? formula(block.formula) : null, block.figure ? figure(block.figure) : null);
    });
    (lesson.examples || [lesson.example]).forEach(function (example) {
      var box = add(element("section", "card"), element("div", "strong", plain(example.title)), text(example.prompt));
      example.formula.forEach(function (line) { add(box, formula(line, "big")); });
      if (example.figure) add(box, figure(example.figure));
      add(main, add(box, element("div", "strong", plain(example.solution_title)), steps(example.steps)));
    });
    add(main, add(button("", "wide secondary ico", function () { go("tutor/" + topic); }), app.icon("tutor"), element("span", "", plain(lesson.tutor))),
        app.primary(plain(lesson.practice), function () { go("practice/" + topic); }));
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
    return add(element("div", "badges"), element("span", "badge dif-" + question.difficulty_id, plain(question.difficulty)),
               question.tries ? element("span", "badge", question.tries) : null);
  }

  function questionCard(question) {
    var card = add(element("section", "card"), text(question.prompt, "strong"));
    question.formula.forEach(function (line) { add(card, formula(line, "big")); });
    if (question.figure) add(card, figure(question.figure));
    return card;
  }

  // A multiple-choice question: four options; a tap answers (one try).
  function options(question) {
    var box = add(element("div", "options-list" + (question.options[0].figure ? " graphs" : "")), element("p", "strong", plain(question.pick)));
    question.options.forEach(function (option) {
      add(box, add(button("", "card option-card", function () {
        send("/api/me/math/practice/answer", { id: question.id, answer: String(option.index) });
      }), element("span", "option-label", option.label), add(element("span", "grow"), optionContent(option))));
    });
    return box;
  }

  function otherDifficulty(question) {
    var row = element("div", "actions");
    if (question.easier) add(row, button(plain(labels().easier), "secondary", function () { newQuestion(question.topic, question.easier); }));
    if (question.harder) add(row, button(plain(labels().harder), "secondary", function () { newQuestion(question.topic, question.harder); }));
    return row;
  }

  function questionScreen(question) {
    add(main, element("p", "hint", question.where), badges(question));
    var card = questionCard(question);
    if (question.two_answers) add(card, element("p", "hint", question.two_answers.text), formula(question.two_answers.example));
    add(main, card);
    if (question.hints.length) {
      var hints = element("ol", "hints");
      question.hints.forEach(function (hint) { add(hints, add(element("li", ""), app.icon("hint"), element("span", "", hint))); });
      add(main, hints);
    }
    var row = otherDifficulty(question);
    if (question.hints_left) {
      var hint = add(button("", "secondary ico", function () { send("/api/me/math/practice/hint", { id: question.id }); }),
                     app.icon("hint"), element("span", "", plain(t("app.hint"))));
      row.insertBefore(hint, row.firstChild);
    }
    add(main, row);
    var notice = question.notice;
    if (notice) add(main, add(element("div", "notice " + notice.kind), element("div", "", plain(notice.text)), notice.formula ? formula(notice.formula) : null));
    var solution = add(element("div", "solution-row"), add(button("", "link solution", function () {
      send("/api/me/math/practice/solution", { id: question.id });
    }), app.icon("hint"), element("span", "", plain(labels().show_solution))));
    if (question.kind === "choice") return add(main, options(question), solution);
    if (question.format) add(main, add(element("div", "format"), element("span", "hint", question.format.text), formula(question.format.example)));
    add(main, app.mathInput(answer, { label: t("app.answer"), keys: question.keys, enter: function () { check(question); } }));
    add(main, solution, app.primary(t("app.check"), function () { check(question); }));
  }

  function check(question) {
    if (!answer.value.replace(/\s/g, "")) {
      app.haptic("error");
      app.toast(labels().type_answer);
      return;
    }
    send("/api/me/math/practice/answer", { id: question.id, answer: answer.value });
  }

  // ---- the result ----
  // The question in a navy header; a big card with the headline and the mastery change (the gain in gold); the
  // goal and the streak; the numbered steps; Easier, Harder and Topics above Next.
  function resultScreen(result) {
    var question = result.question, mastery = result.mastery, gain = mastery.percent - mastery.before;
    var head = add(element("section", "navy-head"), element("div", "on-navy", question.where));
    add(head, add(element("div", "hero-row"), formula(question.formula.join("   ")),
                  element("span", "badge gold", plain(question.difficulty))));
    var bar = main.querySelector(".topbar");  // ‹ Back and 🧰 on the navy too
    if (bar) head.insertBefore(bar, head.firstChild);
    add(main, head);
    var bar = element("div", "bar"), base = element("div", "fill"), extra = element("div", "fill gain");
    base.style.width = Math.min(mastery.before, mastery.percent) + "%";
    extra.style.width = Math.max(0, gain) + "%";
    add(bar, base, extra);
    add(main, add(element("section", "card result"),
                  add(element("div", "result-head"), add(element("span", "star" + (result.right ? "" : " missed")), app.icon(result.right ? "star" : "hint")),
                      add(element("div", "grow"), element("div", "headline", plain(result.headline)),
                          result.next ? element("div", "hint", plain(result.next)) : null)),
                  add(element("div", "mastery-row"), element("span", "grow strong", mastery.topic),
                      element("span", "hint", t("app.mastery_range", { before: app.digits(mastery.before), after: app.digits(mastery.percent) })),
                      gain > 0 ? element("span", "gain-badge", t("app.gain", { gain: app.digits(gain) })) : null),
                  bar));
    var goal = result.goal, days = result.streak;
    add(main, add(element("div", "minis"),
                  add(element("div", "card mini"), app.ring(goal.done, goal.target, 42, 6),
                      add(element("div", ""), element("div", "hint", t("app.goal_title")),
                          element("div", "strong", t("app.goal_count", { done: app.digits(goal.done), target: app.digits(goal.target) })))),
                  add(element("div", "card mini"), app.icon("fire"),
                      add(element("div", ""), element("div", "hint", t(days === 1 ? "app.day_in_row" : "app.days_in_row")),
                          element("div", "strong", t(days === 1 ? "app.streak_short_one" : "app.streak_short", { days: app.digits(days) }))))));
    if (result.choice) add(main, choiceResult(result.choice));
    add(main, add(element("section", "card"), element("h2", "", plain(result.solution_title)), steps(result.steps)));
    var row = otherDifficulty(question);
    add(row, button(plain(labels().topics), "secondary", function () { go("topic/" + question.topic); }));
    add(main, row, app.primary(plain(labels().next), function () { newQuestion(question.topic, question.mode); }));
  }

  // A multiple-choice result: the right option marked, the picked one if it was wrong, and why.
  function choiceResult(choice) {
    var box = add(element("section", "card"), element("div", "strong", plain(choice.text)), choice.why ? element("p", "hint", plain(choice.why)) : null);
    choice.options.forEach(function (option) {
      var mark = option.index === choice.right ? " right" : option.index === choice.picked ? " wrong" : "";
      add(box, add(element("div", "option-card done" + mark), element("span", "option-label", option.label),
                   add(element("span", "grow"), optionContent(option))));
    });
    return box;
  }

  // ---- a math field: the keypad, or the phone's keyboard (⌨️). Practice's answer, and Solve's equation
  // (sections/tools.js: Solve always opens through this section) ----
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
    if (/[0-9]/.test(key)) return app.lang() === "fa" ? PERSIAN.charAt(Number(key)) : key;
    if (key === ",") return app.lang() === "fa" ? "، " : ", ";
    if (key === "=" || key === "∪" || /[≤≥<>]/.test(key)) return " " + key + " ";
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
      return add(box, display, keypad(state, display, options.equals, options.keys));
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
      app.render();
    }));
  }

  // The kind's extra keys (intervals, sets, angles: the server names them) in a row of their own above the usual ones,
  // so the digits stay where they always are.
  function keypad(state, display, equals, extra) {
    if (extra && extra.length) return add(element("div", ""), keys(state, display, false, extra, "keypad extra"), keys(state, display, equals, KEYS, "keypad"));
    return keys(state, display, equals, KEYS, "keypad");
  }

  function keys(state, display, equals, list, className) {
    var pad = element("div", className);
    pad.dir = "ltr";
    list.forEach(function (key) {
      if (equals && key === ",") key = "=";
      var label = key === "kb" ? "⌨️" : key === "del" ? "⌫" : keyText(key).replace(/\s/g, "");
      var node = button(label, "key" + (/[0-9.]/.test(key) ? "" : " op") + (key === "kb" || key === "del" ? " two" : ""), function () {
        if (key === "kb") {
          state.phone = true;
          state.focus = true;
          return app.render();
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

  // ---- the screen for the route ----
  function render(parts) {
    var screen = parts[0] || "", topic = parts[1] || "";
    if (TOOLS[screen]) return app.section("tools", parts);
    // The room, a book, a chapter, a topic, search; and the old lists (#…/learn, #…/practice, #…/level).
    if (!topic || screen === "topic" || screen === "chapter" || screen === "book") return app.section("book", parts);
    var here = app.route(), entering = here !== shown;
    shown = here;
    if (screen === "practice") return practiceScreen(topic, entering);
    lessonScreen(topic);
  }

  app.mathInput = mathInput;  // for Solve (sections/tools.js)
  app.register("math", { render: render });
})(window.DarsAI);
