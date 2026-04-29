import logging

class ErrorCollector(logging.Handler):
    """Handler que coleta erros do django.request em memória."""
    
    def __init__(self):
        super().__init__()
        self._errors = []

    def emit(self, record):
        self._errors.append({
            'level': record.levelname,
            'message': self.format(record),
            'path': getattr(record, 'path', None),
            'status_code': getattr(record, 'status_code', None),
            'exc_info': record.exc_info,
        })

    def get_errors(self):
        return list(self._errors)

    def clear(self):
        self._errors.clear()

    def format_for_email(self):
        if not self._errors:
            return "Nenhum erro registrado."
        
        lines = []
        for i, err in enumerate(self._errors, 1):
            lines.append(f"[{i}] {err['level']} - Path: {err['path']} (HTTP {err['status_code']})")
            lines.append(err['message'])
            lines.append("-" * 60)
        
        return "\n".join(lines)


# Instância global — importada onde precisar
error_collector = ErrorCollector()