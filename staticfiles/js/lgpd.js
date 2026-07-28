function lgpdToast(msg) {
  var el = document.createElement("div");
  el.className = "lgpd-toast";
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(function () { el.remove(); }, 3500);
}

document.addEventListener("DOMContentLoaded", function () {
  document.getElementById("toggle-consent")?.addEventListener("click", function () {
    document.getElementById("consent-history").classList.toggle("hidden");
  });

  var modal = document.getElementById("dpo-modal");
  function openModal() { modal.classList.remove("hidden"); }
  function closeModal() { modal.classList.add("hidden"); }

  document.getElementById("open-dpo-modal")?.addEventListener("click", openModal);
  modal?.querySelector("[data-close-modal]")?.addEventListener("click", closeModal);
  modal?.addEventListener("click", function (e) {
    if (e.target.closest(".profile-modal")) return;
    closeModal();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !modal?.classList.contains("hidden")) closeModal();
  });

  var form = document.getElementById("dpo-form");
  var feedback = document.getElementById("dpo-feedback");
  form?.addEventListener("submit", function (e) {
    e.preventDefault();
    var fd = new FormData(form);
    fetch("/api/dpo-contact/", { method: "POST", body: fd })
      .then(function (r) { return r.json().then(function (d) { return { status: r.status, body: d }; }); })
      .then(function (res) {
        feedback.classList.remove("hidden", "lgpd-feedback--error", "lgpd-feedback--ok");
        if (res.status === 200) {
          feedback.className = "lgpd-feedback lgpd-feedback--ok";
          feedback.textContent = res.body.detail;
          form.querySelector("select").value = "";
          form.querySelector("textarea").value = "";
          setTimeout(closeModal, 2000);
        } else {
          feedback.className = "lgpd-feedback lgpd-feedback--error";
          feedback.textContent = res.body.detail || "Erro ao enviar.";
        }
      })
      .catch(function () {
        feedback.classList.remove("hidden", "lgpd-feedback--error", "lgpd-feedback--ok");
        feedback.className = "lgpd-feedback lgpd-feedback--error";
        feedback.textContent = "Erro de conexao.";
      });
  });
});
