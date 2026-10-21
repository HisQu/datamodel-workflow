// The guide's light/dark toggle. Without this file the pages follow the system setting.
// The first visit takes the app's own theme choice (same origin, key "app.theme"), so the
// guide looks like the app beside it; the toggle then keeps the reader's own choice.
(function () {
  "use strict";
  var GUIDE_KEY = "dmw.guide.theme";
  var APP_KEY = "app.theme";
  var root = document.documentElement;

  function read(key) {
    try { return window.localStorage.getItem(key); } catch (error) { return null; }
  }
  function write(key, value) {
    try { window.localStorage.setItem(key, value); } catch (error) { /* private mode: keep it for this page only */ }
  }
  function fromApp(theme) {
    if (theme === "dark" || theme === "neon") return "dark";
    if (theme === "light" || theme === "retro") return "light";
    return null;
  }
  function current() {
    var chosen = root.getAttribute("data-theme");
    if (chosen) return chosen;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  var stored = read(GUIDE_KEY) || fromApp(read(APP_KEY));
  if (stored === "light" || stored === "dark") root.setAttribute("data-theme", stored);

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.querySelector(".theme-toggle");
    if (!button) return;
    function label() {
      button.textContent = current() === "dark" ? "Light pages" : "Dark pages";
    }
    button.hidden = false;
    label();
    button.addEventListener("click", function () {
      var next = current() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      write(GUIDE_KEY, next);
      label();
    });
  });
})();
