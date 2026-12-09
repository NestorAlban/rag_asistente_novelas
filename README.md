# RAG asistente de novelas

Proyecto didáctico local, sin LangChain: PDF/TXT → secciones → fragmentos → Ollama/BGE-M3 → ChromaDB → recuperación → Gemma → respuesta con fuentes. SQLite registra novelas, archivos, volúmenes, capítulos e historial. Una colección compartida por versión del modelo de embeddings. No ejecutar procesos de indexación y consulta simultáneos; no hay bloqueo entre procesos.

## Instalación (Git Bash)

Recomendado Python 3.11 o 3.12. Ollama debe estar instalado y activo.

```bash
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
ollama list
ollama pull bge-m3
ollama pull gemma3:12b
```

Si la activación está bloqueada, usar `.\.venv\Scripts\python.exe` en vez de `python`. Si Ollama no está activo, ejecutar `ollama serve` en otra terminal. El código usa localhost por defecto; `OLLAMA_HOST` y `RAG_DATA` son configurables. Las descargas e instalación inicial requieren internet; inferencia e indexación local no.

## Primera prueba reproducible

```bash
python cli.py registrar --id demo --nombre "Historia de prueba" --carpeta examples/demo
python cli.py inspeccionar --novela demo
python cli.py indexar --novela demo
python cli.py estado --novela demo
python cli.py buscar --novela demo --texto "mapa de cobre"
python cli.py preguntar --novela demo --texto "¿Quién vendió la brújula?"
python cli.py preguntar --novela demo --hasta-capitulo 2 --texto "¿Quién era la guardiana del jardín?"
python cli.py evaluar --novela demo --archivo tests/preguntas.json
```

La prueba de spoilers debería abstenerse, pero la generación no es una garantía matemática. Las fuentes sí quedan restringidas al filtro. Las preguntas de prueba pertenecen únicamente a la historia ficticia incluida.

## Tus tres novelas

```bash
python cli.py registrar --id novela01 --nombre "Novela 1"
python cli.py registrar --id novela02 --nombre "Novela 2"
python cli.py registrar --id novela03 --nombre "Novela 3"
Copy-Item examples/manifests/novela01.json data/documentos/novela01/manifest.json
Copy-Item examples/manifests/novela02.json data/documentos/novela02/manifest.json
Copy-Item examples/manifests/novela03.json data/documentos/novela03/manifest.json
```

Copia los archivos reales a las carpetas respectivas. Los manifiestos son plantillas: cambia nombres, extensiones y metadatos para coincidir con tus archivos. El manifiesto puede empezar con un solo archivo; añade los demás después. Si no hay manifiesto se descubren PDF/TXT recursivamente, sin inferir volumen ni numeración global de los nombres. Un manifiesto explícito tiene precedencia. Los archivos ausentes generan error de indexación; no se borran revisiones anteriores automáticamente.

Ejemplo de archivo con 100 capítulos:

```json
{
	"archivos": [
		{
			"ruta": "capitulos_001_100.txt",
			"capitulo_desde": 1,
			"capitulo_hasta": 100,
			"numeracion_global": true
		}
	]
}
```

El patrón predeterminado detecta líneas independientes `Capítulo 1`, `Chapter 1`, con título opcional. Si el encabezado real difiere, define `patron_capitulo` en ese registro (expresión regular con un grupo de captura numérico). Ejemplo JSON: `"patron_capitulo": "^\\s*Cap\\.\\s*(\\d+).*?$"`. Los rangos se verifican estrictamente; si hay índice duplicado o numeración no reconocida, corrige el texto o patrón antes de indexar. No se soporta OCR, EPUB, capítulos romanos ni detección automática de índices. Un PDF parcialmente escaneado puede perder páginas de texto. Los números de página son físicos del PDF, no los impresos. TXT no tiene página. El encabezado se conserva como metadato; no se incluye como texto del fragmento.

Para volúmenes con numeración reiniciada: `{"ruta":"volumen_02.pdf","volumen":2,"offset_capitulo":12,"exigir_capitulos":true}` supone que el capítulo 1 del volumen es el capítulo global 13. Determina el offset real. Si la numeración ya es continua usa `numeracion_global:true`. Si no se conoce, omite ambos; los fragmentos sin capítulo global quedan excluidos de filtros de rango y spoilers. Para un archivo por capítulo usa `capitulo: 5` (y `numeracion_global:true` si aplica). No se inventan capítulos. El título y número de novela son independientes de los archivos.

```bash
python cli.py inspeccionar --novela novela02
python cli.py indexar --novela novela02 --archivo data/documentos/novela02/capitulos_001_100.txt
python cli.py indexar --novela novela02
python cli.py actualizar --novela novela02
python cli.py documentos --novela novela02
python cli.py estado --novela novela02
python cli.py preguntar --novela novela02 --capitulo-desde 100 --capitulo-hasta 200 --texto "¿Qué habilidades aprendió?"
python cli.py preguntar --novela novela01 --volumen 5 --texto "¿Qué ocurrió en la batalla?"
python cli.py preguntar --novelas novela01 novela03 --texto "¿Cómo funcionan los sistemas de magia?"
python cli.py chat --novela novela02 --hasta-capitulo 150
python cli.py eliminar --novela novela02 --archivo capitulos_001_100.txt --confirmar
```

