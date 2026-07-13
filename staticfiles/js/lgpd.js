document.addEventListener("DOMContentLoaded", function () {
  document.getElementById("toggle-consent")?.addEventListener("click", function () {
    document.getElementById("consent-history").classList.toggle("hidden");
  });
});
