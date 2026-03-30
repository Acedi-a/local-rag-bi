import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel, Field

# ============================================================
# CONFIGURACIÓN
# ============================================================
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

LMSTUDIO_URL = os.getenv("LMSTUDIO_URL", "http://localhost:1234/v1")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-embeddinggemma-300m")
LLM_MODEL = os.getenv("LLM_MODEL", "liquidai.lfm2-2.6b-exp")

CSV_PATH = Path(os.getenv("CSV_PATH", str(PROJECT_ROOT / "documentos" / "ventas.csv")))
REPORTES_DIR = Path(
    os.getenv("REPORTES_DIR", str(PROJECT_ROOT / "documentos" / "reportes_generados"))
)
CHROMA_PATH = Path(os.getenv("CHROMA_PATH", str(PROJECT_ROOT / "chroma_db")))
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "empresa_docs")

REPORTES_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# CLIENTES EXTERNOS (LM STUDIO + CHROMA)
# ============================================================
cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")
chroma = chromadb.PersistentClient(path=str(CHROMA_PATH))
coleccion = chroma.get_or_create_collection(name=CHROMA_COLLECTION)

# ============================================================
# FASTAPI
# ============================================================
app = FastAPI(
    title="BI IA RAG API",
    description="API para visualizar métricas de ventas y generar/aprobar reportes con IA local + RAG.",
    version="1.0.0",
)

# Para frontend simple (archivo index.html + JS local)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Ajusta en producción
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Estado en memoria para simulación de flujo
estado_reporte: Dict[str, Any] = {
    "ultimo_reporte_texto": None,
    "ultimas_instrucciones": "",
    "ultima_generacion_ts": None,
    "ultima_aprobacion": None,
}


# ============================================================
# MODELOS DE REQUEST/RESPONSE
# ============================================================
class GenerarReporteRequest(BaseModel):
    instrucciones_extra: str = Field(
        default="", description="Instrucciones adicionales para ajustar el reporte."
    )


class AprobarReporteRequest(BaseModel):
    reporte_texto: Optional[str] = Field(
        default=None,
        description="Texto del reporte a aprobar. Si no se envía, se toma el último generado.",
    )
    nombre_base: str = Field(
        default="reporte_ventas", description="Prefijo del archivo a guardar."
    )
    indexar_en_rag: bool = Field(
        default=True, description="Si true, indexa el reporte en ChromaDB."
    )


class RechazarReporteRequest(BaseModel):
    motivo: str = Field(default="", description="Motivo opcional de rechazo.")


class ChatRAGRequest(BaseModel):
    pregunta: str = Field(
        min_length=1,
        description="Pregunta de negocio para responder con contexto RAG.",
    )
    filtro_fuente: Optional[str] = Field(
        default=None,
        description="Nombre de documento/fuente para limitar la busqueda.",
    )
    n_chunks: int = Field(
        default=4,
        ge=1,
        le=12,
        description="Cantidad de chunks a recuperar desde ChromaDB.",
    )


