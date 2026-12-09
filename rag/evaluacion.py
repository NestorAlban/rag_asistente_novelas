"""Evaluación por referencias esperadas, no por afirmaciones generadas."""
import json
from pathlib import Path
from statistics import mean


def score(hits, expected):
	if not expected: return None,None
	matched=set()
	first=0
	for rank,hit in enumerate(hits,1):
		for i,ref in enumerate(expected):
			if all(hit['metadata'].get(k)==v for k,v in ref.items()):
				matched.add(i)
				first=first or rank
	return len(matched)/len(expected), 1/first if first else 0


def evaluate(db,args,query):
	cases=json.loads(Path(args.archivo).read_text(encoding='utf-8-sig'))
	results=[]
	for case in cases:
		result=query(db,args,case['pregunta'])
		recall,mrr=score(result['fragmentos'],case.get('referencias_esperadas',[]))
		result.update(recall_referencias=recall,reciprocal_rank=mrr,abstencion_correcta=(not result['informacion_suficiente'])==case['espera_abstencion'] if 'espera_abstencion' in case else None)
		results.append(result)
	metrics={k:mean(values) if (values:=[r[k] for r in results if r[k] is not None]) else None for k in ('recall_referencias','reciprocal_rank','abstencion_correcta','recuperacion_s','generacion_s')}
	return {'metricas':metrics,'casos':results}
