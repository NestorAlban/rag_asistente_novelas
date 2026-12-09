"""CLI del asistente RAG local."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sys
import time
from datetime import datetime, timezone
from rag.numeracion import chapter_number
from rag import config, database, catalogo, embeddings, vector_store, indexacion, retrieval, manifiestos


def emit(value):
	print(json.dumps(value,ensure_ascii=False,indent=2))


def selection(args, db):
	ids = args.novelas or ([args.novela] if args.novela else [])
	if not ids:
		raise ValueError('Selecciona --novela o --novelas explícitamente.')
	for ident in ids:
		catalogo.novel(db,ident)
	return list(dict.fromkeys(ids))


def query(db,args,question,generate=True):
	ids = selection(args,db)
	end = args.capitulo_hasta
	if args.hasta_capitulo is not None:
		end = min(end,args.hasta_capitulo) if end is not None else args.hasta_capitulo
	t0 = time.perf_counter()
	hits = retrieval.search(db,question,ids,args.top_k,args.volumen,args.capitulo_desde,end)
	elapsed = time.perf_counter()-t0
	result = {'pregunta':question,'novelas':ids,'recuperacion_s':round(elapsed,3),'fragmentos':hits}
	if generate:
		from rag.generator import generate as answer
		t0 = time.perf_counter()
		result.update(answer(question,hits,args.modelo))
		result.update(modelo=args.modelo,generacion_s=round(time.perf_counter()-t0,3))
	return result


def save(value,path=None):
	path = Path(path) if path else config.DATA/'resultados'/f'{datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")}.json'
	path.parent.mkdir(parents=True,exist_ok=True)
	path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
	return str(path)


def parser():
	p = argparse.ArgumentParser(description=__doc__)
	sub = p.add_subparsers(dest='comando',required=True)
	r = sub.add_parser('registrar')
	r.add_argument('--id',required=True)
	r.add_argument('--nombre',required=True)
	r.add_argument('--carpeta')
	r.add_argument('--idioma',default='es')
	sub.add_parser('novelas')
	r=sub.add_parser('preparar-manifest')
	r.add_argument('--novela',required=True)
	r.add_argument('--modo',choices=['volumen','rango'],required=True)
	r.add_argument('--forzar',action='store_true')
	for command in ('indexar','actualizar','inspeccionar'):
		r=sub.add_parser(command)
		r.add_argument('--novela',required=True)
		r.add_argument('--carpeta')
		r.add_argument('--archivo')
		r.add_argument('--manifest')
		r.add_argument('--forzar',action='store_true')
	for command in ('documentos','estado','eliminar','diagnosticar'):
		r=sub.add_parser(command)
		r.add_argument('--novela',required=True)
		if command=='eliminar':
			r.add_argument('--archivo',required=True)
			r.add_argument('--confirmar',action='store_true')
	for command in ('buscar','preguntar','chat','evaluar'):
		r=sub.add_parser(command)
		g=r.add_mutually_exclusive_group(required=True)
		g.add_argument('--novela')
		g.add_argument('--novelas',nargs='+')
		r.add_argument('--volumen',type=manifiestos.volume_number)
		r.add_argument('--capitulo-desde',type=chapter_number)
		r.add_argument('--capitulo-hasta',type=chapter_number)
		r.add_argument('--hasta-capitulo',type=chapter_number)
		r.add_argument('--top-k',type=int,default=config.TOP_K)
		r.add_argument('--modelo',default=config.MODEL)
		r.add_argument('--salida')
		if command in ('buscar','preguntar'): r.add_argument('--texto',required=True)
		if command=='evaluar': r.add_argument('--archivo',required=True)
	return p


def main():
	args=parser().parse_args()
	with closing(database.connect()) as db:
		cmd=args.comando
		if cmd=='registrar':
			catalogo.register(db,args.id,args.nombre,args.carpeta,args.idioma)
			print('Novela registrada.')
		elif cmd=='preparar-manifest':
			emit(manifiestos.prepare(catalogo.novel(db,args.novela)['carpeta'],args.modo,args.forzar))
		elif cmd=='novelas': 
			emit([dict(r) for r in db.execute('SELECT * FROM novela')])
		elif cmd in ('indexar','actualizar','inspeccionar'):
			novel=catalogo.novel(db,args.novela)
			folder=Path(novel['carpeta'])
			if args.carpeta and Path(args.carpeta).resolve()!=folder.resolve(): raise ValueError('La carpeta debe coincidir con la registrada.')
			items=catalogo.specs(folder,args.manifest,args.archivo)
			if not items: 
				raise ValueError('No se encontraron documentos.')
			if cmd=='inspeccionar':
				from rag.documentos import sections
				from rag.fragmentacion import chunks
				for path,spec in items:
					parsed=sections(path,spec)
					emit({'archivo':spec['ruta'],'capitulos':[s.chapter for s in parsed if s.chapter is not None],'fragmentos':sum(1 for _ in chunks(parsed,spec))})
				return
			digest=embeddings.digest()
			col=vector_store.collection(digest)
			failures=0
			for i,(path,spec) in enumerate(items,1):
				try:
					t0=time.perf_counter()
					status,count=indexacion.index(db,novel,path,spec,digest,col,args.forzar)
					print(f'[{i}/{len(items)}] {path.name}: {status}, {count} fragmentos ({time.perf_counter()-t0:.1f}s)',flush=True)
				except Exception as exc:
					failures+=1
					print(f'ERROR {path.name}: {exc}',file=sys.stderr)
					with db: db.execute('INSERT INTO historial(novela_id,ruta,accion,detalle) VALUES(?,?,?,?)',(novel['id'],spec['ruta'],'error',str(exc)))
			if failures: raise ValueError(f'{failures} archivo(s) fallaron; las revisiones anteriores se conservan.')
		elif cmd=='diagnosticar':
			from rag.diagnostico import diagnose
			emit(diagnose(db,args.novela))
		elif cmd in ('documentos','estado'):
			catalogo.novel(db,args.novela)
			rows=[dict(r) for r in db.execute('SELECT * FROM archivo WHERE novela_id=? ORDER BY ruta',(args.novela,))]
			if cmd=='documentos': emit(rows)
			else: emit({'archivos':len(rows),'fragmentos':sum(r['fragmentos'] for r in rows),'capitulos_detectados':db.execute('SELECT COUNT(*) FROM capitulo c JOIN archivo a ON a.id=c.archivo_id WHERE a.novela_id=?',(args.novela,)).fetchone()[0],'historial':[dict(r) for r in db.execute('SELECT * FROM historial WHERE novela_id=? ORDER BY id DESC LIMIT 20',(args.novela,))]})
		elif cmd=='eliminar':
			if not args.confirmar: raise ValueError('Usa --confirmar para eliminar del índice (no borra el archivo original).')
			row=db.execute('SELECT * FROM archivo WHERE novela_id=? AND ruta=?',(args.novela,args.archivo)).fetchone()
			if not row: raise ValueError('Archivo no indexado.')
			with db:
				db.execute('DELETE FROM archivo WHERE id=?',(row['id'],))
				db.execute('INSERT INTO historial(novela_id,ruta,accion) VALUES(?,?,?)',(args.novela,args.archivo,'eliminado'))
			try: vector_store.collection(row['modelo_digest'],False).delete(where={'revision':row['revision']})
			except Exception as exc: print(f'Advertencia: fragmentos invisibles, purga pendiente: {exc}')
			print('Eliminado del índice.')
		elif cmd in ('buscar','preguntar'):
			result=query(db,args,args.texto,cmd=='preguntar')
			emit(result)
			if cmd=='preguntar' or args.salida: print('Guardado:',save(result,args.salida))
		elif cmd=='chat':
			print('Consultas independientes. Escribe salir para terminar.')
			while True:
				try: text=input('Pregunta: ').strip()
				except EOFError: break
				if text.lower()=='salir': break
				if text:
					result=query(db,args,text)
					emit(result)
					save(result)
		elif cmd=='evaluar':
			from rag.evaluacion import evaluate
			result=evaluate(db,args,query)
			emit(result)
			print('Guardado:',save(result,args.salida))


if __name__=='__main__':
	try:
		main()
	except (Exception,KeyboardInterrupt) as exc:
		print(f'Error: {exc}',file=sys.stderr)
		sys.exit(1)