# ============================================================
# LÓGICA DE NEGOCIO
# ============================================================
def calcular_metricas(csv_path: Path) -> Dict[str, Any]:
    if not csv_path.exists():
        raise FileNotFoundError(f"No existe el CSV en la ruta: {csv_path}")

    df = pd.read_csv(csv_path, parse_dates=["fecha"])

    required_cols = {"fecha", "total", "categoria", "producto", "vendedor"}
    faltantes = required_cols - set(df.columns)
    if faltantes:
        raise ValueError(
            f"El CSV no contiene las columnas requeridas: {sorted(list(faltantes))}"
        )

    metricas: Dict[str, Any] = {}

    # Generales
    metricas["periodo_inicio"] = str(df["fecha"].min().date())
    metricas["periodo_fin"] = str(df["fecha"].max().date())
    metricas["total_ventas"] = round(float(df["total"].sum()), 2)
    metricas["total_transacciones"] = int(len(df))
    metricas["ticket_promedio"] = round(float(df["total"].mean()), 2)

    # Por categoría
    metricas["por_categoria"] = (
        df.groupby("categoria")["total"]
        .sum()
        .sort_values(ascending=False)
        .round(2)
        .to_dict()
    )

    # Top 5 productos
    metricas["top_productos"] = (
        df.groupby("producto")["total"]
        .sum()
        .sort_values(ascending=False)
        .head(5)
        .round(2)
        .to_dict()
    )

    # Producto menos vendido y menor rotacion (aprox. por monto total)
    por_producto_total = (
        df.groupby("producto")["total"].sum().sort_values(ascending=True).round(2)
    )
    if len(por_producto_total) > 0:
        producto_menos = por_producto_total.index[0]
        valor_producto_menos = float(por_producto_total.iloc[0])
        metricas["producto_menos_vendido"] = {
            "nombre": str(producto_menos),
            "total": valor_producto_menos,
        }
        metricas["producto_menor_rotacion"] = {
            "nombre": str(producto_menos),
            "total": valor_producto_menos,
        }

    # Categoria menos vendida
    por_categoria_total = (
        df.groupby("categoria")["total"].sum().sort_values(ascending=True).round(2)
    )
    if len(por_categoria_total) > 0:
        categoria_menos = por_categoria_total.index[0]
        valor_categoria_menos = float(por_categoria_total.iloc[0])
        metricas["categoria_menos_vendida"] = {
            "nombre": str(categoria_menos),
            "total": valor_categoria_menos,
        }

    # Por vendedor
    metricas["por_vendedor"] = (
        df.groupby("vendedor")["total"]
        .sum()
        .sort_values(ascending=False)
        .round(2)
        .to_dict()
    )

    # Tendencia mensual
    df["mes"] = df["fecha"].dt.to_period("M").astype(str)
    metricas["por_mes"] = df.groupby("mes")["total"].sum().round(2).to_dict()

    # Dataset para tabla / vista general del frontend
    metricas["resumen_dataset"] = {
        "filas": int(len(df)),
        "columnas": list(df.columns),
        "nulos_por_columna": {
            k: int(v) for k, v in df.isnull().sum().to_dict().items()
        },
    }

    # Muestra (primeras filas) serializable
    preview = df.copy()
    if "fecha" in preview.columns:
        preview["fecha"] = preview["fecha"].dt.strftime("%Y-%m-%d")
    metricas["preview_filas"] = preview.head(20).to_dict(orient="records")

    return metricas


def construir_prompt_reporte(
    metricas: Dict[str, Any], instrucciones_extra: str = ""
) -> str:
    bloque_instrucciones = (
        f"INSTRUCCIONES ADICIONALES: {instrucciones_extra}"
        if instrucciones_extra
        else ""
    )

    return f"""Generá un reporte empresarial profesional de ventas basado en estos datos reales:

PERÍODO: {metricas["periodo_inicio"]} al {metricas["periodo_fin"]}
TOTAL VENTAS: ${metricas["total_ventas"]:,.2f}
TOTAL TRANSACCIONES: {metricas["total_transacciones"]:,}
TICKET PROMEDIO: ${metricas["ticket_promedio"]:,.2f}

VENTAS POR CATEGORÍA:
{chr(10).join(f"- {k}: ${v:,.2f}" for k, v in metricas["por_categoria"].items())}

TOP 5 PRODUCTOS:
{chr(10).join(f"- {k}: ${v:,.2f}" for k, v in metricas["top_productos"].items())}

VENTAS POR VENDEDOR:
{chr(10).join(f"- {k}: ${v:,.2f}" for k, v in metricas["por_vendedor"].items())}

TENDENCIA MENSUAL:
{chr(10).join(f"- {k}: ${v:,.2f}" for k, v in metricas["por_mes"].items())}

{bloque_instrucciones}

El reporte debe incluir:
1. Resumen ejecutivo
2. Análisis de ventas por categoría
3. Productos destacados
4. Desempeño del equipo de ventas
5. Tendencia mensual y observaciones
6. Conclusiones y recomendaciones

Usá un tono profesional y basate SOLO en los datos proporcionados."""


