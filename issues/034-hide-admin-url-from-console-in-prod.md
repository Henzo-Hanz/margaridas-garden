## What to build

Em `apps.py`, o admin URL rotativo é impresso no console (`print()`) a cada deploy. Em produção isso vaza a URL secreta do admin para logs. Condicionar o print a `settings.DEBUG` ou removê-lo.

## Acceptance criteria

- [ ] `print()` (ou logging.info) da admin URL só executa quando `settings.DEBUG` é `True`
- [ ] Em produção, a URL não aparece em lugar nenhum (stdout, logs, etc.)

## Blocked by

None — pode começar imediatamente.
