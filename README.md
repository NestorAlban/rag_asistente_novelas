# Asistente RAG local para novelas

Proyecto de aprendizaje de **Retrieval-Augmented Generation (RAG)** en Python, sin LangChain. Permite construir una biblioteca de novelas en PDF o TXT, buscar fragmentos por significado y generar respuestas con referencias al texto original. Los modelos se ejecutan con Ollama; los datos permanecen en el equipo si se utiliza el servidor local predeterminado.

## Contenido

- [1. Instalación](#1-instalación)
- [2. Primera prueba](#2-primera-prueba)
- [3. Cargar una novela paso a paso](#3-cargar-una-novela-paso-a-paso)
- [4. Preparar los manifiestos](#4-preparar-los-manifiestos)
- [5. Consultar la biblioteca](#5-consultar-la-biblioteca)
- [6. Actualizar y mantener la biblioteca](#6-actualizar-y-mantener-la-biblioteca)
- [7. Cómo funciona internamente](#7-cómo-funciona-internamente)
- [8. Configuración y estructura del proyecto](#8-configuración-y-estructura-del-proyecto)
- [9. Comandos y depuración](#9-comandos-y-depuración)
- [10. Evaluación](#10-evaluación)
- [11. Solución de problemas](#11-solución-de-problemas)
- [12. Limitaciones y mejoras futuras](#12-limitaciones-y-mejoras-futuras)

## 1. Instalación

### Requisitos

- Python 3.12 recomendado (3.11 puede ser una alternativa si las dependencias fijadas son compatibles).
- Ollama instalado y en ejecución.
- PDF con texto extraíble o TXT en UTF-8. No se admite OCR ni EPUB.
- Espacio para modelos, documentos originales y bases de datos.

Desde la raíz del repositorio, en **PowerShell**:

```bash
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

En Git Bash, la activación equivalente en Windows es `source venv/Scripts/activate`. Si ya tienes un entorno funcional, no necesitas recrearlo. Si PowerShell bloquea la activación, puedes ejecutar ` .\venv\Scripts\python.exe` directamente (sin el espacio inicial).

El `requirements.txt` de esta revisión es un listado de 89 dependencias fijadas, guardado en UTF-16 con BOM. Las principales son:

| Paquete      | Versión del ZIP     | Función                                               |
| ------------ | ------------------- | ----------------------------------------------------- |
| ollama       | 0.6.5               | Cliente del servidor de modelos                       |
| chromadb     | 1.5.9               | Base vectorial persistente                            |
| pypdf        | 7.3.1               | Extracción de texto PDF                               |
| pydantic     | 2.14.4              | Validación del JSON generado                          |
| cryptography | 51.0.1              | Soporte criptográfico, necesario para algunos PDF AES |
| sqlite3      | Biblioteca estándar | Catálogo relacional                                   |

Estas son las versiones registradas en el archivo, no una certificación de compatibilidad en todos los equipos. No instales una segunda base de datos ni Docker para ejecutar este proyecto.

### Modelos

```bash
ollama list
ollama pull bge-m3
ollama pull gemma3:12b
```

Descarga solo los modelos que falten. Si el servidor no está iniciado, ejecuta `ollama serve` en otra terminal. El proyecto utiliza `http://localhost:11434` por defecto. La instalación y descarga inicial requieren Internet; la inferencia local posterior no.

- **BGE-M3:** transforma textos y preguntas en vectores numéricos. No genera respuestas.
- **Gemma 3 12B:** recibe la pregunta y los fragmentos recuperados para redactar una respuesta.

## 2. Primera prueba

Antes de cargar libros extensos, comprueba el flujo con la historia ficticia incluida en `examples/demo`.

```bash
python cli.py registrar --id demo --nombre "Historia de prueba" --carpeta examples/demo
python cli.py inspeccionar --novela demo
python cli.py indexar --novela demo
python cli.py estado --novela demo
python cli.py buscar --novela demo --texto "mapa de cobre"
python cli.py preguntar --novela demo --texto "¿Quién vendió la brújula?"
python cli.py evaluar --novela demo --archivo tests/preguntas.json
```

Resultados esperados: tres capítulos, tres fragmentos y una respuesta que identifique a Ada como vendedora de la brújula, citando el capítulo 2. Las métricas pueden variar según el modelo. `inspeccionar` no almacena vectores: ejecutar `indexar` es indispensable antes de consultar.

## 3. Cargar una novela paso a paso

El proceso habitual es **registrar → copiar archivos → preparar manifiesto → inspeccionar → indexar → verificar → consultar**. No necesitas cambiar código Python para agregar una novela con un formato compatible.

### Paso 1. Registrar la novela

```bash
python cli.py registrar --id mi_novela --nombre "Mi nueva novela"
python cli.py novelas
```

El ID debe contener únicamente letras ASCII, números, guiones o guiones bajos. El nombre visible admite espacios. El comando crea `data/documentos/mi_novela/` y registra su ruta absoluta en SQLite. El idioma predeterminado es `es`; puedes usar `--idioma en` si corresponde. Esto es un metadato, no un traductor ni un selector de tokenizador.

Si los archivos ya se encuentran en otro directorio, puedes evitar copiarlos:

```bash
python cli.py registrar --id mi_novela --nombre "Mi nueva novela" --carpeta "D:/Biblioteca/Mi novela"
```

Registrar de nuevo el mismo ID actualiza nombre, carpeta e idioma; no elimina automáticamente los documentos ya indexados. Usa IDs distintos para obras distintas.

### Paso 2. Colocar los archivos

Ejemplo con las tres novelas del proyecto:

```text
data/documentos/
  dxd/
    HighSchool DXD Volumen 02.pdf
    HighSchool DxD Volumen 12.5.pdf
  slr/
    Second Life Ranker Capítulos del 01 al 100.pdf
    Second Life Ranker Capítulos del 101 al 200.pdf
    Second Life Ranker Capítulos del 701 al 800 Final.pdf
  tbate/
    The Beginning After the End vol 1.pdf
    The Beginning After the End vol 8.5 libro extra.pdf
    The Beginning After the End vol 12.pdf
```

Conserva los nombres originales. Comprueba las extensiones reales en Windows. No coloques los PDF en `vector_db`. Los archivos de las novelas no están incluidos en el repositorio.

Para crear estas tres carpetas y sus registros:

```bash
python cli.py registrar --id dxd --nombre "HighSchool DxD"
python cli.py registrar --id slr --nombre "Second Life Ranker"
python cli.py registrar --id tbate --nombre "The Beginning After the End"
```

### Paso 3. Preparar el manifiesto

El manifiesto es un JSON que relaciona cada archivo con su volumen o rango de capítulos. Para archivos organizados por volumen:

```bash
python cli.py preparar-manifest --novela mi_novela --modo volumen
```

Para archivos que contienen rangos de capítulos, usa `--modo rango`. En la biblioteca de ejemplo:

```bash
python cli.py preparar-manifest --novela dxd --modo volumen
python cli.py preparar-manifest --novela slr --modo rango
python cli.py preparar-manifest --novela tbate --modo volumen
```

Se genera `manifest.json` dentro de cada carpeta registrada. Revisa sus registros antes de continuar. Si tus nombres no son compatibles con los patrones automáticos, escribe el manifiesto manualmente (sección 4).

### Paso 4. Inspeccionar un archivo

```bash
python cli.py inspeccionar --novela tbate --archivo "data/documentos/tbate/The Beginning After the End vol 1.pdf"
```

La opción `--archivo` debe apuntar al archivo desde el directorio de trabajo (o utilizar una ruta absoluta). Si existe manifiesto, el archivo debe figurar en él.

La salida incluye nombre, capítulos detectados y cantidad de fragmentos. Por ejemplo, el primer volumen de TBATE tiene capítulos 0 a 21 y un capítulo 14.5 adicional según la prueba previa de este proyecto. Verifica el orden y que la extracción sea razonable. No confundas un número de fragmento con un número de capítulo.

Para inspeccionar toda la novela: `python cli.py inspeccionar --novela tbate`. La inspección completa se detiene ante un error; no genera embeddings ni guarda documentos en el índice.

### Paso 5. Indexar el archivo de prueba

```bash
python cli.py indexar --novela tbate --archivo "data/documentos/tbate/The Beginning After the End vol 1.pdf"
python cli.py buscar --novela tbate --volumen 1 --texto "Manipulación del maná"
python cli.py preguntar --novela tbate --volumen 1 --texto "¿Cómo funciona la manipulación del maná?"
```

`indexar` genera y almacena los vectores. `buscar` permite comprobar la recuperación sin que intervenga Gemma. `preguntar` añade generación. Revisa texto, páginas y fuentes antes de cargar el resto.

### Paso 6. Indexar la novela completa

```bash
python cli.py indexar --novela dxd
python cli.py indexar --novela slr
python cli.py indexar --novela tbate
```

Ejecuta secuencialmente. No hace falta `--forzar`: el índice incremental omite los archivos completos y sin cambios. El comando continúa con los demás documentos si uno falla, registra el error y finaliza con código 1 si hubo fallos.

### Paso 7. Comprobar la carga

```bash
python cli.py documentos --novela tbate
python cli.py estado --novela tbate
python cli.py diagnosticar --novela tbate
```

`documentos` lista registros realmente indexados; `estado` muestra cantidades e historial reciente; `diagnosticar` contrasta las revisiones de SQLite con ChromaDB. Comprueba `esperados == encontrados` por archivo y ausencia de errores. El total de la colección incluye otras novelas y puede incluir revisiones huérfanas: no tiene por qué coincidir con una sola novela. Compara además el listado de documentos con el manifiesto para detectar archivos nunca indexados. El diagnóstico puede tardar porque genera una consulta de prueba por archivo.

## 4. Preparar los manifiestos

### Elegir el modo adecuado

| Organización                                    | Estrategia                                        |
| ----------------------------------------------- | ------------------------------------------------- |
| PDF/TXT por volumen (`vol 1`, `Volumen 12.5`)   | `preparar-manifest --modo volumen`                |
| PDF/TXT con grupos (`Capítulos del 101 al 200`) | `preparar-manifest --modo rango`                  |
| Un archivo por capítulo                         | Manifiesto manual con `capitulo`                  |
| Nombres arbitrarios o un único archivo          | Manifiesto manual o descubrimiento sin manifiesto |

El generador automático busca PDF/TXT recursivamente en la carpeta registrada. Ordena por número, admite volúmenes decimales, avisa de volúmenes repetidos y huecos entre rangos, rechaza rangos solapados y nombres no reconocidos. No inspecciona el contenido durante esta etapa. No verifica que la saga esté completa.

### Ejemplos de JSON

**Archivo por volumen:**

```json
{
	"archivos": [
		{
			"ruta": "HighSchool DXD Volumen 02.pdf",
			"volumen": 2,
			"exigir_capitulos": false
		},
		{
			"ruta": "HighSchool DxD Volumen 12.5.pdf",
			"volumen": 12.5,
			"exigir_capitulos": false
		}
	]
}
```

**Archivo con varios capítulos de numeración continua:**

```json
{
	"archivos": [
		{
			"ruta": "Second Life Ranker Capítulos del 01 al 100.pdf",
			"capitulo_desde": 1,
			"capitulo_hasta": 100,
			"numeracion_global": true
		}
	]
}
```

**Archivo por capítulo:**

```json
{
	"archivos": [
		{ "ruta": "extra.txt", "capitulo": 14.5, "numeracion_global": true }
	]
}
```

**Volúmenes con numeración reiniciada:**

```json
{
	"archivos": [
		{
			"ruta": "volumen_02.pdf",
			"volumen": 2,
			"offset_capitulo": 12,
			"exigir_capitulos": true
		}
	]
}
```

El último ejemplo convierte el capítulo local 1 en capítulo global 13. El offset debe determinarse a partir de la obra, no inventarse.

### Campos admitidos

| Campo                              | Significado                                                                      |
| ---------------------------------- | -------------------------------------------------------------------------------- |
| `ruta`                             | Obligatorio; ruta relativa a la carpeta de la novela                             |
| `volumen`                          | Número positivo, entero o decimal                                                |
| `capitulo`                         | Número fijo no negativo; desactiva detección de encabezados para ese archivo     |
| `capitulo_desde`, `capitulo_hasta` | Límites enteros inclusivos de un rango; deben aparecer juntos, no con `capitulo` |
| `numeracion_global`                | Si es `true`, el número detectado se copia a `capitulo_global`                   |
| `offset_capitulo`                  | Entero que se suma al capítulo local; tiene prioridad sobre `numeracion_global`  |
| `exigir_capitulos`                 | Si es `true`, falla si no se detecta ningún capítulo                             |
| `patron_capitulo`                  | Regex personalizada con al menos un grupo de captura para el número              |

El lector predeterminado reconoce líneas `Capítulo 000`, `Capítulo 014.5`, `Chapter 1 - Title`, etc. Los decimales se conservan. Un rango entero exige todos los capítulos enteros del intervalo y permite extras decimales dentro de los límites. La numeración detectada debe ser ascendente y sin duplicados dentro de cada archivo.

**Importante:** los filtros `--capitulo-desde`, `--capitulo-hasta` y `--hasta-capitulo` utilizan exclusivamente `capitulo_global`, no `capitulo`. Si la numeración de TBATE es continua, declara `numeracion_global: true` en cada registro verificado y reindexa los afectados. Si no lo sabes, no lo declares. Los fragmentos sin numeración global quedan excluidos al utilizar esos filtros.

`exigir_capitulos: false` permite no detectar capítulos, pero **no** desactiva la validación de duplicados si se detectan. No hay opciones implementadas para saltar páginas, limpiar encabezados o interpretar automáticamente índices.

Sin manifiesto se descubren los PDF/TXT recursivamente, sin inferir volumen ni numeración global. `--manifest ruta.json` permite usar uno externo en inspección e indexación; para reutilizarlo por defecto, guárdalo como `manifest.json` dentro de la carpeta registrada. Las plantillas de `examples/manifests/` son ejemplos, no datos de tus archivos reales.

## 5. Consultar la biblioteca

| Necesidad                         | Comando                       |
| --------------------------------- | ----------------------------- |
| Ver evidencias sin LLM            | `buscar`                      |
| Obtener respuesta con referencias | `preguntar`                   |
| Hacer preguntas sucesivas         | `chat`                        |
| Comparar varias novelas           | `preguntar --novelas ID1 ID2` |

```bash
python cli.py buscar --novela slr --texto "Reloj de bolsillo de Jeong-woo" --top-k 10
python cli.py preguntar --novela slr --texto "¿Por qué Yeon-woo entra en la Torre?"
python cli.py preguntar --novela dxd --volumen 12.5 --texto "¿Qué acontecimientos ocurren?"
python cli.py preguntar --novela slr --capitulo-desde 101 --capitulo-hasta 200 --texto "¿Qué habilidades aprendió?"
python cli.py preguntar --novela slr --hasta-capitulo 10 --texto "¿Qué sabemos del protagonista?"
python cli.py preguntar --novelas dxd slr tbate --texto "¿Quién es el protagonista de cada novela?"
python cli.py preguntar --novela tbate --modelo ministral-3:8b --texto "¿Cómo funciona el maná?"
python cli.py chat --novela slr
```

El modelo alternativo debe estar instalado. `chat` finaliza escribiendo `salir`; no conserva memoria de preguntas anteriores. `--top-k` admite 1–50 y se aplica **por novela**, no al conjunto. El contexto del generador tiene un presupuesto compartido, por lo que no necesariamente recibe todos los resultados recuperados.

### Interpretar la respuesta

- `pregunta`, `novelas`: consulta y alcance.
- `fragmentos`: resultados de recuperación, con texto, metadatos y distancia coseno (menor significa más cercano; no es una probabilidad de acierto).
- `respuesta`: texto producido por el modelo.
- `informacion_suficiente`: decisión del modelo, sujeta a la validación de identificadores.
- `fuentes`: fragmentos citados con sus etiquetas F1, F2, etc. Estas etiquetas se asignan al preparar el contexto, no son IDs persistentes ni siempre coinciden con el orden de `fragmentos`.
- `recuperacion_s`, `generacion_s`: tiempos de cada fase, incluidas llamadas a Ollama.

`preguntar`, `chat` y `evaluar` guardan JSON en `data/resultados/` con fecha UTC; `buscar` solo guarda si se especifica `--salida`. `preguntar` y `evaluar` también aceptan `--salida ruta.json`; `chat` no utiliza esa opción aunque el parser la admita.

## 6. Actualizar y mantener la biblioteca

Al agregar un nuevo archivo, cópialo a la carpeta registrada y añade su entrada al manifiesto. Luego:

```bash
python cli.py inspeccionar --novela slr
python cli.py actualizar --novela slr
```

`actualizar` y `indexar` ejecutan la misma lógica incremental. Para regenerar el manifiesto automáticamente puedes usar `preparar-manifest --forzar`, pero reemplaza todos los ajustes manuales: guarda una copia y recupera offsets, patrones y numeración global.

| Cambio                                                    | Efecto                                   |
| --------------------------------------------------------- | ---------------------------------------- |
| Archivo nuevo                                             | Se procesa                               |
| Archivo y configuración sin cambios, vectores completos   | Se omite                                 |
| Contenido, manifiesto o fingerprint distintos             | Se genera nueva revisión                 |
| Vectores faltantes                                        | Se intenta reconstruir                   |
| Cambio de prompt o LLM                                    | No requiere reindexar                    |
| Cambio de embeddings, tamaño/overlap o versión del lector | Reindexar los archivos afectados         |
| Archivo borrado del disco                                 | No desaparece automáticamente del índice |

Para eliminar un archivo del índice, utiliza la ruta relativa que aparece en `documentos`:

```bash
python cli.py eliminar --novela dxd --archivo "HighSchool DXD Volumen 02.pdf" --confirmar
```

No borra el PDF; si sigue en el manifiesto o descubrimiento automático, se indexará de nuevo. Para reconstruir únicamente un archivo:

```bash
python cli.py indexar --novela dxd --archivo "data/documentos/dxd/HighSchool DXD Volumen 02.pdf" --forzar
```

Tras una interrupción, vuelve a ejecutar `indexar` sin forzar y luego comprueba `estado` y `diagnosticar`. Una revisión no publicada puede dejar vectores huérfanos físicamente presentes, pero invisibles para consultas normales. No existe purga automática de todos los huérfanos ni garantía de recuperación ante corrupción del disco. Haz copias de seguridad de catálogo, índice, documentos y manifiestos con el programa detenido. No ejecutes indexación y consultas en procesos simultáneos: no hay coordinación entre ellos.

## 7. Cómo funciona internamente

Hay dos flujos distintos: **indexación** (preparar el conocimiento) y **consulta** (recuperarlo y generar una respuesta). Registrar una novela no implica que su contenido esté disponible para consultas.

### 7.1. Flujo de indexación

```mermaid
flowchart TD
    A[CLI: indexar o actualizar] --> B[SQLite: localizar novela]
    B --> C[Leer manifiesto y resolver archivos]
    C --> D[Identificar versión BGE-M3 y colección]
    D --> E[Calcular hash y revisar índice existente]
    E --> F{Archivo y vectores sin cambios?}
    F -->|Sí| G[Omitir archivo]
    F -->|No| H[Extraer texto y detectar capítulos]
    H --> I[Dividir en fragmentos con overlap]
    I --> J[Ollama: embeddings por lotes]
    J --> K[ChromaDB: guardar nueva revisión]
    K --> L[Verificar cantidad de vectores y hash]
    L --> M[SQLite: confirmar revisión y capítulos]
    M --> N[Intentar eliminar revisión anterior]
```

| Paso | Función / módulo                                    | Qué hace                                                                                   |
| ---- | --------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| 1    | `cli.main()`                                        | Interpreta argumentos y abre el catálogo                                                   |
| 2    | `database.connect()`                                | Crea tablas si faltan y activa claves foráneas                                             |
| 3    | `catalogo.novel()` / `specs()`                      | Resuelve la carpeta y los archivos del manifiesto                                          |
| 4    | `embeddings.digest()` / `vector_store.collection()` | Identifica la versión instalada del modelo y abre su colección                             |
| 5    | `indexacion.index()` / `file_hash()`                | Comprueba SHA-256, fingerprint y número de vectores de la revisión activa                  |
| 6    | `documentos.pages()` / `sections()`                 | Extrae texto y separa capítulos por encabezados                                            |
| 7    | `fragmentacion.chunks()`                            | Produce ventanas de palabras y metadatos                                                   |
| 8    | `embeddings.embed()`                                | Envía lotes de textos a Ollama                                                             |
| 9    | `collection.upsert()`                               | Persiste texto, vector, ID y metadatos de cada fragmento                                   |
| 10   | `indexacion.index()`                                | Verifica el recuento, publica la revisión en SQLite y limpia la anterior cuando es posible |

#### Extracción y secciones

Para un PDF, `pages()` utiliza PyPDF y enumera páginas físicas desde 1. Para TXT lee el archivo UTF-8 completo, sin páginas. `sections()` recorre líneas, reconoce encabezados con regex y conserva el texto por sección y página. El encabezado reconocido pasa a ser el título de la sección y no se incluye como texto del fragmento. El texto anterior al primer capítulo puede formar una sección sin número (por ejemplo, un índice). No se eliminan automáticamente créditos, números impresos, portadas ni encabezados decorativos.

#### Fragmentación (chunking)

Cada sección se divide en ventanas de hasta 333 palabras con 50 palabras repetidas entre ventanas consecutivas. Ejemplo conceptual para una sección de 800 palabras:

```text
Fragmento 1: palabras   1–333
Fragmento 2: palabras 284–616
Fragmento 3: palabras 567–800
                       ^ 50 palabras de superposición
```

El desplazamiento es 283 palabras. El overlap ayuda a conservar contexto entre fragmentos, pero puede producir resultados redundantes. No se cruzan límites de capítulos detectados. No es un separador semántico ni un conteo exacto de tokens; una palabra es una secuencia de caracteres no blancos. Las páginas inicial y final se calculan usando las palabras que entraron en cada ventana.

#### Embeddings y persistencia

BGE-M3 representa cada fragmento mediante un vector denso (normalmente 1024 dimensiones). Ollama recibe una lista de hasta 16 textos por lote; `truncate=False` evita truncarlos silenciosamente. El índice se configura con distancia coseno y no utiliza una función de embeddings automática de ChromaDB: los vectores se proporcionan explícitamente.

Ejemplo simplificado de un registro vectorial:

```json
{
	"id": "revision_17",
	"document": "Texto del fragmento...",
	"embedding": [0.02, -0.13, 0.08],
	"metadata": {
		"novela_id": "slr",
		"archivo": "Second Life Ranker Capítulos del 01 al 100.pdf",
		"archivo_id": "hash_del_identificador",
		"revision": "revision",
		"capitulo": 2,
		"capitulo_global": 2,
		"pagina_inicio": 13,
		"pagina_fin": 15,
		"seccion": 2,
		"fragmento": 8,
		"idioma": "es"
	}
}
```

Vector e identificadores ilustrativos y abreviados; no corresponden a un resultado real. Los campos de volumen, capítulo, título y páginas solo aparecen cuando están disponibles. El ID real combina un UUID de revisión con un índice de fragmento; no permanece estable si se reindexa.

#### Por qué existen dos bases de datos

| SQLite (`catalogo.db`)                               | ChromaDB (`vector_db/`)                     |
| ---------------------------------------------------- | ------------------------------------------- |
| Identifica novelas y archivos                        | Almacena texto de los fragmentos            |
| Guarda hash, configuración, revisión activa y digest | Almacena embeddings y metadatos de búsqueda |
| Registra capítulos, volúmenes e historial            | Recupera vecinos semánticamente próximos    |
| Decide qué revisiones están disponibles              | Ejecuta filtros y consultas vectoriales     |

Tablas: `novela` (ID, nombre, carpeta e idioma); `archivo` (identidad por novela y ruta, hash, fingerprint, revisión, digest y fragmentos); `volumen` (números conocidos); `capitulo` (una sección por archivo, número local/global y título); `historial` (acciones y errores). `volumen` no se purga automáticamente al eliminar archivos y `capitulo` no deduplica capítulos globales entre documentos. SQLite usa afinidad INTEGER en números de capítulo/volumen, pero admite valores reales en estas tablas no estrictas.

Las novelas comparten una colección por nombre y digest del modelo de embeddings. Esto evita comparar vectores de espacios distintos. El fingerprint incorpora `PARSER_VERSION`, modelo, digest, tamaño, overlap y especificación del archivo. Si se cambia manualmente el patrón predeterminado o la lógica del lector, conviene incrementar `PARSER_VERSION` para invalidar revisiones anteriores. El idioma registrado no forma parte del fingerprint: si solo se cambia ese metadato, forzar los archivos afectados.

Una nueva revisión se hace consultable cuando todos sus vectores se han escrito, se comprueba su cantidad y SQLite confirma el registro. Si una actualización falla antes de publicar, se conserva la revisión anterior. Un apagado puede dejar vectores huérfanos. No hay una transacción distribuida entre SQLite y ChromaDB.

### 7.2. Flujo de una pregunta

```mermaid
flowchart TD
    A[CLI: preguntar] --> B[Validar novelas y límites]
    B --> C[SQLite: localizar revisiones activas]
    C --> D[Ollama BGE-M3: vector de la pregunta]
    D --> E[ChromaDB: top K por novela y filtros]
    E --> F{Hay contexto utilizable?}
    F -->|No| G[Abstención]
    F -->|Sí| H[Intercalar fuentes y aplicar presupuesto]
    H --> I[Prompt + pregunta + fragmentos JSON]
    I --> J[Ollama Gemma: generar JSON]
    J --> K[Pydantic y validación de IDs]
    K --> L[Respuesta y fuentes o abstención]
    G --> M[CLI: mostrar y guardar JSON]
    L --> M
```

Ejemplo: `python cli.py preguntar --novela demo --texto "¿Quién vendió la brújula?"`.

1. `cli.selection()` valida IDs y `cli.query()` combina los límites de capítulos. Si se especifican `--capitulo-hasta` y `--hasta-capitulo`, utiliza el menor.
2. `retrieval.search()` obtiene las revisiones activas desde SQLite. Rechaza novelas no indexadas y archivos con un digest incompatible. Comprueba que existan vectores para las revisiones seleccionadas.
3. `embeddings.embed([question])` genera un único vector para la pregunta con el mismo modelo utilizado para los documentos.
4. ChromaDB aplica filtros de revisión, volumen y/o capítulo global, y recupera los vecinos más cercanos mediante distancia coseno. Para una sola novela, `search()` devuelve los resultados ordenados por distancia; en comparaciones entrega top K por novela.
5. Si el comando era `buscar`, aquí acaba el flujo. Si es `preguntar`, `generator.generate()` agrupa por novela e intercala fragmentos para que una obra no monopolice el contexto.
6. El generador asigna etiquetas F1, F2, etc. a los fragmentos efectivamente incluidos, limitando aproximadamente el tamaño a 16 000 bytes UTF-8 de entradas JSON. Salta las entradas que excedan el presupuesto y puede incluir posteriores más pequeñas. `fragmentos` en la salida contiene todos los recuperados, no solo los enviados al LLM.
7. El prompt de sistema indica responder únicamente con evidencia, distinguir personajes y motivaciones, ignorar información irrelevante, citar fuentes y abstenerse cuando falten pruebas. El mensaje de usuario es un JSON con la pregunta y los fragmentos.
8. `embeddings.client().chat()` llama a Gemma con el esquema `Answer.model_json_schema()` de Pydantic. El modelo devuelve `respuesta`, `informacion_suficiente` y `fuentes` (lista de IDs).
9. `Answer.model_validate_json()` comprueba estructura y tipos. El código rechaza respuestas sin evidencia declarada, sin fuentes o con IDs ajenos al contexto. Si el JSON es inválido, se propaga un error de validación; no hay reintento automático. Se eliminan IDs repetidos y se incorporan texto y metadatos de las fuentes citadas.
10. `cli.query()` añade los tiempos de recuperación/generación y `cli.save()` persiste el resultado cuando corresponde.

El modelo generativo no accede directamente a los PDF, SQLite ni ChromaDB. Solo recibe la pregunta y el contexto seleccionado. No se entrena ni aprende permanentemente la novela. No hay umbral de similitud calibrado, reranking ni búsqueda textual híbrida. Si hay vectores que cumplen los filtros, una pregunta irrelevante también puede recuperar candidatos; el generador debe decidir si permiten responder.

### 7.3. Ejemplo de diagnóstico de calidad

En la demo, el capítulo 2 contiene la compra de la brújula a Ada. BGE-M3 debe recuperar ese fragmento y Gemma debe citarlo. Una respuesta correcta sin evidencia recuperada no prueba que el RAG funcione.

En novelas largas puede ocurrir lo contrario: se recuperan fragmentos relacionados, pero el LLM confunde personajes o una estrategia con la motivación principal. En SLR, por ejemplo, conviene distinguir la venganza de Yeon-woo de la búsqueda de una cura de su hermano. Primero inspecciona `buscar` con la misma pregunta y filtros; si la evidencia falta, revisa recuperación; si existe y el modelo la interpreta mal, revisa generación. Reformular, filtrar, comparar modelos o aumentar top K moderadamente son pruebas de diagnóstico, no garantías de mejora.

## 8. Configuración y estructura del proyecto

### Parámetros actuales (`rag/config.py`)

| Parámetro         | Valor        | Función                                              |
| ----------------- | ------------ | ---------------------------------------------------- |
| `EMBED_MODEL`     | `bge-m3`     | Vectorización                                        |
| `MODEL`           | `gemma3:12b` | Generación                                           |
| `CHUNK_WORDS`     | 333          | Máximo de palabras por fragmento                     |
| `OVERLAP_WORDS`   | 50           | Superposición                                        |
| `BATCH`           | 16           | Textos por lote de embeddings                        |
| `TOP_K`           | 5            | Candidatos por novela                                |
| `NUM_CTX`         | 8192         | Ventana de contexto del generador                    |
| `NUM_PREDICT`     | 768          | Máximo de tokens generados                           |
| `CONTEXT_BYTES`   | 16000        | Presupuesto aproximado para entradas JSON de fuentes |
| `TEMPERATURE`     | 0.0          | Menor aleatoriedad, no garantía de exactitud         |
| `PARSER_VERSION`  | 2            | Versión usada en el fingerprint                      |
| `CHAPTER_PATTERN` | Regex        | Reconoce números enteros/decimales                   |

Bytes, palabras y tokens no son equivalentes. El presupuesto no incluye exactamente todo el envoltorio JSON, el prompt ni la reserva de salida. Si amplías el top K o consultas varias novelas, puede haber truncamiento o exclusión de fuentes. No aumentes el contexto indiscriminadamente: afecta memoria y rendimiento.

Variables de entorno opcionales (PowerShell):

```bash
$env:RAG_DATA = 'D:/RAG/data'
$env:OLLAMA_HOST = 'http://localhost:11434'
```

Configúralas antes de ejecutar la CLI. `RAG_DATA` cambia la raíz de almacenamiento y las carpetas predeterminadas de nuevos registros; no mueve bases ni actualiza rutas registradas automáticamente.

### Organización del código

```text
rag_asistente_novelas/
  cli.py                 # Entrada y coordinación de comandos
  requirements.txt      # Dependencias fijadas
  README.md
  .gitignore
  .vscode/launch.json    # Configuraciones de depuración
  rag/
    config.py            # Configuración y fingerprint
    database.py          # Esquema SQLite
    catalogo.py          # Registro y lectura de manifiestos
    manifiestos.py       # Generación de manifiestos por nombre
    numeracion.py        # Normalización numérica de capítulos
    documentos.py       # Extracción y secciones
    fragmentacion.py     # Ventanas y metadatos
    embeddings.py        # Cliente Ollama, digest y embeddings
    vector_store.py      # Colecciones ChromaDB y filtros
    indexacion.py        # Revisiones e indexación incremental
    retrieval.py         # Recuperación semántica
    generator.py         # Prompt y respuesta validada
    schemas.py           # Esquema Pydantic
    diagnostico.py       # Comprobaciones del índice
    evaluacion.py        # Métricas
  examples/
    demo/                # Historia y manifiesto de prueba
    manifests/           # Tres plantillas de manifiesto
  tests/preguntas.json   # Cinco casos de la demo
  data/                  # Se crea durante la ejecución; no incluido en ZIP
    catalogo.db
    vector_db/
    documentos/
    resultados/
```

No versionar las bases, los PDF ni los resultados privados. El `.gitignore` actual cubre `venv/` y las rutas de datos predeterminadas; si usas `.venv/` u otra carpeta, ajusta las exclusiones.

## 9. Comandos y depuración

| Comando                 | Propósito                                       |
| ----------------------- | ----------------------------------------------- |
| `registrar`             | Crear o actualizar registro                     |
| `novelas`               | Listar registros                                |
| `preparar-manifest`     | Generar manifiesto                              |
| `inspeccionar`          | Extraer y validar sin indexar                   |
| `indexar`, `actualizar` | Cargar o actualizar vectores                    |
| `documentos`, `estado`  | Inventario e historial                          |
| `diagnosticar`          | Comprobar consistencia                          |
| `eliminar`              | Quitar un documento del índice con confirmación |
| `buscar`                | Recuperar candidatos                            |
| `preguntar`             | Recuperar y generar                             |
| `chat`                  | Consultas independientes en bucle               |
| `evaluar`               | Ejecutar casos de prueba                        |

Usa `python cli.py --help` o `python cli.py preguntar --help` para ver los argumentos efectivos. Ejecuta siempre desde la raíz o utiliza rutas absolutas apropiadas.

### VS Code

Selecciona el intérprete `venv/Scripts/python.exe` mediante **Python: Select Interpreter**. En Run and Debug elige la configuración y pulsa F5. El `launch.json` incluye cinco perfiles `Test 01` a `Test 05` con datos de la demo, además de 22 perfiles numerados del 00 al 21.

| Perfiles   | Uso                                                                        |
| ---------- | -------------------------------------------------------------------------- |
| Test 01–05 | Registrar, inspeccionar, indexar, preguntar y evaluar demo                 |
| 00         | CLI libre con `pickArgs`                                                   |
| 01–03      | Registrar, listar y preparar manifiesto                                    |
| 04–08      | Inspección, indexación y actualización                                     |
| 09–11      | Estado, documentos y diagnóstico                                           |
| 12–17      | Buscar, preguntar, filtros y comparar dos novelas                          |
| 18–19      | Chat y evaluación                                                          |
| 20         | Descubrimiento de pruebas unitarias (faltan módulos de prueba en este ZIP) |
| 21         | Reindexar un archivo forzadamente                                          |

Los inputs solicitan ID, carpeta, pregunta, ruta, modelo o filtros según el perfil. Sustituye los valores de demo al usar otra novela, especialmente carpeta y archivo. En los arrays `args` no agregues comillas escapadas alrededor de cada valor: ya son argumentos independientes. Para opciones no contempladas, usa terminal o CLI personalizado. No existe perfil directo de eliminación; requiere confirmación por CLI.

Para seguir el flujo con el debugger, coloca breakpoints en `cli.query`, `retrieval.search`, `generator.generate`, o en `indexacion.index` y su función interna `flush`. Observa `spec`, `parsed`, `batch`, `hits`, `context` y `answer` según la fase. No imprimas vectores completos salvo para diagnóstico.

## 10. Evaluación

La evaluación incluida ejecuta preguntas de la demo:

```bash
python cli.py evaluar --novela demo --archivo tests/preguntas.json
```

Para crear un conjunto propio, copia el JSON y anota referencias esperadas verificadas en los documentos. Ejemplo basado en la demo:

```json
[
	{
		"pregunta": "¿Quién vendió la brújula a Lina?",
		"referencias_esperadas": [
			{ "novela_id": "demo", "capitulo_global": 2 }
		],
		"espera_abstencion": false
	},
	{
		"pregunta": "¿Qué automóvil conducía Lina?",
		"espera_abstencion": true
	}
]
```

Cada referencia se considera recuperada si todos sus campos coinciden con los metadatos de algún candidato. Los filtros y parámetros del comando se aplican a todos los casos del JSON.

| Métrica                          | Interpretación                                                                                         |
| -------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `recall_referencias`             | Proporción de referencias anotadas encontradas en candidatos                                           |
| `reciprocal_rank`                | 1 dividido entre la posición del primer candidato relevante (0 si ninguno); el agregado es el promedio |
| `abstencion_correcta`            | Si la decisión de abstenerse coincide con la esperada                                                  |
| `recuperacion_s`, `generacion_s` | Promedios de latencia                                                                                  |

Las métricas sin anotaciones se devuelven como null y se excluyen del promedio. En comparaciones, el ranking de evaluación sigue el orden devuelto por novela, no un ranking global de distancias. No se mide automáticamente exactitud de afirmaciones, completitud ni respaldo semántico de citas. Si anotas capítulos, el recall mide referencias a capítulos, no a fragmentos individuales. La demo tiene solo tres fragmentos y top K 5: un recall de 100% no demuestra calidad en una biblioteca extensa.

### Pruebas finales recomendadas

| Caso                     | Cómo comprobarlo                                                                             |
| ------------------------ | -------------------------------------------------------------------------------------------- |
| Integridad tras reinicio | `estado`, `documentos`, `diagnosticar` y comparar con manifiesto                             |
| Recuperación             | `buscar` con preguntas conocidas; revisar textos y distancias                                |
| Generación               | `preguntar` y contrastar afirmaciones con fuentes                                            |
| Volumen decimal          | `buscar --novela dxd --volumen 12.5 --texto "Issei"`                                         |
| Capítulo global          | `buscar --novela slr --capitulo-desde 101 --capitulo-hasta 200 --texto "Yeon-woo"`           |
| Spoilers                 | `buscar --novela slr --hasta-capitulo 10 --texto "Habilidades"`; revisar todos los metadatos |
| Abstención               | Preguntas sin evidencia en la novela seleccionada                                            |
| Comparación              | `preguntar --novelas dxd slr tbate --texto "¿Quién es el protagonista de cada novela?"`      |
| Incremental              | Repetir indexación sin cambios y comprobar `omitido`                                         |

Para un cierre didáctico, registra preguntas, respuesta esperada, resultado real, fuentes y limitación detectada. Valora exactitud, relevancia, fidelidad, referencias y completitud de 0 a 2 puntos por criterio. Los filtros y consistencia deben cumplirse; los errores de generación pueden documentarse como limitaciones. No es necesario optimizar hasta alcanzar calidad de producción.

**Pruebas unitarias:** el ZIP revisado solo incluye `tests/preguntas.json`, no módulos `test_*.py`. El perfil 20 puede ejecutar `python -m unittest discover -s tests -v`, pero obtener cero pruebas no valida el código. La demo CLI es la prueba de integración disponible; para pruebas unitarias reales hay que recuperar o escribir esos módulos.

## 11. Solución de problemas

| Síntoma                             | Qué comprobar                                                                            |
| ----------------------------------- | ---------------------------------------------------------------------------------------- |
| Novela no registrada                | `novelas`, ID y `RAG_DATA`                                                               |
| Archivo no encontrado en manifiesto | Ruta desde raíz, carpeta registrada y entrada exacta                                     |
| Novela sin indexar                  | Ejecutar `indexar`, no solo `inspeccionar`                                               |
| Vectores faltantes                  | `diagnosticar` y repetir indexación; forzar solo si es necesario                         |
| Digest incompatible                 | Actualizar todas las novelas consultadas con el mismo modelo                             |
| Capítulos repetidos o desordenados  | Revisar índice, encabezados o numeración reiniciada                                      |
| Rango de capítulos incompleto       | Revisar encabezados y límites declarados                                                 |
| PDF sin texto                       | Utilizar versión con texto seleccionable u OCR externo autorizado                        |
| AES requiere cryptography           | Confirmar instalación en entorno activo                                                  |
| Respuesta equivocada                | Separar fallo de recuperación de fallo generativo                                        |
| Salida cortada                      | Abrir el JSON guardado; si también está incompleto revisar límite de generación/contexto |

### Casos concretos de la biblioteca

- **DxD volumen 17:** en la prueba previa se detectó `[1,2,3,4,1,2,3,4]`. Puede ser índice duplicado o secciones que reinician numeración. Inspecciona los encabezados reales y prepara un PDF/TXT limpio o dividido en partes con manifiestos adecuados. No elimines la validación ni deduzcas que la primera secuencia es necesariamente el índice. Si queda pendiente, documenta que las consultas no cubren ese volumen.
- **DxD volumen 24:** se observó un error AES por dependencia faltante. El `requirements.txt` actual ya incluye `cryptography`. Si falta en tu entorno, ejecuta `python -m pip install "pypdf[crypto]"` y reintenta solo el archivo. Si pide contraseña, el lector actual no ofrece un parámetro para introducirla.
- **TBATE volumen 1:** el capítulo 14.5 no debe convertirse en 14; el lector v2 ya contempla decimales. Los fondos decorativos no impiden necesariamente la extracción. Las referencias usan páginas físicas, no la numeración impresa.

Para investigar un PDF sin cambiar el lector, ejecuta desde la raíz un script temporal:

```python
from pathlib import Path
from pypdf import PdfReader

path = Path('data/documentos/tbate/The Beginning After the End vol 1.pdf')
for i, page in enumerate(PdfReader(path).pages, 1):
    text = page.extract_text() or ''
    print(i, len(text), repr(text[:300]))
```

Para localizar duplicados, inspecciona líneas que coincidan con `rag.config.CHAPTER_PATTERN` y sus páginas. No hace falta OCR si el texto ya es extraíble. Los datos reales de las novelas no están en este ZIP, por lo que su integridad debe comprobarse en el equipo donde están almacenados.

## 12. Limitaciones y mejoras futuras

- Recuperación vectorial top K: no equivale a comprensión exhaustiva de una saga; puede confundir motivaciones, hechos y personajes.
- Validación de fuentes: comprueba IDs existentes en el contexto, no que cada afirmación esté respaldada ni que las citas dentro de la respuesta coincidan con la lista `fuentes`.
- Filtros de spoilers: limitan documentos recuperados por capítulo global, no el conocimiento previo del LLM; no garantizan ausencia de spoilers.
- Extracción: sin OCR, EPUB, capítulos romanos, limpieza de índices/pies o detección automática de títulos sin números. PDF parcialmente escaneados pueden perder texto sin aviso por página.
- Persistencia: sin coordinación concurrente ni purga automática de huérfanos; las copias idénticas en rutas diferentes pueden duplicar evidencia.
- Chat: no tiene memoria conversacional.
- Fuera del alcance: reranking, búsqueda híbrida, query rewriting, resúmenes jerárquicos, grafos, interfaz gráfica y evaluación semántica automatizada.

La siguiente etapa natural sería experimentar con recuperación avanzada y evaluación de fidelidad, pero no es necesaria para completar este proyecto de aprendizaje.

Referencias técnicas: [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md), [ChromaDB Collections](https://cookbook.chromadb.dev/core/collections/).
