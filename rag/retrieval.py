"""Búsqueda semántica filtrada por revisiones vigentes y progreso de lectura."""
from . import embeddings, vector_store


def search(db, question, novels, top_k=5, volume=None, start=None, end=None, digest=None):
	if not question.strip() or not 1 <= top_k <= 50:
		raise ValueError('Pregunta vacía o top-k fuera de 1–50')
	if start is not None and end is not None and start > end:
		raise ValueError('Rango invertido')
	digest = digest or embeddings.digest()
	rows = db.execute('SELECT novela_id,revision,modelo_digest FROM archivo').fetchall()
	selected = [r for r in rows if r['novela_id'] in novels]
	missing = [n for n in novels if not any(r['novela_id'] == n for r in selected)]
	if missing:
		raise ValueError('Novelas sin indexar: ' + ', '.join(missing) + '. Ejecuta indexar primero.')
	if any(r['modelo_digest'] != digest for r in selected):
		raise ValueError('Hay archivos con otro modelo de embeddings; actualiza las novelas seleccionadas.')
	collection = vector_store.collection(digest, create=False)
	vector = embeddings.embed([question])[0]
	results = []
	# Recuperación balanceada: top-k por novela en comparaciones.
	for novel in novels:
		revisions = [r['revision'] for r in selected if r['novela_id']==novel]
		if not revisions:
			continue
		
		revision_filter = {'revision': revisions[0]} if len(revisions) == 1 else {'revision': {'$in': revisions}}
		stored = collection.get(where=revision_filter, include=[])
		if not stored['ids']:
			raise ValueError(f'Índice vectorial vacío para {novel}. Ejecuta indexar --novela {novel} --forzar.')
		clauses = [revision_filter]
		if volume is not None:
			clauses.append({'volumen':volume})
		if start is not None:
			clauses.append({'capitulo_global':{'$gte':start}})
		if end is not None:
			clauses.append({'capitulo_global':{'$lte':end}})
		res = collection.query(query_embeddings=[vector], n_results=top_k, where=vector_store.conjunction(clauses), include=['documents','metadatas','distances'])
		if not res['ids'][0] and volume is None and start is None and end is None:
			raise RuntimeError(f'ChromaDB contiene vectores de {novel}, pero query no devolvió resultados. Revisa versiones y ejecuta diagnosticar.')
		for ident,text,meta,distance in zip(res['ids'][0],res['documents'][0],res['metadatas'][0],res['distances'][0]):
			results.append({'id':ident,'texto':text,'metadata':meta,'distancia':distance})
	return sorted(results,key=lambda r:r['distancia']) if len(novels)==1 else results
