# [Treasury] Add explicit parcelas limit (max 48) with UI feedback

## What's wrong

The `repeat_times` (parcelas) field in the expense/income form has no explicit limit shown in the UI. A user can type an absurd value like 9999999999, which the backend rejects with a 400 error, but the error handling on the client side just shows an `alert()` — not a great UX.

## Current behavior

- Backend `_parse_repeat_times()` in `views.py` validates `1 <= repeat_times <= 60`
- Frontend `<input>` has no `max` attribute
- If backend rejects, `saveExpense()`/`saveIncome()` in `treasury.js` calls `alert("Erro ao salvar despesa: " + err.message)` which is jarring and not integrated with the form

## Desired behavior

1. Change the maximum from 60 to **48** in `_parse_repeat_times()`
2. Add `max="48"` attribute to the repeat_times input in `treasury.html`
3. Show a visible hint near the field: "Máximo de 48 parcelas"
4. Add client-side validation before sending the request
5. Style validation feedback using the form's error display rather than `alert()`

## Suggested implementation

- `views.py`: Change `_parse_repeat_times()` max from 60 to 48, update error message
- `treasury.html`: Add `max="48"` and a help text `<small>` element
- `treasury.js`: Validate `repeatTimes <= 48` before the API call, show inline error instead of `alert()`
- Ensure responsive layout still looks good with the additional help text
