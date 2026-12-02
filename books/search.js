// Filters the book cards on /books/ and /books/about-jung.html as you type.
(function () {
  var input = document.getElementById("book-search");
  if (!input) return;
  var cards = Array.prototype.slice.call(document.querySelectorAll(".shelf .book"));
  var sections = Array.prototype.slice.call(document.querySelectorAll("main section"));
  var status = document.getElementById("book-search-status");
  var jumps = document.querySelector(".jumps");
  var text = cards.map(function (c) { return norm(c.textContent); });
  function norm(s) {
    return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ");
  }
  function run() {
    var words = norm(input.value).split(" ").filter(Boolean);
    var shown = 0;
    cards.forEach(function (c, i) {
      var ok = words.every(function (w) { return text[i].indexOf(w) !== -1; });
      c.hidden = !ok;
      if (ok) shown++;
    });
    sections.forEach(function (s) {
      var own = s.querySelectorAll(".shelf .book");
      if (!own.length) return;
      s.hidden = !Array.prototype.some.call(own, function (c) { return !c.hidden; });
    });
    if (jumps) jumps.hidden = words.length > 0;
    status.textContent = !words.length ? "" : shown === 0 ? "No book matches." : shown + (shown === 1 ? " book" : " books") + " shown.";
  }
  input.addEventListener("input", run);
  input.form.addEventListener("submit", function (e) { e.preventDefault(); });
})();
