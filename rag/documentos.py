"""Lectura de PDF/TXT y detección estricta de capítulos por encabezados."""
from dataclasses import dataclass
from pathlib import Path
import re
from .config import CHAPTER_PATTERN
from .numeracion import chapter_number


@dataclass
class Section:
	chapter: int | float | None
	title: str
	parts: list[tuple[int | None, str]]


def pages(path: Path):
	if path.suffix.lower() == '.pdf':
		from pypdf import PdfReader
		for i, page in enumerate(PdfReader(path).pages, 1):
			yield i, page.extract_text() or ''
	elif path.suffix.lower() == '.txt':
		yield None, path.read_text(encoding='utf-8-sig')
	else:
		raise ValueError(f'Formato no soportado: {path.suffix}')


def sections(path, spec):
	"""Conserva páginas físicas del PDF; no inventa capítulos no detectados."""
	pattern = re.compile(spec.get('patron_capitulo', CHAPTER_PATTERN), re.I)
	if pattern.groups < 1:
		raise ValueError('El patrón necesita un grupo de captura para el número.')
	fixed = spec.get('capitulo')
	current = Section(fixed, '', [])
	out = []
	for page, text in pages(path):
		buf = []
		for line in text.splitlines():
			match = pattern.fullmatch(line) if fixed is None else None
			if match:
				if buf:
					current.parts.append((page, '\n'.join(buf)))
					buf = []
				if current.parts or current.chapter is not None:
					out.append(current)
				current = Section(chapter_number(match.group(1)), line.strip(), [])
			else:
				buf.append(line)
		if buf:
			current.parts.append((page, '\n'.join(buf)))
	if current.parts or current.chapter is not None:
		out.append(current)
	numbers = [s.chapter for s in out if s.chapter is not None]

	if len(numbers) != len(set(numbers)) or numbers != sorted(numbers):
		raise ValueError(f'{path.name}: capítulos repetidos o fuera de orden; revisar índice/patrón. Detectados: {numbers}.')
	if 'capitulo_desde' in spec:
		expected = list(range(spec['capitulo_desde'], spec['capitulo_hasta'] + 1))
		if [n for n in numbers if isinstance(n, int)] != expected or any(n < expected[0] or n > expected[-1] for n in numbers):
			raise ValueError(f'{path.name}: esperado {expected[0]}–{expected[-1]}, detectados {numbers}. Ajusta el patrón.')
	if spec.get('exigir_capitulos') and not numbers:
		raise ValueError(f'{path.name}: no se detectaron capítulos.')
	if not any(text.strip() for s in out for _, text in s.parts):
		raise ValueError(f'{path.name}: no contiene texto extraíble; OCR no incluido.')
	if any(s.chapter is not None and not any(t.strip() for _, t in s.parts) for s in out):
		raise ValueError(f'{path.name}: capítulo sin contenido; revisar extracción.')
	return out
