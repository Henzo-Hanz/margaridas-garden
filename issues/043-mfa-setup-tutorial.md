# [MFA] Add in-page setup tutorial with video link

## What's wrong

When users navigate to MFA setup pages (`/mfa/create/TOTP/`, `/mfa/create/FIDO2/`, `/mfa/create/recovery/`), there is no explanatory content about what MFA is, why it matters, or how to proceed with each method. The pages show the form but assume the user already understands the concepts.

## Current behavior

- `create_TOTP.html`: Shows QR code and form with minimal text "Escaneie o código com seu aplicativo autenticador e insira um código válido para finalizar."
- `create_FIDO2.html`: Shows "Você será solicitado a ativar o dispositivo após clicar em 'Criar'."
- `create_recovery.html`: Shows a warning about saving the code.
- No method comparison or guidance on choosing between TOTP, FIDO2, and recovery codes.

## Desired behavior

Add a small, non-intrusive tutorial section at the top of each MFA creation page:

1. **Brief explanation** of what MFA is and why it protects the account
2. **Method comparison** showing the available methods (TOTP, FIDO2, Recovery) with a short pros/cons
3. **Step-by-step** for the current method (e.g., "1. Baixe um app autenticador → 2. Escaneie o QR Code → 3. Digite o código gerado → 4. Pronto!")
4. **Video link** at the bottom: "Ainda ficou com dúvidas? Assista a este vídeo: [link]"
   - The video link will be provided by the maintainer at implementation time

## Implementation notes

- The tutorial content should be in the template (not JS), so it renders immediately
- Keep it collapsible or compact so it doesn't overwhelm the form
- The video link should be configurable (via context variable or setting)
- The design should respect responsive layout (mobile-first)
- Ask the maintainer for the specific video link during implementation

## Out of scope
- Video production or hosting
- Interactive walkthrough/tour
- Changes to the MFA auth flow itself