def generar_con_ia(
    metricas: Dict[str, Any], instrucciones_extra: str = ""
) -> Dict[str, Any]:
    prompt = construir_prompt_reporte(metricas, instrucciones_extra)
    t0 = time.time()

    respuesta = cliente.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Sos un analista empresarial experto en ventas. "
                    "Generás reportes claros, precisos y basados en datos reales."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1500,
    )

    duracion = round(time.time() - t0, 2)
    texto = (respuesta.choices[0].message.content or "").strip()

    if not texto:
        raise RuntimeError("La IA no devolvió contenido para el reporte.")

    return {"reporte": texto, "duracion_segundos": duracion, "modelo": LLM_MODEL}


def construir_enriquecimiento_reporte(metricas: Dict[str, Any]) -> str:
    lineas: List[str] = []

    categoria_menos = metricas.get("categoria_menos_vendida") or {}
    if categoria_menos.get("nombre") is not None:
        lineas.append(
            "El producto menos vendido es "
            f"{categoria_menos.get('nombre')} con ${float(categoria_menos.get('total', 0)):,.2f}."
        )

    producto_menos = metricas.get("producto_menos_vendido") or {}
    if producto_menos.get("nombre") is not None:
        lineas.append(
            "El producto con menor facturacion es "
            f"{producto_menos.get('nombre')} con ${float(producto_menos.get('total', 0)):,.2f}."
        )

    producto_rotacion = metricas.get("producto_menor_rotacion") or {}
    if producto_rotacion.get("nombre") is not None:
        lineas.append(
            "El producto con menor rotacion es "
            f"{producto_rotacion.get('nombre')} con ${float(producto_rotacion.get('total', 0)):,.2f}."
        )

    if not lineas:
        return ""

    return "\n\nInsights clave (enriquecimiento automatico):\n" + "\n".join(
        [f"- {ln}" for ln in lineas]
    )


def indexar_reporte(texto: str, nombre_archivo: str) -> int:
    # Chunks de texto con solapamiento
    chunks: List[str] = [texto[i : i + 800] for i in range(0, len(texto), 750)]
    if not chunks:
        return 0

    for i, chunk in enumerate(chunks):
        respuesta = cliente.embeddings.create(model=EMBEDDING_MODEL, input=chunk)
        vector = respuesta.data[0].embedding

        coleccion.add(
            ids=[f"reporte_{nombre_archivo}_chunk_{i}"],
            embeddings=[vector],
            documents=[chunk],
            metadatas=[
                {"fuente": nombre_archivo, "tipo": "reporte_ventas", "chunk_local": i}
            ],
        )

    return len(chunks)


def guardar_reporte_en_txt(
    texto: str, nombre_base: str = "reporte_ventas"
) -> Dict[str, str]:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    nombre = f"{nombre_base}_{timestamp}"
    ruta = REPORTES_DIR / f"{nombre}.txt"

    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)

    return {"nombre": nombre, "ruta": str(ruta)}


def buscar_chunks_rag(
    pregunta: str, n_chunks: int = 4, filtro_fuente: Optional[str] = None
) -> List[Dict[str, Any]]:
    resp_embed = cliente.embeddings.create(model=EMBEDDING_MODEL, input=pregunta)
    vector = resp_embed.data[0].embedding

    where = {"fuente": filtro_fuente} if filtro_fuente else None
    resultados = coleccion.query(
        query_embeddings=[vector],
        n_results=n_chunks,
        where=where,
    )

    documents = (resultados.get("documents") or [[]])[0]
    metadatas = (resultados.get("metadatas") or [[]])[0]
    distances = (resultados.get("distances") or [[]])[0]

    chunks: List[Dict[str, Any]] = []
    for doc, meta, distancia in zip(documents, metadatas, distances):
        fuente = (meta or {}).get("fuente", "desconocida")
        chunk_local = (meta or {}).get("chunk_local")
        similitud = round(1 - float(distancia), 4)
        chunks.append(
            {
                "texto": doc,
                "fuente": fuente,
                "chunk_local": chunk_local,
                "similitud": similitud,
            }
        )

    return chunks


