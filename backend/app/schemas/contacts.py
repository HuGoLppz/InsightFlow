"""Formato de las listas de correos en la API (D107): solo cuántos hay. Los correos van en el
archivo, nunca en una respuesta que se pueda guardar."""

from pydantic import BaseModel, ConfigDict


class ContactsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customers: int
    with_email: int
    without_email: int
    addresses: int                      # Correos distintos: las líneas del archivo.
