"""Formato de la suscripción al informe por correo (D90)."""

from pydantic import BaseModel, Field

from app.models import ReportFrequency


class SubscriptionIn(BaseModel):
    frequency: ReportFrequency | None       # Vacío: no recibirlo.


class SubscriptionOut(BaseModel):
    # False sin correo configurado (D59) y en la cuenta compartida (D66): no se ofrece.
    available: bool
    frequency: ReportFrequency | None
    email: str


class UnsubscribeIn(BaseModel):
    token: str = Field(min_length=1, max_length=200)


class UnsubscribeInfoOut(BaseModel):
    company: str
    frequency: ReportFrequency | None = None
    alerts: bool | None = None      # Es de los avisos (D144), que no tienen frecuencia.
    # El informe a medida del que llega el Excel (D113); vacío, el informe del mes (D90).
    report: str | None = None
