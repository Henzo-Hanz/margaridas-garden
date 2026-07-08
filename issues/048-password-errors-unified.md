# [Auth] Unify password validation errors into single field hint

## What's wrong

When the password doesn't meet strength requirements, each individual validation failure is displayed as a separate error message in the error box at the top of the registration form. This is noisy and unhelpful.

## Current behavior

In `forms.py` `UserForm.clean()`:
```python
try:
    validate_password_strength(password)
except forms.ValidationError as e:
    errors["password"] = "; ".join(e.messages)
```

Each validation failure from `validate_password_strength()` is collected and set as the password field's error. The template `cadastro.html` then renders:
```html
{% if form.errors %}
<div class="error-msg">
  {% for field, errors in form.errors.items %}
    {% for error in errors %}
      <p>{{ error }}</p>
    {% endfor %}
  {% endfor %}
</div>
{% endif %}
```

So if the password fails 3 rules, the user sees:
```
Senha deve ter pelo menos 8 caracteres
Pelo menos uma letra maiúscula
Pelo menos um número
```

This is redundant and annoying.

## Desired behavior

1. **Unify the error:** Show only ONE message in the error box: "A senha não atende aos requisitos mínimos de segurança."
2. **Add a help hint:** Directly below the password field, show the full list of requirements as a help text:
   ```
   A senha deve conter:
   • Mínimo 8 caracteres
   • Pelo menos uma letra maiúscula
   • Pelo menos uma letra minúscula
   • Pelo menos um número
   • Pelo menos um caractere especial (!@#$%^&*()_+-=[]{}|;:,.<>?~)
   ```
3. **Client-side mirror:** The `checkPasswordStrength()` function in `garden.js` already shows individual errors in the bypass modal — that's appropriate there (user is choosing to bypass), so leave that as-is.

## Suggested implementation

### Backend (`forms.py`)
- In `UserForm.clean()`, instead of collecting individual errors, add a single generic error to the password field
- Add a `help_text` or pass the requirements to the template context

### Template (`cadastro.html`)
- Add a `<small class="help-text">` below the password field with the requirements list
- Style it appropriately (muted color, smaller font)

### Client-side
- No changes needed to `garden.js` (bypass modal behavior is separate)

## Out of scope
- The strength bypass modal in garden (separate UX)
- Login form error handling
- Password reset form
