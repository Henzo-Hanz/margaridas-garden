## What to do

Remove `.env`, `.env.backup`, `db.sqlite3`, `test_db.sqlite3`, `test_check.sqlite3` do histórico do git usando `git filter-branch` ou BFG Repo-Cleaner.

## Acceptance criteria

- [ ] `git filter-branch` ou BFG executado para remover os arquivos do histórico inteiro
- [ ] `.env.backup` e `db.sqlite3` adicionados ao `.gitignore`
- [ ] Repositório "limpo" confirmado via `git log --all --full-history -- <file>` para cada arquivo
- [ ] Force push feito para o remote (coordenar com o time)

## Blocked by

None — pode começar imediatamente.
