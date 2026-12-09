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

## Biblioteca real: registro y carga

Ejecuta desde la raíz del proyecto, con tu entorno virtual activo. Se usan IDs estables, sin espacios; los nombres visibles pueden contener espacios. `registrar` crea las carpetas si no existen.

```bash
python cli.py registrar --id dxd --nombre "HighSchool DxD"
python cli.py registrar --id slr --nombre "Second Life Ranker"
python cli.py registrar --id tbate --nombre "The Beginning After the End"
```

Copia tus PDF originales (sin renombrarlos) así:

```text
data/documentos/
  dxd/
    HighSchool DXD Volumen 02.pdf
    HighSchool DxD Volumen 12.5.pdf
    HighSchool DxD Volumen 20.pdf
  slr/
    Second Life Ranker Capítulos del 01 al 100.pdf
    Second Life Ranker Capítulos del 101 al 200.pdf
    Second Life Ranker Capítulos del 501 al 600.pdf
    Second Life Ranker Capítulos del 701 al 800 Final.pdf
  tbate/
    The Beginning After the End vol 1.pdf
    The Beginning After the End vol 5.pdf
    The Beginning After the End vol 8.5 libro extra.pdf
    The Beginning After the End vol 12.pdf
```

Si el último archivo realmente carece de extensión, verifica que sea PDF antes de agregar `.pdf` (Windows puede ocultar extensiones). Puedes usar carpetas externas con `registrar --carpeta "D:/Biblioteca/Novela"`. No copies documentos a `vector_db`.

```bash
python cli.py preparar-manifest --novela dxd --modo volumen
python cli.py preparar-manifest --novela slr --modo rango
python cli.py preparar-manifest --novela tbate --modo volumen
```

Cada comando crea `manifest.json` en la carpeta registrada usando los nombres reales. Acepta mayúsculas/minúsculas y volúmenes decimales. El modo rango reconoce los rangos indicados en los nombres y exige que los capítulos internos coincidan exactamente. Rechaza rangos superpuestos y avisa si existen huecos. No comprueba que se hayan incluido todos los 800 capítulos: revisa que los extremos sean 1 y 800. El modo volumen no inventa numeración global y permite capítulos no detectados. Si los encabezados son incorrectos o repetidos, ajusta el patrón antes de indexar. Los PDF y TXT sin nombre reconocible provocan error para evitar omisiones silenciosas. Un manifiesto existente no se sobreescribe salvo `--forzar`, que reemplaza también ajustes manuales. Para agregar archivos, edita el manifiesto o regénéralo y conserva tus ajustes.

Primero inspecciona y prueba un archivo por novela:

```bash
python cli.py inspeccionar --novela dxd --archivo "data/documentos/dxd/HighSchool DXD Volumen 02.pdf"
python cli.py inspeccionar --novela slr --archivo "data/documentos/slr/Second Life Ranker Capítulos del 01 al 100.pdf"
python cli.py inspeccionar --novela tbate --archivo "data/documentos/tbate/The Beginning After the End vol 1.pdf"
python cli.py indexar --novela dxd --archivo "data/documentos/dxd/HighSchool DXD Volumen 02.pdf"
python cli.py indexar --novela slr --archivo "data/documentos/slr/Second Life Ranker Capítulos del 01 al 100.pdf"
python cli.py indexar --novela tbate --archivo "data/documentos/tbate/The Beginning After the End vol 1.pdf"
```

Si la inspección falla, no fuerces la indexación: revisa la extracción PDF, el índice duplicado o `patron_capitulo`. Si las pruebas de recuperación son adecuadas, indexa el resto:

```bash
python cli.py indexar --novela dxd
python cli.py indexar --novela slr
python cli.py indexar --novela tbate
python cli.py estado --novela slr
python cli.py preguntar --novela dxd --volumen 12.5 --texto "¿Qué eventos se describen en este volumen?"
python cli.py preguntar --novela slr --hasta-capitulo 100 --texto "¿Qué se sabe del protagonista?"
python cli.py preguntar --novela tbate --texto "¿Cómo funciona la magia?"
python cli.py preguntar --novelas dxd tbate --texto "¿En qué se diferencian sus sistemas de poder?"
```

La consulta solo cubre archivos indexados; un filtro por volumen no cargado puede devolver cero fragmentos. `--archivo` de inspección/indexación es una ruta desde la raíz (o absoluta), mientras que `eliminar --archivo` exige la ruta relativa a la carpeta de la novela. Los filtros de capítulo usan exclusivamente numeración global; en DxD y TBATE no la suponemos. SQLite admite valores reales en columnas con afinidad INTEGER y ChromaDB admite metadatos numéricos; no se requiere migración del catálogo para 12.5 u 8.5. Los registros anteriores se conservan. No se requiere reindexar la demo por este parche.

### Reutilizar con otras novelas

Registra un ID nuevo y una carpeta, usa el modo de manifiesto que corresponda o redacta `manifest.json` manualmente si el nombre no indica volumen/rango. Sin manifiesto se descubren PDF/TXT recursivamente, sin inferir volumen ni numeración global. Las plantillas anteriores de `examples/manifests` siguen siendo válidas. Los archivos ausentes no se eliminan automáticamente del índice.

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

## Depuración en VS Code

El archivo `.vscode/launch.json` incluye configuraciones generales con inputs reutilizables. Selecciona el intérprete de tu `venv` con Python: Select Interpreter y usa F5. Elige un ID (`demo`, `dxd`, `slr`, `tbate` o cualquier otro registrado). Introduce textos y rutas sin comillas adicionales; cada argumento del array ya es independiente. El modo CLI personalizado usa `pickArgs`. No se fija una ruta de intérprete para mantener portabilidad.

| Configuraciones | Uso                                                       |
| --------------- | --------------------------------------------------------- |
| 00–03           | CLI libre, registro, catálogo y manifiesto                |
| 04–08           | Inspección e indexación total o individual, actualización |
| 09–11           | Estado, documentos y diagnóstico                          |
| 12–17           | Búsqueda, generación, filtros y comparación               |
| 18–20           | Chat, evaluación y pruebas unitarias                      |
| 21              | Reindexación forzada de un archivo                        |

Los valores por defecto corresponden a la demo; cambia los inputs al usar otra novela. Para evaluar una novela real, crea un JSON propio copiando el esquema de `tests/preguntas.json`. No se incluye una configuración destructiva de eliminación; usa CLI personalizado con confirmación explícita. Para consultas con parámetros adicionales usa la CLI libre o combina flags en terminal. `diagnosticar` puede ser lento con muchos archivos, pues consulta embeddings por archivo; úsalo ante inconsistencias, no como requisito de cada consulta.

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

### Capítulos decimales (lector v2)

El lector conserva `Capítulo 000` como 0 y `Capítulo 014.5` como 14.5. El catálogo SQLite y los metadatos vectoriales conservan números decimales sin migración SQL. Los filtros globales de la CLI admiten decimales. En manifiestos de rango entero se exigen todos los capítulos enteros declarados; se permiten extras decimales dentro de los límites, pero no fuera de ellos. Los patrones personalizados deben capturar también la parte decimal.

Para TBATE, inspecciona primero el volumen 1. Si confirmas que la numeración es global, declara `"numeracion_global": true` en el registro correspondiente del manifiesto. No se infiere para otros volúmenes. `--hasta-capitulo 14` excluye 14.5. El cambio de versión del lector provoca reindexación incremental al ejecutar `actualizar` o `indexar`, incluso para archivos previamente válidos. No borres las bases de datos. Portadas, índices y encabezados decorativos no se limpian automáticamente en este parche.