`chat` realiza consultas independientes (sin historial en el prompt). `eliminar` usa ruta relativa al catálogo, no borra el original; si el archivo sigue en el manifiesto, una actualización lo indexará nuevamente. `--forzar` reindexa incluso sin cambios. `--manifest` permite usar una plantilla externa. Para que `actualizar` la reutilice automáticamente, cópiala como `manifest.json` dentro de la carpeta registrada. No hay eliminación automática por archivo ausente. `--top-k` se aplica por novela; el contexto tiene un presupuesto compartido. `--modelo` cambia solo el generador. Los resultados de preguntas y evaluaciones se guardan en JSON en `data/resultados` o `--salida`.

## Diseño y decisiones

- `rag/config.py`: parámetros editables; 333 palabras, overlap 50, lotes 16, top-k 5, contexto 8192. 333 palabras ≈500 tokens para el supuesto de 1.5 tokens/palabra; no es tokenización exacta. El chunking no cruza capítulos y conserva las páginas, pero no intenta respetar todos los límites de párrafo. No apropiado sin ajustes para idiomas sin espacios. Ollama rechaza embeddings truncados. El presupuesto del generador se aproxima por bytes, no es garantía de no truncamiento.
- `documentos.py`, `fragmentacion.py`: extracción y secciones.
- `database.py`, `catalogo.py`: catálogo y manifiesto. `volumen` es registro de volúmenes conocidos; no se purga al eliminar archivos. `capitulo` representa una sección de un archivo, no un catálogo global deduplicado.
- `indexacion.py`: SHA-256 y fingerprint de configuración/modelo, procesamiento por lotes y revisiones. Si falla una revisión, la anterior sigue activa. Si el proceso muere antes de limpiar, pueden quedar vectores huérfanos invisibles. No hay recuperación física automática. Duplicados se detectan por ruta y hash para esa ruta, no por contenido entre rutas distintas (pueden ser ediciones válidas). Una copia idéntica en otro archivo puede duplicar resultados. Se usa una colección distinta por digest de embeddings para evitar mezclar espacios; reindexar todas las novelas seleccionadas al cambiar modelo. Cambiar fragmentación requiere actualizar todos los archivos para consistencia.
- `retrieval.py`: distancia coseno (menor es más cercano; no es probabilidad), filtros SQLite/ChromaDB y top-k por novela en comparaciones. Sin umbral universal: debe calibrarse con casos reales.
- `generator.py`, `schemas.py`: JSON estructurado, citas restringidas al contexto enviado. La validación verifica identificadores, no que cada afirmación esté respaldada. Puede haber alucinaciones o citas semánticamente incorrectas; revisar el texto de fuentes. No usar como garantía absoluta contra spoilers. No hay memoria conversacional.
- `evaluacion.py`: recall de referencias anotadas y rango recíproco, abstención y latencias. Si se anotan capítulos en vez de fragmentos exactos, la métrica es recall de capítulos, no Recall@K de fragmentos. Evaluar fidelidad y exactitud de la respuesta manualmente; las referencias son candidatos, no prueba de verdad.

## Estimación del corpus

Con 25 × 63 038, 8 × 210 096 y 12 × 43 839: 3 782 786 palabras. A 1.5 tokens/palabra ≈5.67 millones de tokens. En una ventana continua de 333 palabras con stride 283: aproximadamente 13 367 fragmentos, antes de cortes de capítulo. Vectores float32 de 1024 dimensiones ≈52.2 MiB sin índices ni texto. A 10 fragmentos/s, unos 22 minutos de embeddings (hipótesis, no benchmark). Mide con un archivo real. Las revisiones, índices, textos y archivos consumen espacio adicional. El proyecto no carga toda la biblioteca en el contexto de Gemma.

## Pruebas

```bash
python -m unittest discover -s tests -v
```

Pruebas unitarias locales con SQLite y un doble de prueba para Chroma/Ollama, sin servicio. La demo CLI anterior es la prueba de integración real que debe ejecutarse con Ollama y Chroma instalados. Para evaluar tus novelas, copia y modifica `tests/preguntas.json` con referencias verificadas (por ejemplo `novela_id`, `capitulo_global`, `volumen`).

Fuera de esta versión: búsqueda híbrida, reranking, resúmenes jerárquicos, grafos, interfaz web, EPUB/OCR, sincronización concurrente y evaluación automática de fidelidad. Consultas que abarcan toda una saga pueden requerir varias recuperaciones y no quedan resueltas de forma exhaustiva por top-k.

Referencias de API: https://cookbook.chromadb.dev/core/collections/ y https://github.com/ollama/ollama/blob/main/docs/api.md .
