# [Auth] Customize CAPTCHA error message to Portuguese

## What's wrong

When the CAPTCHA validation fails during registration, the error message shown is "resposta inválida" (or the English default "Invalid CAPTCHA" from django-simple-captcha), which is too generic and not user-friendly.

## Current behavior

The `CaptchaField` in `forms.py` uses the default `django-simple-captcha` error messages. The exact message depends on whether the library's locale files are active:
- English: "Invalid CAPTCHA"
- Portuguese (if locale loaded): may vary

The template `cadastro.html` renders errors generically:
```html
{% if form.errors %}
<div class="error-msg">
  {% for error in errors %}<p>{{ error }}</p>{% endfor %}
</div>
{% endif %}
```

## Analysis of other CAPTCHA errors

The only CAPTCHA-related error in the system is the validation failure from `django-simple-captcha`'s `CaptchaField.clean()`. There are no other custom CAPTCHA error messages in the codebase.

## Desired behavior

Change the error message to: **"captcha inválido"** (lowercase, specific)

## Suggested implementation

In `forms.py`, add `error_messages` to the `CaptchaField`:
```python
captcha_field = CaptchaField(
    error_messages={'invalid': 'captcha inválido'}
)
```

This overrides only the invalid CAPTCHA message while keeping all other default behavior intact.

## Status

✅ **Fixed** — `captcha_field = CaptchaField(error_messages={'invalid': 'captcha inválido'})` confirmado em `forms.py:46`.

## Out of scope
- CAPTCHA image customization
- CAPTCHA audio alternatives
- Removing or replacing the CAPTCHA library
