"""Diagnóstico de consistencia entre catálogo y vectores, sin modificar datos."""
from . import config, catalogo, embeddings, vector_store


def diagnose(db, novel):
	catalogo.novel(db, novel)
	rows = db.execute('SELECT * FROM archivo WHERE novela_id=?', (novel,)).fetchall()
	out = {'catalogo': str(config.DB), 'vector_db': str(config.VECTOR_DB), 'novela': novel, 'archivos': []}
	try:
		from importlib.metadata import version
		out['versiones'] = {p: version(p) for p in ('chromadb', 'ollama')}
		out['modelo_digest_actual'] = embeddings.digest()
	except Exception as exc:
		out['error_modelo'] = str(exc)
	for row in rows:
		item = {'ruta': row['ruta'], 'revision': row['revision'], 'esperados': row['fragmentos'], 'digest': row['modelo_digest']}
		try:
			col = vector_store.collection(row['modelo_digest'], create=False)
			item['coleccion_total'] = col.count()
			res = col.get(where={'revision': row['revision']}, include=[])
			item['encontrados'] = len(res['ids'])
			if res['ids'] and row['modelo_digest'] == out.get('modelo_digest_actual'):
				vec = embeddings.embed(['¿Quién vendió la brújula?'])[0]
				for name, filt in [('sin_filtro', None), ('igualdad', {'revision': row['revision']}), ('in', {'revision': {'$in': [row['revision']]}})]:
					try:
						kwargs = {'where': filt} if filt else {}
						r = col.query(query_embeddings=[vec], n_results=min(3, col.count()), include=['distances'], **kwargs)
						item[name] = {'ids': r['ids'][0], 'distancias': r['distances'][0]}
					except Exception as exc:
						item[name] = {'error': str(exc)}
		except Exception as exc:
			item['error'] = str(exc)
		out['archivos'].append(item)
	return out