def responder_chat_rag(
    pregunta: str, n_chunks: int = 4, filtro_fuente: Optional[str] = None
) -> Dict[str, Any]:
    query_reescrita = reescribir_query_rag(pregunta)

    t_busqueda = time.time()
    chunks = buscar_chunks_rag(
        pregunta=query_reescrita,
        n_chunks=n_chunks,
        filtro_fuente=filtro_fuente,
    )
    duracion_busqueda = round(time.time() - t_busqueda, 3)

    if not chunks:
        return {
            "respuesta": (
                "No encontré contexto relevante en la base vectorial para responder "
                "esa pregunta. Probá con otra formulación o sin filtro de fuente."
            ),
            "fuentes": [],
            "chunks": [],
            "duracion_busqueda": duracion_busqueda,
            "duracion_llm": 0.0,
            "duracion_total": duracion_busqueda,
            "modelo": LLM_MODEL,
            "query_reescrita": query_reescrita,
        }

    contexto = "\n\n".join(
        [f"[Fuente: {c['fuente']}]\n{c['texto']}" for c in chunks]
    )
    fuentes = sorted({c["fuente"] for c in chunks if c.get("fuente")})

    prompt_sistema = (
        "Sos un asistente empresarial que responde preguntas basandote en "
        "reportes e informes internos. Responde solo con el contexto proporcionado. "
        "Cita la fuente cuando uses informacion concreta y si falta informacion, "
        "deci claramente que no esta en el contexto."
    )

    t_llm = time.time()
    respuesta = cliente.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": prompt_sistema},
            {
                "role": "user",
                "content": f"Contexto:\n{contexto}\n\nPregunta: {pregunta}",
            },
        ],
        temperature=0.2,
    )
    duracion_llm = round(time.time() - t_llm, 3)
    contenido = (respuesta.choices[0].message.content or "").strip()

    return {
        "respuesta": contenido
        or "No se pudo generar una respuesta con el contexto recuperado.",
        "fuentes": fuentes,
        "chunks": chunks,
        "duracion_busqueda": duracion_busqueda,
        "duracion_llm": duracion_llm,
        "duracion_total": round(duracion_busqueda + duracion_llm, 3),
        "modelo": LLM_MODEL,
        "query_reescrita": query_reescrita,
    }


def reescribir_query_rag(pregunta: str) -> str:
    pregunta_limpia = (pregunta or "").strip()
    if not pregunta_limpia:
        return ""

    try:
        respuesta = cliente.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Sos un asistente de retrieval. Reformula preguntas de negocio "
                        "en una sola consulta optimizada para busqueda semantica en RAG. "
                        "Devuelve solo la query final, breve y concreta, sin explicaciones."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "Pregunta original: "
                        f"{pregunta_limpia}\n\n"
                        "Ejemplo esperado:\n"
                        "- original: cual es el menos vendido\n"
                        "- query: ranking productos por volumen de ventas lista completa"
                    ),
                },
            ],
            temperature=0.0,
            max_tokens=80,
        )
        query = (respuesta.choices[0].message.content or "").strip()
        if not query:
            return pregunta_limpia

        query = query.replace("\n", " ").strip()
        prefijos = [
            "query:",
            "consulta:",
            "consulta reescrita:",
            "query reescrita:",
            "- query:",
            "- consulta:",
        ]
        query_lower = query.lower()
        for pref in prefijos:
            if query_lower.startswith(pref):
                query = query[len(pref) :].strip()
                break

        query = query.strip("\"'` ")
        return query or pregunta_limpia
    except Exception:
        return pregunta_limpia


# ============================================================
# ENDPOINTS
# ============================================================
@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "timestamp": datetime.now().isoformat(),
        "csv_path": str(CSV_PATH),
        "reportes_dir": str(REPORTES_DIR),
        "chroma_path": str(CHROMA_PATH),
        "collection": CHROMA_COLLECTION,
    }


