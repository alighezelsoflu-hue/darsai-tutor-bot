/* DarsAI Mini App: 📚 Courses, 🎯 Konkur, 📊 Progress and 👤 Profile (with 🔒 Privacy and 🗑 Delete my data).
 * Loaded the first time one of these tabs opens, so the first screen (🏠 Today) stays small. Everything comes with
 * GET /api/me (modules/app_views.py). ES5 only.
 */
(function (app) {
  "use strict";

  var t = app.t, element = app.element, button = app.button, add = app.add, main = app.main, bar = app.bar;
  var go = app.go, goBack = app.goBack, primary = app.primary, update = app.update, plain = app.plain;
  function data() { return app.data(); }

  // ---- 📚 Courses and 🎯 Konkur ----
  function courses() {
    add(main, element("h1", "", plain(t("app.courses_title"))));
    data().courses.forEach(function (item) {
      if (item.kind === "exam") return;
      add(main, add(button("", "row", function () { go("courses/" + item.id); }), add(element("span", "dot c-" + item.id), app.icon(item.id)),
                    element("span", "grow strong", plain(item.label)),
                    element("span", "hint", item.live ? "" : (item.notified ? "✓ " : "") + plain(t("app.soon")))));
    });
  }

  function soon(item) {
    add(main, element("p", "text", item.soon), element("p", "hint", item.notified ? data().labels.soon_saved : data().labels.soon_ask));
    if (!item.notified) add(main, primary(data().labels.notify, function () { update("/api/me/notify", { course: item.id }); }));
  }

  // ---- 📊 Progress (step 1's page) ----
  function progress() {
    var page = data().progress;
    add(main, element("h1", "", plain(page.title)));
    if (page.empty) add(main, element("p", "status", page.empty));
    (page.sections || []).forEach(function (section) {
      var list = element("ul", "topics");
      section.topics.forEach(function (topic) {
        list.appendChild(add(element("li", "card"), element("div", "strong", topic.name), bar(topic.percent), element("div", "hint", topic.detail)));
      });
      add(main, element("h2", "", plain(section.level)), list);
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
    var me = data().profile, premium = me.premium;
    function setting(name) {
      return function (item, on) { if (!on) update("/api/me/settings", { name: name, value: item.id }); };
    }
    add(main, element("h1", "", plain(t("app.profile_title"))),
        element("h2", "", plain(data().labels.level)), choices(me.levels, function (item) { return item.id === me.level; }, setting("grade")),
        element("h2", "", plain(data().labels.language)), choices(me.languages, function (item) { return item.id === me.language; }, setting("language")),
        element("h2", "", plain(premium.title)), element("p", "text", premium.text), element("p", "", premium.question),
        choices(premium.choices, function (item) { return item.picked; }, function (item, on) {
          update("/api/me/premium", { choice: item.id, picked: !on });
        }),
        premium.thanks ? element("p", "hint", premium.thanks) : null,
        element("hr", ""),
        button(plain(data().labels.privacy), "row", function () { go("profile/privacy"); }),
        button(plain(data().labels["delete"]), "row danger-text", function () { go("profile/delete"); }));
  }

  function deleteMyData() {
    add(main, element("p", "text", data().profile.delete_confirm));
    add(main, primary(data().labels.delete_yes, function () {
      app.change("/api/me/delete", { confirm: true }, function (json) {
        app.haptic("success");
        app.setData(null);  // nothing from before is shown again
        app.showMessage("app.close", false);
        main.firstChild.className = "text";
        main.firstChild.textContent = json.text;
        add(main, primary(t("app.close"), function () { if (!app.postEvent("web_app_close", {})) window.location.reload(); }));
      });
    }, true));
    add(main, button(data().labels.cancel, "wide secondary", goBack));
  }


  function render(parts) {
    var tab = parts[0], sub = parts[1] || "";
    if (tab === "courses" && app.course(sub)) soon(app.course(sub));
    else if (tab === "courses") courses();
    else if (tab === "konkur" && app.course("konkur")) soon(app.course("konkur"));
    else if (tab === "progress") progress();
    else if (tab === "profile" && sub === "privacy") add(main, element("p", "text", data().profile.privacy));
    else if (tab === "profile" && sub === "delete") deleteMyData();
    else profile();
  }

  app.register("me", { render: render });
})(window.DarsAI);
