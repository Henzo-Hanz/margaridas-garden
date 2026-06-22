# [MFA] UI polish — recovery code copy button, max-keys guard, and site title

**Type:** AFK  
**Severity:** 🔵 LOW  
**Blocked by:** None — can start immediately

---

## What to build

Three small independent polish fixes across MFA templates and settings.

**Fix 1 — Recovery code copy-to-clipboard (`create_recovery.html`):**  
The recovery code is currently displayed in a `readonly` `<input>` with no copy affordance. Some mobile browsers allow clearing or modifying readonly inputs. Replace the input with a `<code>` element displaying the code and a "Copiar" button that calls `navigator.clipboard.writeText()`. Keep a `<input type="hidden" name="code" value="{{ mfa_data.code }}">` for form submission.

**Fix 2 — Max-keys guard uses wrong related name (`mfakey_list.html`):**  
The template checks `user.mfakey_set.count` to compare against `max_keys`. If the `django-mfa2` library's related name differs from `mfakey_set`, this silently evaluates to 0 in Django templates (no exception, just wrong data), and the "Add new key" button is always shown even when the user has hit the limit. Replace with `object_list|length`, which uses the `ListView`'s already-populated queryset context variable:
```html
{% if max_keys and object_list|length >= max_keys %}
```

**Fix 3 — `MFA_SITE_TITLE` missing apostrophe (`settings.py`):**  
`MFA_SITE_TITLE = 'Margaridas Garden - Multi Factor Auth'` should be `"Margarida's Garden"`. This string is shown to users during FIDO2 hardware key registration, and the typo could cause confusion.

## Acceptance criteria

- [ ] `create_recovery.html` shows the recovery code in a `<code>` element (or visually equivalent non-editable display)
- [ ] A "Copiar" button copies the recovery code to the clipboard via the Clipboard API
- [ ] A `<input type="hidden">` carries the code value for form submission
- [ ] `mfakey_list.html` uses `object_list|length` instead of `user.mfakey_set.count` for the max-keys check
- [ ] When a user has reached `max_keys`, the "Add new key" button is hidden
- [ ] `MFA_SITE_TITLE` is set to `"Margarida's Garden"` in `settings.py`

## Blocked by

None — can start immediately
