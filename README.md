# 🧠 local-rag-bi

> Sistema RAG local para dashboards BI — generá, indexá y consultá reportes empresariales con IA local, sin enviar datos a la nube.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-green)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector--db-orange)
![LM Studio](https://img.shields.io/badge/LM_Studio-local--llm-purple)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## ¿Qué es esto?

Primer proyecto personal explorando RAG + IA local desde cero. La idea fue 
validar si era posible construir un flujo completo de **BI + IA local con RAG** 
sin servicios externos, usando solo herramientas locales y open source:

- Lectura de ventas desde CSV
- Generación de reportes con LLM local
- Indexación vectorial en ChromaDB
- Chat RAG con query rewriting y respuesta con fuentes citadas

La meta no fue hacer algo perfecto sino aprender construyendo algo real 
y funcional de punta a punta, para luego escalarlo a casos más serios.

---

## Flujo principal
```
CSV de ventas
     ↓
Métricas y KPIs
     ↓
IA genera reporte  ←→  Humano revisa y aprueba
     ↓
Indexación en ChromaDB
     ↓
Ejecutivo pregunta → RAG responde con fuentes
```

---

## Qué incluye

- **API en FastAPI** — métricas, generación de reportes y chat RAG
- **Frontend web** — panel de métricas, generador de reporte y chat empresarial
- **Indexación vectorial** — reportes aprobados se indexan en ChromaDB automáticamente
- **Query rewriting** — la pregunta se reescribe antes de buscar para mejorar retrieval
- **Enriquecimiento de reportes** — se agregan frases explícitas de hallazgos al indexar

---

## Estructura del proyecto
```
local-rag-bi/
├── web_test/
│   ├── app.py          ← backend FastAPI
│   ├── index.html      ← interfaz web
│   └── script.js       ← lógica frontend
├── indexar_multi.py    ← indexación de múltiples documentos
├── consultar_multi.py  ← consultas por terminal
├── generar_reporte.py  ← generación de reportes por terminal
├── requirements.txt
└── .gitignore
```

> **No se incluyen** las carpetas `documentos/` ni `chroma_db/` — se regeneran localmente.

---

## Instalación y ejecución

### 1. Clonar y crear entorno
```bash
git clone https://github.com/tuusuario/local-rag-bi.git
cd local-rag-bi
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

### 2. Preparar datos

Crear la carpeta `documentos/` y agregar:
- `ventas.csv` con columnas: `fecha, producto, categoria, cantidad, precio_unitario, total, vendedor`
- PDFs opcionales para indexar como documentos adicionales

### 3. Levantar LM Studio

- Cargar un modelo LLM (recomendado: `liquidai.lfm2-2.6b-exp`)
- Cargar un modelo de embeddings (recomendado: `text-embedding-embeddinggemma-300m`)
- Activar el servidor local en `http://localhost:1234`

### 4. Levantar la API
```bash
python -m uvicorn web_test.app:app --reload --host 127.0.0.1 --port 8000
```

### 5. Abrir la interfaz

Abrir `web_test/index.html` en el navegador.

---

## Endpoints principales

| Endpoint | Método | Descripción |
|---|---|---|
| `/api/health` | GET | Estado del servidor |
| `/api/metricas` | GET | KPIs calculados desde el CSV |
| `/api/reporte/generar` | POST | Genera reporte con LLM |
| `/api/reporte/aprobar` | POST | Guarda e indexa el reporte |
| `/api/reporte/estado` | GET | Estado del reporte actual |
| `/api/rag/chat` | POST | Chat con query rewriting + RAG |

---

## Benchmarks
Algo básico, pero identifiqué el modelo adecuado según calidad/eficiencia.

> Medidos en: Ryzen 5 3600X · GTX 1060 6GB · 16GB DDR4 · Windows 11

### Modelos LLM

Pregunta de prueba: *¿Según las ventas por categoría, dónde debería aumentar y reducir activos?*

| Modelo | Tiempo | Tokens | Calidad | Veredicto |
|---|---|---|---|---|
| LFM 1.2B instruct | 1.7s | 1,004 | Bajo | Muy chico para RAG |
| Nemotron 4B | 19.1s | 1,503 | Excelente | Muy lento |
| LFM 1.2B Thinking | 18.3s | 2,373 | Bueno | Costo alto sin ganancia |
| **LFM 2.6B exp** | **7.3s** | **1,178** | **Muy bueno** | ✅ Ganador |

> Los modelos Thinking no aportan ventaja en RAG — el contexto ya está dado, no hace falta razonar desde cero.

### Modelos de Embedding

| Métrica | nomic-embed-text-v1.5 F32 | gemma-300m |
|---|---|---|
| Tamaño | 547.7 MB | 328.58 MB |
| Indexación (111 chunks) | ~48.4s | ~45.4s |
| Promedio por chunk | ~0.41s | ~0.39s |
| Búsqueda por consulta | ~2.5s | ~2.0–2.5s |
| Calidad de recuperación | Chunk correcto en 3er lugar | ✅ Chunk correcto en 1er lugar |

---

## Requisitos del entorno

- Python 3.10+
- [LM Studio](https://lmstudio.ai/) corriendo localmente
- Un modelo LLM cargado y activo
- Un modelo de embeddings cargado y activo

---

## ¿Qué aprendí?

> En RAG, la calidad del contexto recuperado y su orden importan más que el razonamiento largo del modelo. Un modelo chico con buen contexto supera a un modelo grande sin él.
