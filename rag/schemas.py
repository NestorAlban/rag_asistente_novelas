"""Contrato de salida del modelo generativo."""
from pydantic import BaseModel, ConfigDict


class Answer(BaseModel):
	model_config = ConfigDict(extra='forbid')
	respuesta: str
	informacion_suficiente: bool
	fuentes: list[str]
