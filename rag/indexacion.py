"""Indexación incremental con publicación de una revisión tras terminar todos los lotes."""
import hashlib
import uuid
from . import config, embeddings, vector_store
from .documentos import sections
from .fragmentacion import chunks


def file_hash(path):
	h = hashlib.sha256()
	with path.open('rb') as f:
		for block in iter(lambda: f.read(1024 * 1024), b''):
			h.update(block)
	return h.hexdigest()


def index(db, novel, path, spec, digest, collection, force=False):
	ident = hashlib.sha256(f"{novel['id']}:{spec['ruta']}".encode()).hexdigest()
	hash_value = file_hash(path)
	cfg = config.fingerprint(spec, digest)
	old = db.execute('SELECT * FROM archivo WHERE id=?', (ident,)).fetchone()
	if old and not force and old['hash'] == hash_value and old['config_hash'] == cfg:
		stored = collection.get(where={'revision': old['revision']}, include=[])
		if len(stored['ids']) == old['fragmentos']:
			return 'omitido', old['fragmentos']
		print(f'Advertencia: índice incompleto para {path.name}; reconstruyendo.')
	parsed = sections(path, spec)
	revision = uuid.uuid4().hex
	count = 0
	batch = []
	def flush():
		nonlocal count
		if not batch:
			return
		texts = [x[0] for x in batch]
		metadata = [{**m, 'novela_id':novel['id'], 'archivo_id':ident, 'revision':revision, 'archivo':spec['ruta'], 'idioma':novel['idioma']} for _,m in batch]
		collection.upsert(ids=[f'{revision}_{count+i}' for i in range(len(batch))], documents=texts, metadatas=metadata, embeddings=embeddings.embed(texts))
		count += len(batch)
		batch.clear()
	try:
		for part in chunks(parsed, spec):
			batch.append(part)
			if len(batch) >= config.BATCH:
				flush()
		flush()
		if not count or file_hash(path) != hash_value:
			raise ValueError('Archivo vacío o modificado durante indexación')
		stored = collection.get(where={'revision': revision}, include=[])
		if len(stored['ids']) != count:
			raise ValueError(f'ChromaDB contiene {len(stored["ids"])} de {count} fragmentos esperados')
		with db:
			db.execute('''INSERT INTO archivo(id,novela_id,ruta,hash,config_hash,revision,modelo_digest,fragmentos) VALUES(?,?,?,?,?,?,?,?)
			 ON CONFLICT(id) DO UPDATE SET hash=excluded.hash,config_hash=excluded.config_hash,revision=excluded.revision,modelo_digest=excluded.modelo_digest,fragmentos=excluded.fragmentos,actualizado=CURRENT_TIMESTAMP''', (ident,novel['id'],spec['ruta'],hash_value,cfg,revision,digest,count))
			db.execute('DELETE FROM capitulo WHERE archivo_id=?',(ident,))
			if 'volumen' in spec:
				db.execute('INSERT OR IGNORE INTO volumen VALUES(?,?)',(novel['id'],spec['volumen']))
			for i,s in enumerate(parsed):
				if s.chapter is not None:
					global_num = s.chapter + spec['offset_capitulo'] if 'offset_capitulo' in spec else s.chapter if spec.get('numeracion_global') else None
					db.execute('INSERT INTO capitulo VALUES(?,?,?,?,?,?)',(ident,i,s.chapter,spec.get('volumen'),global_num,s.title))
			db.execute('INSERT INTO historial(novela_id,ruta,accion,detalle) VALUES(?,?,?,?)',(novel['id'],spec['ruta'],'indexado',str(count)))
	except Exception:
		try:
			collection.delete(where={'revision':revision})
		except Exception:
			pass  # Revisión no confirmada queda invisible; limpiar manualmente si falla.
		raise
	if old:
		try:
			previous = collection if old['modelo_digest']==digest else vector_store.collection(old['modelo_digest'], create=False)
			previous.delete(where={'revision':old['revision']})
		except Exception as exc:
			print(f'Advertencia: revisión anterior invisible pero no purgada: {exc}')
	return 'indexado', count
