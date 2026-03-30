import os
import time

import chromadb
import pandas as pd
from openai import OpenAI

# --- CONFIGURACIÓN ---
LMSTUDIO_URL = "http://localhost:1234/v1"
EMBEDDING_MODEL = "text-embedding-embeddinggemma-300m"
LLM_MODEL = "lfm2.5-1.2b-instruct"
CSV_PATH = "documentos/ventas.csv"
REPORTES_DIR = "documentos/reportes_generados"

cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")
chroma = chromadb.PersistentClient(path="./chroma_db")
coleccion = chroma.get_or_create_collection(name="empresa_docs")

os.makedirs(REPORTES_DIR, exist_ok=True)


# --- CARGAR Y CALCULAR MÉTRICAS ---
def calcular_metricas(csv_path):
    df = pd.read_csv(csv_path, parse_dates=["fecha"])

    metricas = {}

    # Generales
    metricas["periodo_inicio"] = str(df["fecha"].min().date())
    metricas["periodo_fin"] = str(df["fecha"].max().date())
    metricas["total_ventas"] = round(df["total"].sum(), 2)
    metricas["total_transacciones"] = len(df)
    metricas["ticket_promedio"] = round(df["total"].mean(), 2)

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

    return metricas


# --- FORMATEAR MÉTRICAS PARA MOSTRAR ---
def mostrar_metricas(m):
    print(f"\n{'=' * 60}")
    print(f"  MÉTRICAS DEL CSV")
    print(f"{'=' * 60}")
    print(f"  Período       : {m['periodo_inicio']} → {m['periodo_fin']}")
    print(f"  Total ventas  : ${m['total_ventas']:,.2f}")
    print(f"  Transacciones : {m['total_transacciones']:,}")
    print(f"  Ticket promedio: ${m['ticket_promedio']:,.2f}")

    print(f"\n  📦 Por categoría:")
    for cat, total in m["por_categoria"].items():
        print(f"     {cat}: ${total:,.2f}")

    print(f"\n  🏆 Top 5 productos:")
    for prod, total in m["top_productos"].items():
        print(f"     {prod}: ${total:,.2f}")

    print(f"\n  👤 Por vendedor:")
    for vend, total in m["por_vendedor"].items():
        print(f"     {vend}: ${total:,.2f}")

    print(f"\n  📅 Tendencia mensual:")
    for mes, total in m["por_mes"].items():
        print(f"     {mes}: ${total:,.2f}")


# --- GENERAR REPORTE CON IA ---
def generar_con_ia(metricas, instrucciones_extra=""):
    prompt = f"""Generá un reporte empresarial profesional de ventas basado en estos datos reales:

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

{f"INSTRUCCIONES ADICIONALES: {instrucciones_extra}" if instrucciones_extra else ""}

El reporte debe incluir:
1. Resumen ejecutivo
2. Análisis de ventas por categoría
3. Productos destacados
4. Desempeño del equipo de ventas
5. Tendencia mensual y observaciones
6. Conclusiones y recomendaciones

Usá un tono profesional y basate SOLO en los datos proporcionados."""

    print("\n⏳ Generando reporte con IA...")
    t = time.time()
    respuesta = cliente.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {
                "role": "system",
                "content": "Sos un analista empresarial experto en ventas. Generás reportes claros, precisos y basados en datos reales.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1500,
    )
    t = time.time() - t
    print(f"✅ Reporte generado en {t:.1f}s")
    return respuesta.choices[0].message.content


# --- INDEXAR EN CHROMADB ---
def indexar_reporte(texto, nombre_archivo):
    print("\n⏳ Generando embedding e indexando en ChromaDB...")

    chunks = [texto[i : i + 800] for i in range(0, len(texto), 750)]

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
    print(f"✅ Reporte indexado en {len(chunks)} chunk(s)")


# --- FLUJO PRINCIPAL ---
print(f"\n{'=' * 60}")
print(f"  GENERADOR DE REPORTES — Ventas")
print(f"{'=' * 60}")

print(f"\n📊 Cargando datos de {CSV_PATH}...")
metricas = calcular_metricas(CSV_PATH)
mostrar_metricas(metricas)

reporte_actual = None
instrucciones = ""

while True:
    if reporte_actual is None:
        reporte_actual = generar_con_ia(metricas, instrucciones)

    # Mostrar preview
    print(f"\n{'=' * 60}")
    print(f"  PREVIEW DEL REPORTE")
    print(f"{'=' * 60}\n")
    print(reporte_actual)

    # Decisión humana
    print(f"\n{'─' * 60}")
    print("  ¿Qué querés hacer con este reporte?")
    print("  [A] Aprobar e indexar al RAG")
    print("  [P] Pedir cambios a la IA")
    print("  [R] Rechazar y salir")
    print(f"{'─' * 60}")

    decision = input("\nDecisión [A/P/R]: ").strip().upper()

    if decision == "A":
        # Guardar y indexar
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        nombre = f"reporte_ventas_{timestamp}"
        ruta_txt = os.path.join(REPORTES_DIR, f"{nombre}.txt")

        with open(ruta_txt, "w", encoding="utf-8") as f:
            f.write(reporte_actual)

        print(f"\n💾 Reporte guardado en: {ruta_txt}")
        indexar_reporte(reporte_actual, nombre)

        print(f"\n{'=' * 60}")
        print(f"  ✅ REPORTE APROBADO E INDEXADO")
        print(f"  Ya podés consultarlo con consultar_multi.py")
        print(f"{'=' * 60}\n")
        break

    elif decision == "P":
        instrucciones = input("\n¿Qué cambios querés? → ").strip()
        reporte_actual = generar_con_ia(metricas, instrucciones)

    elif decision == "R":
        print("\n❌ Reporte descartado.\n")
        break

    else:
        print("  Opción no válida. Escribí A, P o R.")
