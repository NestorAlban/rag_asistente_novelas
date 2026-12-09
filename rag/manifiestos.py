"""Genera manifiestos desde nombres de archivo, sin inferir encabezados internos."""
import json
import re
from pathlib import Path

VOLUME = re.compile(r"\bvol(?:umen)?\.?\s*(\d+(?:[.,]\d+)?)(?![\d.,])", re.I)
RANGE = re.compile(r"\bcap[ií]tulos?\s+(?:del?\s+)?(\d+)\s+(?:al?|hasta|[-–])\s*(\d+)\b", re.I)


def volume_number(value):
	"""Normaliza enteros y decimales para filtros de SQLite y Chroma."""
	import math
	v = float(str(value).replace(',', '.'))
	if not math.isfinite(v) or v <= 0:
		raise ValueError('Volumen debe ser positivo y finito')
	return int(v) if v.is_integer() else v


def prepare(folder, mode, force=False):
	folder = Path(folder).resolve()
	output = folder / 'manifest.json'
	if output.exists() and not force:
		raise ValueError('Ya existe manifest.json. Edítalo o usa --forzar para reemplazarlo (se pierden ajustes manuales).')
	items = []
	unknown = []
	for path in sorted(folder.rglob('*')):
		if not path.is_file() or path.suffix.lower() not in ('.pdf', '.txt'):
			continue
		match = (VOLUME if mode == 'volumen' else RANGE).search(path.stem)
		if not match:
			unknown.append(path.relative_to(folder).as_posix())
			continue
		item = {'ruta': path.relative_to(folder).as_posix()}
		if mode == 'volumen':
			item.update(volumen=volume_number(match[1]), exigir_capitulos=False)
		else:
			a, b = map(int, match.groups())
			if a < 1 or b < a:
				raise ValueError(f'Rango inválido: {path.name}')
			item.update(capitulo_desde=a, capitulo_hasta=b, numeracion_global=True)
		items.append(item)
	if unknown:
		raise ValueError('Archivos sin nombre reconocible: ' + '; '.join(unknown))
	if not items:
		raise ValueError('No se encontraron PDF/TXT reconocibles')
	warnings = []
	if mode == 'volumen':
		items.sort(key=lambda x: (x['volumen'], x['ruta']))
		if len({x['volumen'] for x in items}) != len(items):
			warnings.append('Hay números de volumen repetidos; verifica si son partes o copias.')
	else:
		items.sort(key=lambda x: x['capitulo_desde'])
		for a, b in zip(items, items[1:]):
			if b['capitulo_desde'] <= a['capitulo_hasta']:
				raise ValueError('Rangos de capítulos superpuestos: ' + a['ruta'] + ' / ' + b['ruta'])
			if b['capitulo_desde'] != a['capitulo_hasta'] + 1:
				warnings.append(f"Hueco entre {a['capitulo_hasta']} y {b['capitulo_desde']}")
	output.write_text(json.dumps({'archivos': items}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
	return {'manifest': str(output), 'archivos': len(items), 'advertencias': warnings, 'registros': items}
