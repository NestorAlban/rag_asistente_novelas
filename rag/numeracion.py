"""Normalización de números de capítulo para manifiestos, encabezados y CLI."""
import math
import re


def chapter_number(value):
	"""Admite cero, enteros y decimales no negativos, sin truncarlos."""
	text = str(value).replace(',', '.')
	if not re.fullmatch(r'\d+(?:\.\d+)?', text):
		raise ValueError(f'Número de capítulo inválido: {value}')
	number = float(text)
	if not math.isfinite(number):
		raise ValueError(f'Número de capítulo no finito: {value}')
	return int(number) if number.is_integer() else number