@app.get("/api/metricas")
def obtener_metricas() -> Dict[str, Any]:
    try:
        metricas = calcular_metricas(CSV_PATH)
        return {"ok": True, "metricas": metricas}
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"No se pudieron calcular métricas: {e}"
        )


@app.post("/api/reporte/generar")
def generar_reporte(payload: GenerarReporteRequest) -> Dict[str, Any]:
    try:
        metricas = calcular_metricas(CSV_PATH)
        generado = generar_con_ia(metricas, payload.instrucciones_extra)
        enriquecimiento = construir_enriquecimiento_reporte(metricas)
        reporte_final = (generado["reporte"] + enriquecimiento).strip()

        estado_reporte["ultimo_reporte_texto"] = reporte_final
        estado_reporte["ultimas_instrucciones"] = payload.instrucciones_extra
        estado_reporte["ultima_generacion_ts"] = datetime.now().isoformat()

        return {
            "ok": True,
            "reporte": reporte_final,
            "duracion_segundos": generado["duracion_segundos"],
            "modelo": generado["modelo"],
            "instrucciones_aplicadas": payload.instrucciones_extra,
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"No se pudo generar el reporte: {e}"
        )


@app.post("/api/reporte/aprobar")
def aprobar_reporte(payload: AprobarReporteRequest) -> Dict[str, Any]:
    try:
        texto = (
            payload.reporte_texto or estado_reporte.get("ultimo_reporte_texto") or ""
        ).strip()
        if not texto:
            raise HTTPException(
                status_code=400,
                detail="No hay reporte para aprobar. Generá uno primero o enviá 'reporte_texto'.",
            )

        guardado = guardar_reporte_en_txt(texto, payload.nombre_base)

        chunks_indexados = 0
        if payload.indexar_en_rag:
            chunks_indexados = indexar_reporte(texto, guardado["nombre"])

        estado_reporte["ultima_aprobacion"] = {
            "timestamp": datetime.now().isoformat(),
            "archivo": guardado,
            "indexado": payload.indexar_en_rag,
            "chunks_indexados": chunks_indexados,
        }

        return {
            "ok": True,
            "mensaje": "Reporte aprobado y procesado correctamente.",
            "archivo": guardado,
            "indexado_en_rag": payload.indexar_en_rag,
            "chunks_indexados": chunks_indexados,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"No se pudo aprobar/indexar el reporte: {e}"
        )


@app.post("/api/reporte/rechazar")
def rechazar_reporte(payload: RechazarReporteRequest) -> Dict[str, Any]:
    estado_reporte["ultimo_reporte_texto"] = None
    estado_reporte["ultimas_instrucciones"] = ""
    estado_reporte["ultima_generacion_ts"] = None

    return {
        "ok": True,
        "mensaje": "Reporte descartado.",
        "motivo": payload.motivo,
    }


@app.get("/api/reporte/estado")
def estado_actual_reporte() -> Dict[str, Any]:
    return {
        "ok": True,
        "estado": {
            "hay_reporte_generado": bool(estado_reporte.get("ultimo_reporte_texto")),
            "ultimas_instrucciones": estado_reporte.get("ultimas_instrucciones", ""),
            "ultima_generacion_ts": estado_reporte.get("ultima_generacion_ts"),
            "ultima_aprobacion": estado_reporte.get("ultima_aprobacion"),
        },
    }


@app.post("/api/rag/chat")
def chat_rag(payload: ChatRAGRequest) -> Dict[str, Any]:
    try:
        data = responder_chat_rag(
            pregunta=payload.pregunta.strip(),
            n_chunks=payload.n_chunks,
            filtro_fuente=(payload.filtro_fuente or "").strip() or None,
        )

        return {
            "ok": True,
            "pregunta": payload.pregunta,
            "filtro_fuente": payload.filtro_fuente,
            **data,
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"No se pudo responder el chat RAG: {e}",
        )


# ============================================================
# EJECUCIÓN DIRECTA
# ============================================================
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
