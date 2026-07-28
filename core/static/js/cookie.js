(function () {
  var banner = document.getElementById("cookie-banner");
  var acceptBtn = document.getElementById("cookie-accept");
  var stored = localStorage.getItem("mg-cookie-consent");
  if (!stored && banner) banner.classList.remove("hidden");
  if (acceptBtn) {
    acceptBtn.addEventListener("click", function () {
      localStorage.setItem("mg-cookie-consent", "accepted");
      banner.classList.add("hidden");
      try {
        var meta = document.querySelector('meta[name="csrf-token"]');
        var csrfToken = meta ? meta.getAttribute('content') : '';
        fetch("/api/cookie-consent/", { method: "POST", headers: { "X-CSRFToken": csrfToken } });
      } catch (e) {}
    });
  }
})();
