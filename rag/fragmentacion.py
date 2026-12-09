"""Ventanas de palabras con superposición, sin cruzar capítulos."""
import re
from . import config


def chunks(sections, spec):
	if not 0 <= config.OVERLAP_WORDS < config.CHUNK_WORDS:
		raise ValueError('Overlap inválido')
	for section_index, section in enumerate(sections):
		words = [(w, page) for page, text in section.parts for w in re.findall(r'\S+', text)]
		start = 0
		index = 0
		while start < len(words):
			part = words[start:start + config.CHUNK_WORDS]
			page_numbers = [p for _, p in part if p is not None]
			meta = {'seccion': section_index, 'fragmento': index + 1}
			if 'volumen' in spec:
				meta['volumen'] = spec['volumen']
			if section.chapter is not None:
				meta['capitulo'] = section.chapter
				# Solo marcar como global cuando se declara numeración continua o un offset.
				if 'offset_capitulo' in spec:
					meta['capitulo_global'] = section.chapter + spec['offset_capitulo']
				elif spec.get('numeracion_global'):
					meta['capitulo_global'] = section.chapter
				if section.title:
					meta['capitulo_titulo'] = section.title
			if page_numbers:
				meta.update(pagina_inicio=min(page_numbers), pagina_fin=max(page_numbers))
			yield ' '.join(w for w, _ in part), meta
			if start + len(part) == len(words):
				break
			start += config.CHUNK_WORDS - config.OVERLAP_WORDS
			index += 1
