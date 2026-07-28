const themeLabels = {"jardim": "Jardim", "noturno": "Noturno", "herbario": "Herbario"};
function updateProfileTheme() {
    const el = document.getElementById("profile-active-theme");
    if (!el) return;
    const theme = localStorage.getItem("mg-theme") || "jardim";
    el.textContent = themeLabels[theme] || "Jardim";
}
updateProfileTheme();
window.addEventListener("storage", updateProfileTheme);

function checkSize(input) {
    if (input.files[0].size > 2 * 1024 * 1024) {
    alert("Tamanho máximo de foto de perfil em 2MB.");
    input.value = "";
    }
}

function openProfileModal(modalId) {
    console.log("openProfileModal called with:", modalId);
    const modal = document.getElementById(modalId);
    if (!modal) {
        console.warn("Modal element not found:", modalId);
        return;
    }
    modal.classList.remove("hidden");
    console.log("Classes after remove:", modal.className);
    console.log("Computed display:", getComputedStyle(modal).display);
    console.log("Computed visibility:", getComputedStyle(modal).visibility);
    console.log("Computed opacity:", getComputedStyle(modal).opacity);
    document.body.classList.add("modal-open");
    const firstField = modal.querySelector("input") || modal.querySelector(
        ".profile-modal-secondary, .profile-modal-primary, .profile-action-btn--danger"
    );
    if (firstField) firstField.focus();
}

function closeProfileModal(modalId) {
    const modal = document.getElementById(modalId);
    if (!modal) return;
    modal.classList.add("hidden");
    document.body.classList.remove("modal-open");
}

function closeProfileModalOnBackdrop(event, modalId) {
    if (event.target === event.currentTarget) {
        closeProfileModal(modalId);
    }
}

document.addEventListener("keydown", function(event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll(".profile-modal-overlay:not(.hidden)").forEach(function(modal) {
        closeProfileModal(modal.id);
    });
});

const nameForm = document.getElementById("name-form");
if (nameForm) {
    nameForm.addEventListener("submit", function(event) {
        const nameInput = document.getElementById("profile-username");
        const displayName = document.getElementById("profile-display-name");
        if (nameInput && displayName && nameInput.value.trim()) {
            displayName.textContent = nameInput.value.trim();
        }
        closeProfileModal("name-modal");
    });
}

const photoForm = document.getElementById("photo-form");
if (photoForm) {
    photoForm.addEventListener("submit", function(event) {
        const photoInput = document.getElementById("profile-photo");
        const file = photoInput && photoInput.files ? photoInput.files[0] : null;
        if (!file) {
            closeProfileModal("photo-modal");
            return;
        }

        const reader = new FileReader();
        reader.onload = function(loadEvent) {
            const currentAvatar = document.querySelector(".pfp-actions .social-img, .pfp-actions .profile-menu-avatar");
            if (!currentAvatar) return;

            if (currentAvatar.tagName.toLowerCase() === "img") {
                currentAvatar.src = loadEvent.target.result;
            } else {
                const image = document.createElement("img");
                image.className = "social-img";
                image.alt = "Foto de perfil";
                image.src = loadEvent.target.result;
                currentAvatar.replaceWith(image);
            }
        };
        reader.readAsDataURL(file);
        closeProfileModal("photo-modal");
    });
}

const deleteForm = document.getElementById("delete-form");
if (deleteForm) {
    deleteForm.addEventListener("submit", async function(event) {
        event.preventDefault();
        const btn = document.getElementById("delete-confirm-btn");
        const errorEl = document.getElementById("delete-error");
        const usernameInput = document.getElementById("delete-confirm-username");
        const phraseInput = document.getElementById("delete-confirm-phrase");
        const expectedUsername = deleteForm.dataset.username;

        if (usernameInput.value.trim() !== expectedUsername) {
            errorEl.textContent = "Nome de usuário não corresponde.";
            errorEl.style.display = "block";
            return;
        }

        if (phraseInput.value.trim() !== "DELETAR") {
            errorEl.textContent = "Digite DELETAR no campo de confirmação.";
            errorEl.style.display = "block";
            return;
        }

        btn.disabled = true;
        btn.textContent = "Apagando...";
        errorEl.style.display = "none";

        const passwordInput = document.getElementById("delete-password");
        const body = JSON.stringify({
            username: usernameInput.value,
            confirmation: phraseInput.value,
            ...(passwordInput && { password: passwordInput.value }),
        });

        try {
            const res = await fetch("/api/delete_account/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCsrfToken(),
                },
                body: body,
            });

            if (res.ok) {
                window.location.href = "/";
            } else {
                const data = await res.json();
                errorEl.textContent = data.detail || "Erro ao deletar conta. Tente novamente.";
                errorEl.style.display = "block";
            }
        } catch {
            errorEl.textContent = "Erro de conexão. Tente novamente.";
            errorEl.style.display = "block";
        }

        btn.disabled = false;
        btn.textContent = "Apagar minha conta";
    });
}

document.addEventListener('DOMContentLoaded', function() {
    document.getElementById('profile-photo')?.addEventListener('change', function() {
        checkSize(this);
    });
    document.getElementById('mfa-trust-days')?.addEventListener('change', function() {
        this.form.submit();
    });
    document.querySelectorAll('[data-modal]').forEach(function(el) {
        el.addEventListener('click', function() {
            openProfileModal(this.getAttribute('data-modal'));
        });
    });

    document.querySelectorAll('[data-close-modal]').forEach(function(el) {
        el.addEventListener('click', function() {
            closeProfileModal(this.getAttribute('data-close-modal'));
        });
    });

    document.querySelectorAll('[data-backdrop]').forEach(function(el) {
        el.addEventListener('click', function(e) {
            if (e.target === this) closeProfileModalOnBackdrop(e, this.getAttribute('data-backdrop'));
        });
    });
});
