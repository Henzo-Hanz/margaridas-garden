## Parent issue

Reported during QA session

## What's wrong

When a user copies a password to the clipboard from the garden page, the clipboard is cleared after 10 seconds via a `setTimeout`. However, the clipboard clearing is NOT synchronized with tab/window visibility changes.

Currently:
- Displayed passwords are hidden immediately when the tab loses focus (`visibilitychange` and `window.blur` listeners in `garden.js`)
- But the clipboard is only cleared on the 10-second timer

If a user:
1. Copies a password from the garden
2. Immediately switches to another tab or application
3. The password remains on the clipboard for the full 10 seconds

Another application or an attacker with local clipboard access can read the password during this window.

## What I expected

When the window or tab loses focus (`visibilitychange` or `blur` events), the clipboard should be cleared immediately — not just the displayed password hidden. This would reduce the exposure window from up to 10 seconds to effectively zero.

## Steps to reproduce

1. Open the garden page and click "Copiar" on any credential
2. Observe the toast message "Senha copiada! (expira em 10s)"
3. Immediately press Alt+Tab to switch to another application
4. The password paste is still available in the clipboard (you can paste it into Notepad)
5. Wait 10 seconds — the clipboard is cleared

## Additional context

The `forceHideAll()` function in `garden.js` is called on `visibilitychange` and `blur` events, which hides displayed passwords. But it does not clear the clipboard. The clipboard-clearing timeout continues to run independently.

The risk is mitigated somewhat because:
- Clipboard access requires local system access
- The timeout is only 10 seconds
- The password display is hidden on blur (visual protection)

However, for a password manager application, clipboard cleanup on visibility change is an important security practice. Other password managers (Bitwarden, 1Password) implement this behavior.
