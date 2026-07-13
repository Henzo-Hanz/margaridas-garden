function selectTheme(theme) {
  applyTheme(theme);
  document.querySelectorAll(".tema-card").forEach(function(c) { c.classList.remove("active"); });
  var card = document.querySelector('.tema-card[data-theme-name="' + theme + '"]');
  if (card) card.classList.add("active");
  document.querySelectorAll(".tema-btn").forEach(function(b) {
    b.className = "tema-btn tema-btn-aplicar";
    b.textContent = "Aplicar";
  });
  var btn = document.getElementById("btn-" + theme);
  if (btn) {
    btn.className = "tema-btn tema-btn-ativo";
    btn.textContent = "Ativo";
  }
}

document.addEventListener("DOMContentLoaded", function() {
  document.querySelectorAll(".tema-card").forEach(function(card) {
    card.addEventListener("click", function() {
      var theme = this.getAttribute("data-theme-name");
      if (theme) selectTheme(theme);
    });
  });

  var currentTheme = (function() { return localStorage.getItem("mg-theme") || "jardim"; })();
  selectTheme(currentTheme);
});
