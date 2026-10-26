// The placeholder for a help article that is not written yet (web-app.md WA-6): it names
// the article from the link's `article` parameter, as text only.
(function () {
  document.addEventListener("DOMContentLoaded", function () {
    var title = new URLSearchParams(window.location.search).get("article");
    var target = document.getElementById("missing-article");
    if (title && target) {
      target.textContent = "“" + title + "”";
    }
  });
})();
