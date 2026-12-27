"""El periodo de prueba en la API (D94)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TrialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ends_at: datetime
    days_left: int      # 0: ya ha acabado, y solo se puede consultar.
