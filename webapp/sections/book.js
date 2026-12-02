/* DarsAI Mini App, step 5: topics by grade (T1 to T4 on the design canvas). Loaded the first time 📐 Math opens.
 *
 * Routes after #courses/math: (none) the room on the student's own book; book/<book> another grade, stream or
 * university book (looking never changes the saved grade); chapter/<chapter>[/<topic>] a chapter, with a topic from
 * search highlighted; topic/<topic>[/<chapter>] a topic with practice; search. The old lists (level, learn,
 * practice) open the room. Everything is finished text from /api/me/math… (modules/app_math.py). Search runs here
 * as the student types, on the index the server sends once, with the server's folding rules (curriculum.fold).
 * ES5 only.
 */
(function (app) {
  "use strict";

  var element = app.element, button = app.button, add = app.add, main = app.main, plain = app.plain;
  var data = {};      // path → its answer, for the screen drawn now (a new screen asks again: mastery changes)
  var shown = "";
  var index = null;   // GET /api/me/math/search, prepared for searching
  var query = "";     // what the student searched for
  var ownBook = "";   // the student's grade's book opened last (university has four), while the app is open

  function go(screen) { app.go("courses/math" + (screen ? "/" + screen : "")); }

  // GET a screen's data, then draw it if the student is still there.
  function load(path, keep) {
    var asked = app.route();
    add(main, app.skeleton());
    app.change(path, null, function (json) {
      (keep || function (value) { data[path] = value; })(json);
      if (app.route() === asked) app.render();
    });
  }

  function block(className, text) { return element("span", className + " block", text); }

  // The navy header, with ‹ Back and 🧰 on it.
  function navyHead(className) {
    var head = element("section", "book-head" + (className ? " " + className : ""));
    var bar = main.querySelector(".topbar");
    if (bar) add(head, bar);
    add(main, head);
    return head;
  }

  function ring(percent, size, stroke, text) {
    return add(element("span", "pct"), app.ring(percent || 0, 100, size, stroke), text ? element("span", "pct-text", text) : null);
  }

  // ---- T1: the room ----
  function roomScreen(room) {
    if (room.grades.some(function (grade) { return grade.on && grade.mine; })) ownBook = room.book.id;
    var head = navyHead();
    add(head, add(element("div", "book-title"), add(element("span", "dot c-math"), app.icon("math")), element("h1", "", plain(room.title))));
    var strip = element("div", "strip");
    strip.setAttribute("role", "tablist");
    strip.setAttribute("aria-label", room.grades_label);
    room.grades.forEach(function (grade) {
      var node = button(grade.label, "grade" + (grade.on ? " on" : "") + (grade.mine ? " mine" : ""), function () {
        if (!grade.on) go("book/" + grade.book);
      });
      node.setAttribute("role", "tab");
      node.setAttribute("aria-selected", grade.on ? "true" : "false");
      add(strip, node);
    });
    add(head, strip);
    setTimeout(function () {  // the selected grade in view (the strip scrolls sideways)
      var on = strip.querySelector(".on");
      if (on) strip.scrollLeft += on.getBoundingClientRect().left - strip.getBoundingClientRect().left - 16;
    }, 0);
    var choice = room["switch"];
    if (choice) {
      var box = element("div", "switch" + (choice.options.length > 2 ? " four" : ""));
      box.setAttribute("role", "radiogroup");
      box.setAttribute("aria-label", choice.label);
      choice.options.forEach(function (option) {
        var node = button(option.label, option.on ? "on" : "", function () { if (!option.on) go("book/" + option.book); });
        node.setAttribute("role", "radio");
        node.setAttribute("aria-checked", option.on ? "true" : "false");
        add(box, node);
      });
      add(head, box);
    }
    add(head, add(element("div", "book-row"),
                  add(element("div", "grow"), block("on-navy", room.book.title), block("strong", room.book.text)),
                  room.mastery ? add(element("div", "end"), block("on-navy", room.mastery.title), block("strong gold", room.mastery.text)) : null));
    add(main, field(room.search, false), element("h2", "", room.chapters_title));
    room.chapters.forEach(function (chapter) {
      add(main, add(button("", "card chapter" + (chapter.here ? " here" : ""), function () { go("chapter/" + chapter.id); }),
                    element("span", "num", chapter.number),
                    add(element("span", "grow"), block("strong", chapter.name),
                        block("hint", chapter.detail + (chapter.here ? " · " + room.labels.here : ""))),
                    chapter.percent === null ? element("span", "badge soon", room.labels.soon) : ring(chapter.percent, 38, 5, chapter.percent_text)));
    });
    if (room.demos) {  // admins: a question of each new kind (step 6)
      var demos = add(element("section", "card demos"), element("p", "hint", room.demos.title));
      room.demos.topics.forEach(function (demo) {
        add(demos, button(demo.label, "secondary", function () { go("practice/" + demo.topic); }));
      });
      add(main, demos);
    }
  }

  // The search field: in the room it opens search; on the search screen it searches as the student types.
  function field(words, live, typed) {
    var input = element("input", "");
    input.type = "search";
    input.dir = "auto";
    input.placeholder = words.placeholder;
    input.setAttribute("aria-label", words.label);
    input.value = query;
    if (live) {
      input.addEventListener("input", function () { query = input.value; typed(); });
      setTimeout(function () { input.focus(); }, 0);
    } else {
      input.readOnly = true;
      input.addEventListener("click", function () { go("search"); });
      input.addEventListener("focus", function () { go("search"); });
    }
    return add(element("label", "search"), input);
  }

  // ---- T2: a chapter ----
  function chapterScreen(chapter, path) {
    var head = navyHead(), words = chapter.labels;
    add(head, element("div", "on-navy", chapter.where),
        add(element("div", "book-row"),
            add(element("div", "grow"), element("h1", "", chapter.name), block("on-navy", chapter.detail)),
            chapter.percent === null ? null : ring(chapter.percent, 64, 7, chapter.percent_text)));
    var focused = null;
    chapter.topics.forEach(function (topic) {
      var card = element("section", "card topic" + (topic.focus ? " focus" : "") + (topic.practice ? " with" : ""));
      add(card, add(element("div", "topic-row"), element("span", "num round", topic.number),
                    button(topic.name, "link name grow", function () {
                      go(topic.practice ? "topic/" + topic.id + "/" + chapter.id : "tutor/" + topic.id);
                    }),
                    topic.practice ? element("span", "strong", topic.percent_text) : element("span", "badge soon", words.soon)));
      if (topic.practice) {
        add(card, app.bar(topic.percent), add(element("div", "acts three"),
            button(words.lesson, "secondary", function () { go("learn/" + topic.id); }),
            button(words.practice, "", function () { go("practice/" + topic.id); }),
            button(words.tutor, "secondary", function () { go("tutor/" + topic.id); })));
      } else {
        add(card, add(element("div", "acts"), button(words.tutor, "", function () { go("tutor/" + topic.id); }),
                      topic.notified ? element("span", "notified", words.notified)
                        : button(words.notify, "secondary", function () { notify(chapter, topic, path); })));
      }
      add(main, card);
      if (topic.focus) focused = card;
    });
    add(main, add(element("div", "note"), app.icon("tutor"), element("span", "", chapter.note)));
    if (chapter.next) {
      add(main, add(button("", "navy-row", function () { go("chapter/" + chapter.next.id); }),
                    add(element("span", "grow"), block("on-navy", chapter.next.title), block("strong", chapter.next.name))));
    }
    if (focused) setTimeout(function () { focused.scrollIntoView({ block: "center" }); }, 0);
  }

  function notify(chapter, topic, path) {
    app.change("/api/me/math/notify", { topic: topic.id, chapter: chapter.id }, function (json) {
      data[path] = json;
      app.haptic("success");
      app.toast(json.labels.notified);
      app.render();
    });
  }

  // ---- T3: a topic with practice ----
  function topicScreen(topic) {
    var head = navyHead(), recent = topic.recent;
    add(head, element("div", "on-navy", topic.where), element("h1", "", topic.name),
        add(element("div", "book-row"), add(element("div", "grow"), app.bar(topic.percent)), element("span", "strong gold", topic.percent_text)));
    if (recent.answers.length) {
      var dots = element("span", "dots");
      recent.answers.forEach(function (letter) {
        var dot = element("i", "r-" + letter);
        dot.setAttribute("role", "img");
        dot.setAttribute("aria-label", recent.labels[letter]);
        add(dots, dot);
      });
      add(head, add(element("div", "book-row"), element("span", "on-navy", recent.title), dots));
    }
    add(main, add(button("", "card big-act", function () { go("practice/" + topic.id); }),
                  add(element("span", "act-icon"), app.icon("practice")),
                  add(element("span", "grow"), block("strong", plain(topic.practice.label)), block("hint", topic.practice.note))));
    add(main, add(element("div", "two"),
                  add(button("", "card small-act", function () { go("learn/" + topic.id); }), app.icon("learn"),
                      block("strong", topic.lesson.label), block("hint", topic.lesson.note)),
                  add(button("", "card small-act", function () { go("tutor/" + topic.id); }), app.icon("tutor"),
                      block("strong", topic.tutor.label), block("hint", topic.tutor.note))));
    var covers = add(element("section", "card"), element("h2", "", topic.covers.title));
    topic.covers.points.forEach(function (point) { add(covers, element("div", "point", point)); });
    var formula = add(covers, element("div", "formula", topic.covers.formula)).lastChild;
    formula.dir = "ltr";
    add(main, covers);
    var after = topic.after;
    if (after) {
      add(main, add(element("section", "card"), element("h2", "", after.title),
                    add(button("", "row after", function () {
                      go(after.practice ? "topic/" + after.topic + "/" + after.chapter : "chapter/" + after.chapter + "/" + after.topic);
                    }), element("span", "grow strong", after.label), after.note ? element("span", "hint", after.note) : null)));
    }
    add(main, app.primary(plain(topic.practice.label), function () { go("practice/" + topic.id); }));
  }

  // ---- T4: search ----
  function prepare(json) {
    var fold = json.fold;
    json.dropRe = new RegExp(fold.drop, "g");
    json.splitRe = new RegExp(fold.split);
    json.joinRe = new RegExp(fold.split, "g");
    index = json;
    json.chapterKeys = json.chapters.map(function (chapter) { return squash(chapter[1]); });
    json.topicKeys = json.topics.map(function (topic) { return squash(topic[1]); });
  }

  // One spelling, no marks, no spaces (the server's curriculum.fold).
  function squash(text) {
    var map = index.fold.map, out = "";
    text = String(text || "").toLowerCase();
    for (var i = 0; i < text.length; i++) out += map[text.charAt(i)] || text.charAt(i);
    return out.replace(index.dropRe, "").replace(index.joinRe, "");
  }

  function queryWords(text) {
    return String(text || "").toLowerCase().split(index.splitRe).map(squash).filter(function (word) {
      return word.length > 1 && index.fold.stop.indexOf(word) < 0;
    });
  }

  function matches(words, key) {
    return words.length > 0 && words.every(function (word) {
      return key.indexOf(word) >= 0 || index.fold.suffixes.some(function (end) {
        var stem = word.slice(0, word.length - end.length);
        return stem.length > 1 && word.slice(-end.length) === end && key.indexOf(stem) >= 0;
      });
    });
  }

  // Chapters in the index's order (the student's own books first), each followed by its topics.
  function search(text) {
    var words = queryWords(text), hits = [];
    if (!words.length) return hits;
    var topic = 0;
    index.chapters.forEach(function (chapter, i) {
      if (matches(words, index.chapterKeys[i])) hits.push({ chapter: i });
      for (; topic < index.topics.length && index.topics[topic][2] === i; topic++) {
        if (matches(words, index.topicKeys[topic])) hits.push({ topic: topic, chapter: i });
      }
    });
    return hits.slice(0, index.fold.max);
  }

  function searchScreen() {
    if (!index || index.lang !== app.lang()) return load("/api/me/math/search", prepare);
    var words = index.labels, count = element("p", "hint"), list = element("div", "");
    function draw() {
      var hits = search(query);
      list.textContent = "";
      count.textContent = !query ? "" : hits.length ? words.found.split("{count}").join(app.digits(hits.length)) : words.none;
      hits.forEach(function (hit) {
        var chapter = index.chapters[hit.chapter], topic = hit.topic === undefined ? null : index.topics[hit.topic];
        add(list, add(button("", "card hit", function () {
          if (!topic) go("chapter/" + chapter[0]);
          else go(topic[3] ? "topic/" + topic[0] + "/" + chapter[0] : "chapter/" + chapter[0] + "/" + topic[0]);
        }), add(element("span", "grow"), block("strong", topic ? topic[1] : chapter[1]), block("hint", chapter[2])),
            element("span", "badge " + (!topic ? "" : topic[3] ? "ok" : "soon"), !topic ? words.chapter : topic[3] ? words.practice : words.tutor)));
      });
    }
    add(main, field(words, true, draw), count, list,
        add(element("div", "card ask-row"), element("span", "grow hint", words.missing),
            button(words.ask, "", function () { app.tutorDraft = query; go("tutor"); })));
    draw();
  }

  // ---- the screen for the route ----
  function render(parts) {
    var screen = parts[0] || "", id = parts[1] || "", extra = parts[2] || "";
    var here = app.route();
    if (here !== shown) data = {};  // a new screen asks again
    shown = here;
    if (screen === "search") return searchScreen();
    var path = screen === "chapter" ? "/api/me/math/chapter/" + id + (extra ? "?focus=" + encodeURIComponent(extra) : "")
      : screen === "topic" ? "/api/me/math/topic/" + id + (extra ? "?chapter=" + encodeURIComponent(extra) : "")
      : "/api/me/math?book=" + encodeURIComponent(screen === "book" ? id : ownBook);
    if (!data[path]) return load(path);
    if (screen === "chapter") chapterScreen(data[path], path);
    else if (screen === "topic") topicScreen(data[path]);
    else roomScreen(data[path]);
  }

  app.register("book", { render: render });
})(window.DarsAI);
