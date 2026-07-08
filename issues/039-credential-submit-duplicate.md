# [Garden] Duplicate credential creation on rapid form submission

## What's wrong

When creating a credential with a weak password (or even a strong one), if the API response is slow and the user clicks the submit button multiple times, multiple `POST /api/passwords` requests are sent, creating duplicate credentials.

## Root cause

The submit button (`<button type="submit" class="btn-submit">Salvar</button>`) and the bypass confirmation button (`#bypass-confirm`) are never disabled during the async API call. The `form.onsubmit` handler in `garden.js` calls `submitCredential()` which is an `async` function, but nothing prevents concurrent clicks.

The same applies to the "Salvar mesmo assim" button in `#bypass-modal`.

## Steps to reproduce

1. Navigate to `/garden/`
2. Click "+ Nova Senha"
3. Fill in service name and a password
4. Click "Salvar" rapidly 3-4 times before the request completes
5. Observe duplicate credentials in the list

## Suggested fix

Implement the same `disabled` pattern used in `treasury.js` (`btn.disabled = isLoading`):
- Disable the submit button immediately on first click in `form.onsubmit`
- Re-enable after the async operation completes or fails (in `submitCredential()` success/catch)
- Apply the same pattern to `#bypass-confirm` in the strength bypass modal
- Also cover the edit flow (`submitCredential` with an `id`)
