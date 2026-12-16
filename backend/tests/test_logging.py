"""Registros estructurados (etapa E, tarea E1)."""

import json
import logging
import uuid
from decimal import Decimal

from app.core.logging import JsonFormatter, configure_logging


def record(message, *args, exc_info=None, **context) -> logging.LogRecord:
    made = logging.LogRecord("insightflow.test", logging.WARNING, __file__, 10, message, args,
                             exc_info)
    for key, value in context.items():
        setattr(made, key, value)
    return made


def test_each_record_is_one_json_line_with_its_context():
    batch_id = uuid.uuid4()
    line = JsonFormatter().format(record("Carga %s lista", "x", batch_id=batch_id,
                                         total=Decimal("1.50")))

    assert "\n" not in line
    data = json.loads(line)
    assert data["level"] == "WARNING"
    assert data["logger"] == "insightflow.test"
    assert data["message"] == "Carga x lista"
    assert data["batch_id"] == str(batch_id)
    assert data["total"] == "1.50"
    assert data["time"].endswith("Z")


def test_an_exception_is_kept_in_the_record():
    try:
        raise ValueError("fallo de prueba")
    except ValueError:
        import sys
        line = JsonFormatter().format(record("Algo falló", exc_info=sys.exc_info()))

    assert "ValueError: fallo de prueba" in json.loads(line)["exception"]


def test_configuring_twice_does_not_duplicate_the_output():
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        configure_logging(level="INFO", fmt="json")
        configure_logging(level="INFO", fmt="json")
        ours = [h for h in root.handlers if getattr(h, "insightflow", False)]
        assert len(ours) == 1
        assert isinstance(ours[0].formatter, JsonFormatter)
    finally:
        root.handlers = before
