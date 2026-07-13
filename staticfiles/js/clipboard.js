document.addEventListener("DOMContentLoaded", function () {
  var secret = document.getElementById("totp-secret");
  if (secret) {
    secret.addEventListener("click", async function () {
      try { await navigator.clipboard.writeText(this.textContent); } catch {}
      var t = document.querySelector(".copy-toast");
      if (t) t.remove();
      t = document.createElement("div");
      t.className = "copy-toast";
      t.textContent = "Copiado!";
      document.body.appendChild(t);
      setTimeout(function () { t.remove(); }, 2500);
    });
  }

  document.querySelectorAll("[data-copy-code]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      navigator.clipboard.writeText(this.getAttribute("data-copy-code"));
      this.textContent = "Copiado!";
      var self = this;
      setTimeout(function () { self.textContent = "Copiar"; }, 2000);
    });
  });
});
