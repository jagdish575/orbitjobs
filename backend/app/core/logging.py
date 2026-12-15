import json
import logging
import re
import sys

_SENSITIVE = re.compile(r"(password|token|secret|authorization|cookie|api_key)", re.I)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {"level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        extra = getattr(record, "context", None)
        if isinstance(extra, dict):
            payload["context"] = {
                k: ("[redacted]" if _SENSITIVE.search(k) else v) for k, v in extra.items()
            }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
