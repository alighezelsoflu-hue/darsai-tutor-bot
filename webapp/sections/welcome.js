/* DarsAI Mini App: the welcome for a new student (no setup_done): the language, the grade and the first course, one
 * screen each (#welcome, #welcome/level, #welcome/course), then 🏠 Today. Loaded only for new students. Each answer
 * is saved as it is given, with the chat's own storage, so a student set up here isn't asked again in the chat, and
 * one set up in the chat never sees this. A student set up before grades (grade_needed) gets one screen,
 * #welcome/grade: their exact grade, asked once (the chat asks too; either answer ends it). ES5 only.
 */
(function (app) {
  "use strict";

  var t = app.t, element = app.element, button = app.button, add = app.add, main = app.main, plain = app.plain;
  var STEPS = { "": 1, level: 2, course: 3 };

  function data() { return app.data(); }

  // The navy header with the step's question, and the three steps as dots.
  function head(step, question, hint) {
    var dots = element("div", "steps-dots");
    for (var i = 1; i <= 3; i++) add(dots, element("i", i <= step ? "on" : ""));
    var box = add(element("section", "welcome-head"), add(element("span", "dot c-math"), app.icon("math")),
                  element("h1", "", t("app.welcome_title")), element("div", "on-navy", t("app.welcome_tagline")),
                  add(element("div", "hero-row"), element("span", "on-navy", t("app.welcome_step", { n: app.digits(step) })), dots));
    var bar = main.querySelector(".topbar");  // ‹ Back (steps 2 and 3) on the navy too
    if (bar) box.insertBefore(bar, box.firstChild);
    add(main, box, element("h2", "", question), hint ? element("p", "hint", hint) : null);
  }

  function save(path, body, next) {
    app.change(path, body, function (json) {
      app.setData(json);
      app.haptic("select");
      next(json);
    });
  }

  function language() {
    head(1, t("app.welcome_language"));
    var me = data().profile;
    me.languages.forEach(function (item) {
      add(main, button(item.label, "card choice" + (item.id === data().lang ? " on" : ""), function () {
        save("/api/me/settings", { name: "language", value: item.id }, function () { app.go("welcome/level"); });
      }));
    });
  }

  // The nine grade choices (the stream for 11th and 12th), two to a row.
  function grades(next) {
    var box = element("div", "grades");
    data().profile.levels.forEach(function (item) {
      add(box, button(item.label, "card choice", function () {
        save("/api/me/settings", { name: "grade", value: item.id }, next);
      }));
    });
    add(main, box);
  }

  function level() {
    head(2, t("app.welcome_level"), t("app.welcome_level_hint"));
    grades(function () { app.go("welcome/course"); });
  }

  // Set up before grades: their exact grade, once, then 🏠 Today. Nothing to go back to.
  function grade() {
    var bar = main.querySelector(".topbar");
    if (bar) main.removeChild(bar);
    var box = add(element("section", "welcome-head"), add(element("span", "dot c-math"), app.icon("math")),
                  element("h1", "", t("app.grade_title")), element("div", "on-navy", t("app.grade_hint")));
    add(main, box);
    grades(function () { window.location.replace("#today"); });
  }

  function course() {
    head(3, t("app.welcome_course"), t("app.welcome_course_hint"));
    var tiles = element("div", "tiles3"), exam = null;
    function pick(item) {
      save("/api/me/setup", { course: item.id }, function () {
        if (!item.live) app.toast(data().labels.soon_saved);
        app.celebrate(false);
        window.location.replace("#today");
      });
    }
    data().courses.forEach(function (item) {
      if (item.kind === "exam") return (exam = item);
      add(tiles, add(button("", "course" + (item.live ? " live" : ""), function () { pick(item); }),
                     add(element("span", "dot c-" + item.id), app.icon(item.id)), element("span", "", plain(item.label)),
                     item.live ? null : element("span", "hint", plain(t("app.soon")))));
    });
    add(main, tiles);
    if (exam) {
      add(main, add(button("", "navy-row", function () { pick(exam); }), app.icon("trophy"),
                    element("span", "grow strong", plain(exam.label)), element("span", "on-navy", plain(t("app.soon")))));
    }
  }

  function render(parts) {
    if (parts[0] === "grade" || data().setup_done) return grade();
    var step = STEPS[parts[0] || ""] || 1;
    if (step === 1) language();
    else if (step === 2) level();
    else course();
  }

  app.register("welcome", { render: render });
})(window.DarsAI);
