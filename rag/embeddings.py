"""Adaptador Ollama; los modelos se ejecutan en el servidor local."""
from . import config


def client():
	import ollama
	return ollama.Client(host=config.HOST)


def digest():
	for model in client().list().models:
		if model.model in (config.EMBED_MODEL, config.EMBED_MODEL + ':latest'):
			return model.digest
	raise ValueError(f'Modelo no instalado: {config.EMBED_MODEL}')


def embed(texts):
	response = client().embed(model=config.EMBED_MODEL, input=texts, truncate=False)
	if len(response.embeddings) != len(texts):
		raise ValueError('Cantidad inesperada de embeddings')
	return response.embeddings
