## What to build

`api_delete_account` em `views.py` exige `request.user.check_password(password)`, mas usuários logados via Google/GitHub/Discord/Steam não têm senha válida — `check_password` sempre retorna `False`, impossibilitando exclusão de conta.

Para esses usuários, enviar email de confirmação com link temporário (token com validade de 1h) em vez de exigir senha.

## Acceptance criteria

- [ ] Usuário com senha válida: fluxo atual mantido (password check)
- [ ] Usuário sem senha (social auth): email de confirmação enviado com token único
- [ ] Token expira em 1 hora
- [ ] Link no email leva a endpoint de confirmação que deleta a conta
- [ ] Se email não configurado (EMAIL_HOST_USER vazio), mostrar mensagem de erro amigável
- [ ] Logout e deleção ocorrem após confirmação

## Blocked by

- #027 (email password exposta no .env, rotacionar antes)
