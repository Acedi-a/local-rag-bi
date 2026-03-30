# BI IA RAG

Proyecto de prueba para validar un flujo completo de BI + IA local con RAG:
- lectura de ventas desde CSV,
- generación de reportes con LLM local,
- indexación vectorial en ChromaDB,
- chat RAG con query rewriting y respuesta con fuentes.

La meta de este proyecto fue aprender y validar una arquitectura realista para luego escalarla a casos más grandes.

## Qué incluye

- API en FastAPI para métricas, reportes y chat RAG
- Frontend web en web_test con panel de métricas, generación de reporte y chat
- Indexación de reportes aprobados en ChromaDB
- Query rewriting antes de la búsqueda vectorial
- Enriquecimiento automático del reporte con insights explícitos

## Qué no se sube al repositorio

- carpeta documentos
- carpeta chroma_db

El proyecto está preparado para funcionar aunque esos datos se regeneren localmente.

## Estructura principal

- web_test/app.py: backend FastAPI
- web_test/index.html: interfaz web
- web_test/script.js: lógica frontend
- consultar_multi.py y otros scripts .py: utilidades de indexación y consulta

## Flujo funcional

1. El frontend carga métricas desde el CSV.
2. Se generan KPIs, resúmenes y tabla de detalle.
3. El usuario genera un reporte con IA local.
4. El reporte se enriquece con frases clave de hallazgos.
5. Al aprobar, se guarda TXT y se indexa en ChromaDB.
6. El chat RAG responde usando chunks recuperados + fuentes.
7. Antes de recuperar chunks, la pregunta se reescribe para mejorar retrieval.

## Endpoints principales

- GET /api/health
- GET /api/metricas
- POST /api/reporte/generar
- POST /api/reporte/aprobar
- GET /api/reporte/estado
- POST /api/rag/chat

## Requisitos

- Python 3.10+
- LM Studio corriendo localmente
- Un modelo LLM cargado
- Un modelo de embeddings cargado

Valores usados en el proyecto:
- LLM: liquidai.lfm2-2.6b-exp
- Embeddings: text-embedding-embeddinggemma-300m

## Entorno de pruebas (hardware)

- CPU: AMD Ryzen 5 3600X
- GPU: NVIDIA GTX 1060 6GB
- RAM: 16GB DDR4 3200MHz
- Sistema operativo: Windows 11

Nota sobre modelos GGUF:
- En LM Studio, los modelos GGUF suelen correr principalmente en CPU.
- Dependiendo de configuración y backend, puede haber offload parcial a GPU para acelerar inferencia.
- En este proyecto se priorizó estabilidad local y tiempos razonables para uso interactivo.

## Ejecución local rápida

1. Crear y activar entorno virtual.
2. Instalar dependencias del proyecto.
3. Levantar API:
   python -m uvicorn web_test.app:app --reload --host 127.0.0.1 --port 8000
4. Abrir web_test/index.html en navegador.

## Benchmark LLM (chat RAG)

Benchmarks medidos en el hardware descrito en la sección Entorno de pruebas.

Pregunta de prueba:
Según las ventas por categoría, dónde debería aumentar y reducir activos.

| Modelo | Tiempo LLM | Tokens totales | Calidad | Veredicto |
| --- | --- | --- | --- | --- |
| LFM 1.2B instruct | 1.7s | 1,004 | Bajo, sin datos concretos | Muy chico |
| Nemotron 4B | 19.1s | 1,503 | Excelente, con fuentes y porcentajes | Muy lento |
| LFM 1.2B Thinking | 18.3s | 2,373 | Bueno, pero costo alto | No conviene para RAG |
| LFM 2.6B exp | 7.3s | 1,178 | Muy bueno y consistente | Ganador |

Conclusión:
LFM 2.6B ofrece el mejor balance calidad-tiempo para chat empresarial local.

## Benchmark embeddings

Benchmarks medidos en el hardware descrito en la sección Entorno de pruebas.

| Métrica | nomic-embed-text-v1.5 F32 | gemma-300m |
| --- | --- | --- |
| Tamaño | 547.7 MB | 328.58 MB |
| Indexación total (111 chunks) | ~48.4s | ~45.4s |
| Promedio por chunk | ~0.41s | ~0.39s |
| Búsqueda por consulta | ~2.5s | ~2.0–2.5s |

Resultado observado:
- gemma-300m recuperó mejor el chunk correcto y en mejor posición
- menor tamaño y menor consumo
- rendimiento ligeramente superior o equivalente

Conclusión:
En este proyecto, text-embedding-embeddinggemma-300m fue la mejor opción global.

## Aprendizaje clave

En RAG, la calidad del contexto recuperado y su orden pesan más que el razonamiento largo del modelo.
Un modelo thinking puede consumir muchos tokens sin mejorar el resultado final si el contexto ya está bien dado.
