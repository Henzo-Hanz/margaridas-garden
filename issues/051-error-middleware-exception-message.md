# #051 — ErrorNotificationMiddleware não captura exceção real em respostas 500

## Problema

Quando uma view lança uma exceção não tratada, o email de notificação de erro sempre mostra `"sem excecao para a aplicacao"` em vez da mensagem real do erro.

Exemplo real:
```
error=sem excecao para a aplicacao
```
Quando deveria mostrar algo como:
```
error=TypeError: MFABaseForm.__init__() got multiple values for argument 'validate_code'
```

## Causa

`utils/midlewares.py:ErrorNotificationMiddleware.__call__` (linhas 110-114) trata `response.status_code == 500` com uma mensagem fixa:

```python
if response.status_code == 500:
    notify_error(request, "sem excecao para a aplicacao", error_type="http_500")
```

O problema é que Django captura exceções de views internamente (no `BaseHandler._get_response`) e as converte em respostas 500 **antes** de passar a resposta de volta pelo middleware stack. Quando o middleware vê o 500, a exceção original já foi engolida pelo framework.

Já o bloco `except Exception as exc:` (linhas 117-122) só captura exceções que propagam **durante** o `self.get_response(request)`, mas em condições normais de erro 500, Django já tratou a exceção antes dela chegar ali.

## Solução proposta

Conectar ao sinal `got_request_exception` do Django para capturar a exceção real e armazená-la no objeto `request`. Depois, no middleware:

1. Registrar um handler para `got_request_exception` que guarda `sys.exc_info()[1]` em `request._caught_exception`
2. No `__call__`, quando `response.status_code == 500`, usar `request._caught_exception` em vez da mensagem fixa

```python
from django.core.signals import got_request_exception

def _store_exception(sender, request, **kwargs):
    import sys
    request._caught_exception = sys.exc_info()[1]

class ErrorNotificationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        got_request_exception.connect(_store_exception, weak=False)

    def __call__(self, request):
        try:
            response = self.get_response(request)
            if response.status_code == 500:
                exc = getattr(request, '_caught_exception', None)
                msg = str(exc) if exc else "sem excecao para a aplicacao"
                notify_error(request, msg, error_type="http_500")
            return response
        except Exception as exc:
            notify_error(request, str(exc), error_type="unhandled_exception")
            raise
```

## Arquivos afetados

- `utils/midlewares.py` (adição do signal handler e modificação da mensagem de erro)
