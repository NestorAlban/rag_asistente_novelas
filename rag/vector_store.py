"""Una colección por versión del modelo para no mezclar espacios vectoriales."""
import hashlib
from . import config


def collection(digest, create=True):
	import chromadb
	from chromadb.config import Settings
	name = 'novelas_' + hashlib.sha256((config.EMBED_MODEL + ':' + digest).encode()).hexdigest()[:24]
	client = chromadb.PersistentClient(path=str(config.VECTOR_DB), settings=Settings(anonymized_telemetry=False))
	if create:
		return client.get_or_create_collection(name=name, embedding_function=None, configuration={'hnsw': {'space': 'cosine'}})
	return client.get_collection(name=name, embedding_function=None)


def conjunction(clauses):
	return clauses[0] if len(clauses) == 1 else {'$and': clauses}
