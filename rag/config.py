"""Configuración central. Los tamaños se expresan en palabras, no tokens exactos."""
from pathlib import Path
import os
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get('RAG_DATA', ROOT / 'data')).resolve()
DB = DATA / 'catalogo.db'
VECTOR_DB = DATA / 'vector_db'
HOST = os.environ.get('OLLAMA_HOST', 'http://localhost:11434')
EMBED_MODEL = 'bge-m3'
MODEL = 'gemma3:12b'
CHUNK_WORDS = 333
OVERLAP_WORDS = 50
BATCH = 16
TOP_K = 5
NUM_CTX = 8192
NUM_PREDICT = 768
# Presupuesto aproximado en caracteres UTF-8; no equivale a tokens exactos.
CONTEXT_BYTES = 16000
TEMPERATURE = 0.0
PARSER_VERSION = 2
CHAPTER_PATTERN = r'^\s*(?:cap[ií]tulo|chapter)\s+(\d+(?:[.,]\d+)?)(?!\d|[.,]\d)\b[^\n]*$'


def fingerprint(spec, digest):
	"""Identifica configuración y versión real del modelo de embeddings."""
	payload = [PARSER_VERSION, EMBED_MODEL, digest, CHUNK_WORDS, OVERLAP_WORDS, spec]
	return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
