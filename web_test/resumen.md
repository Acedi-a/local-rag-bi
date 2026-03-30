# Resumen funcional de web_test

## Objetivo general
La pagina de web_test funciona como un panel BI local para:
- visualizar metricas del CSV de ventas,
- generar reportes con IA,
- aprobar e indexar esos reportes en ChromaDB,
- consultar el conocimiento indexado mediante chat RAG.

Frontend:
- HTML + Tailwind (CDN) en index.html.
- Logica en script.js.

Backend:
- FastAPI en app.py.
- LLM y embeddings via LM Studio (OpenAI compatible).
- Base vectorial con ChromaDB persistente.

## Flujo principal de la pagina
1. Al cargar la pagina, script.js llama a /api/metricas.
2. Se renderizan KPIs, listas resumen y tabla de detalle.
3. El usuario puede generar un reporte con instrucciones opcionales.
4. El reporte se muestra en preview, se puede copiar/descargar, y luego aprobar.
5. Al aprobar, se guarda TXT en documentos/reportes_generados y se indexa en Chroma.
6. En la seccion de chat, el usuario pregunta sobre reportes indexados y recibe respuesta con fuentes.

## Secciones de la UI
### 1) Vista general (Dashboard)
Muestra:
- Periodo,
- total de ventas,
- transacciones,
- ticket promedio,
- cantidad de categorias,
- ventas por categoria,
- top productos,
- desempeno por vendedor,
- tendencia mensual.

Incluye boton Actualizar datos para recargar metricas.

### 2) Generar reporte IA
Permite:
- escribir instrucciones adicionales,
- generar reporte,
- limpiar instrucciones,
- aprobar e indexar,
- ver estado de operacion,
- ver preview de reporte,
- copiar o descargar reporte en TXT.

### 3) Chat empresarial con RAG
Permite:
- enviar pregunta libre,
- filtro opcional por fuente,
- configurar n_chunks (1-12),
- enviar con boton o Enter,
- ver historial de mensajes,
- ver metadatos de respuesta (query RAG, fuentes, tiempos).

Tambien acepta formato rapido con arroba:
- @nombre_fuente pregunta

### 4) Detalle de datos
Muestra tabla del dataset con:
- cabecera dinamica,
- preview de filas,
- filtro de texto en vivo,
- contador de registros visibles.

## API y funcionalidades implementadas
### Endpoints activos
- GET /api/health
- GET /api/metricas
- POST /api/reporte/generar
- POST /api/reporte/aprobar
- POST /api/reporte/rechazar
- GET /api/reporte/estado
- POST /api/rag/chat

### /api/reporte/generar
- Calcula metricas desde ventas.csv.
- Genera reporte con LLM local.
- Enriquce el reporte con frases explicitas, por ejemplo:
  - "El producto menos vendido es ..."
  - "El producto con menor rotacion es ..."
- Guarda el reporte en estado de sesion para posterior aprobacion.

### /api/reporte/aprobar
- Guarda el reporte en TXT con timestamp.
- Lo indexa en Chroma por chunks con embeddings.
- Devuelve ruta del archivo y cantidad de chunks indexados.

### /api/rag/chat
- Recibe pregunta, filtro de fuente opcional y n_chunks.
- Hace query rewriting antes de buscar en RAG.
- Busca chunks relevantes en ChromaDB.
- Genera respuesta del LLM usando solo el contexto recuperado.
- Devuelve:
  - respuesta,
  - fuentes,
  - chunks,
  - tiempos de busqueda y LLM,
  - query_reescrita usada.

## Estado actual: que funciona
- Carga de metricas y render de dashboard.
- Generacion de reporte con instrucciones.
- Preview, copiado y descarga del reporte.
- Aprobacion e indexacion del reporte en ChromaDB.
- Chat RAG con:
  - query rewriting,
  - filtro por fuente,
  - metadatos visibles en frontend (query usada, fuentes, tiempos).
- Filtro y visualizacion de tabla de datos.

## Dependencias/entorno esperado
- API corriendo en http://127.0.0.1:8000
- LM Studio disponible en http://localhost:1234/v1
- CSV en documentos/ventas.csv
- Chroma persistiendo en chroma_db

## Nota operativa
Si la API y LM Studio estan activos, la pagina opera end-to-end localmente sin servicios externos en la nube.