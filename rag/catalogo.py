"""Registro de novelas y manifiestos explícitos de archivos."""
import json
import math
import re
from pathlib import Path
from . import config
from .numeracion import chapter_number


def register(db, ident, name, folder, language):
	if not re.fullmatch(r'[a-zA-Z0-9_-]+', ident):
		raise ValueError('ID inválido')
	folder = Path(folder or config.DATA / 'documentos' / ident).resolve()
	folder.mkdir(parents=True, exist_ok=True)
	with db:
		db.execute('INSERT INTO novela VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre, carpeta=excluded.carpeta, idioma=excluded.idioma', (ident,name,str(folder),language))


def novel(db, ident):
	row = db.execute('SELECT * FROM novela WHERE id=?',(ident,)).fetchone()
	if row is None:
		raise ValueError(f'Novela no registrada: {ident}')
	return row


def specs(folder, manifest=None, single=None):
	folder = Path(folder).resolve()
	manifest = Path(manifest) if manifest else folder / 'manifest.json'
	if manifest.exists():
		data = json.loads(manifest.read_text(encoding='utf-8-sig'))
		items = data['archivos']
	elif single:
		items = [{'ruta': str(Path(single).resolve().relative_to(folder))}]
	else:
		items = [{'ruta': p.relative_to(folder).as_posix()} for p in sorted(folder.rglob('*')) if p.is_file() and p.suffix.lower() in ('.pdf','.txt')]
	seen = set()
	result = []
	for spec in items:
		path = (folder / spec['ruta']).resolve()
		rel = path.relative_to(folder).as_posix()
		if single and path != Path(single).resolve():
			continue
		if rel in seen:
			raise ValueError(f'Ruta duplicada: {rel}')
		seen.add(rel)
		if 'volumen' in spec:
			v = spec['volumen']
			if type(v) not in (int, float) or not math.isfinite(v) or v <= 0:
				raise ValueError(f'Volumen debe ser numérico positivo: {rel}')
		if 'capitulo' in spec:
			if type(spec['capitulo']) not in (int, float):
				raise ValueError(f'capitulo debe ser numérico: {rel}')
			spec = {**spec, 'capitulo': chapter_number(spec['capitulo'])}
		for key in ('capitulo_desde','capitulo_hasta','offset_capitulo'):
			if key in spec and type(spec[key]) is not int:
				raise ValueError(f'{key} debe ser entero: {rel}')
		if ('capitulo_desde' in spec) != ('capitulo_hasta' in spec) or ('capitulo_desde' in spec and (spec['capitulo_desde'] > spec['capitulo_hasta'] or 'capitulo' in spec)):
			raise ValueError(f'Rango inválido: {rel}')
		result.append((path, {**spec, 'ruta': rel}))
	if single and not result:
		raise ValueError('Archivo no encontrado en manifiesto')
	return result
