function closeProfileMenu() {
  const menu = document.querySelector(".profile-menu");
  const trigger = document.querySelector(".profile-photo");
  if (!menu) return;

  menu.classList.add("hidden");
  if (trigger) {
    trigger.setAttribute("aria-expanded", "false");
  }
}

function mostrar_menu(event) {
  if (event) {
    event.stopPropagation();
  }

  const menu = document.querySelector(".profile-menu");
  const trigger = document.querySelector(".profile-photo");
  if (!menu) return;

  const isOpen = !menu.classList.contains("hidden");
  menu.classList.toggle("hidden");
  if (trigger) {
    trigger.setAttribute("aria-expanded", String(isOpen));
  }
}

function initProfileMenu() {
  applyTheme(getTheme());

  document.querySelectorAll('[data-toggle="profile-menu"]').forEach(function(el) {
    el.addEventListener('click', mostrar_menu);
  });

  document.addEventListener("click", (event) => {
    if (!(event.target instanceof Element) || !event.target.closest(".profile-actions")) {
      closeProfileMenu();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeProfileMenu();
    }
  });

  document.querySelectorAll(".profile-menu-item[role='menuitem']").forEach((item) => {
    item.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        event.currentTarget.click();
      }
    });
  });

  var logoutBtn = document.getElementById("logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", function () { logout(); });
  }
}

function getTheme() {
  return localStorage.getItem("mg-theme") || "jardim";
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("mg-theme", theme);
}

initProfileMenu();
