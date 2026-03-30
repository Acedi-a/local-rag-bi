import time

import chromadb
import fitz  
from openai import OpenAI

# --- CONFIGURACIÓN ---
LMSTUDIO_URL = "http://localhost:1234/v1"
EMBEDDING_MODEL = "text-embedding-nomic-embed-text-v1.5@f32"
PDF_PATH = "documentos/archivo.pdf"
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100

cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")
chroma = chromadb.PersistentClient(path="./chroma_db")
coleccion = chroma.get_or_create_collection(name="informe_auip")

# --- EXTRAER TEXTO ---
print(f"\n{'=' * 60}")
print(f"  INDEXANDO PDF: {PDF_PATH}")
print(f"{'=' * 60}\n")

t_inicio_total = time.time()

print("📄 Extrayendo texto del PDF...")
doc = fitz.open(PDF_PATH)
texto_completo = ""
for num_pagina, pagina in enumerate(doc):
    texto = pagina.get_text()
    texto_completo += f"\n[Página {num_pagina + 1}]\n{texto}"

num_paginas = len(doc)
doc.close()
print(
    f"✅ Texto extraído: {len(texto_completo):,} caracteres | {num_paginas} páginas\n"
)


def crear_chunks(texto, chunk_size=800, overlap=100):
    """
    Chunking híbrido: primero divide por párrafos naturales,
    luego agrupa párrafos pequeños y parte los muy grandes.
    """
    # Paso 1 — dividir por doble salto de línea (párrafos naturales del PDF)
    parrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]

    chunks = []
    chunk_actual = ""

    for parrafo in parrafos:
        if len(chunk_actual) + len(parrafo) < chunk_size:
            chunk_actual += " " + parrafo
        else:
            if chunk_actual.strip():
                chunks.append(chunk_actual.strip())

            if len(parrafo) > chunk_size:
                inicio = 0
                while inicio < len(parrafo):
                    fin = inicio + chunk_size
                    chunks.append(parrafo[inicio:fin])
                    inicio = fin - overlap
            else:
                chunk_actual = parrafo

    # No olvidar el último chunk
    if chunk_actual.strip():
        chunks.append(chunk_actual.strip())

    return chunks


chunks = crear_chunks(texto_completo, CHUNK_SIZE, CHUNK_OVERLAP)

print(f"{'=' * 60}")
print(f"  CHUNKS GENERADOS: {len(chunks)}")
print(f"  Tamaño: {CHUNK_SIZE} chars | Overlap: {CHUNK_OVERLAP} chars")
print(f"{'=' * 60}\n")

# Mostrar preview de cada chunk
for i, chunk in enumerate(chunks):
    print(f"┌─ Chunk {i + 1}/{len(chunks)} {'─' * 40}")
    preview = " ".join(chunk.split())
    print(f"│ {preview[:300]}{'...' if len(preview) > 300 else ''}")
    print(f"└─ [{len(chunk)} caracteres]\n")

# --- INDEXAR ---
print(f"\n{'=' * 60}")
print(f"  GENERANDO EMBEDDINGS E INDEXANDO")
print(f"{'=' * 60}\n")

t_inicio_embed = time.time()

for i, chunk in enumerate(chunks):
    t_chunk = time.time()

    respuesta = cliente.embeddings.create(model=EMBEDDING_MODEL, input=chunk)
    vector = respuesta.data[0].embedding

    coleccion.add(
        ids=[f"auip_chunk_{i}"],
        embeddings=[vector],
        documents=[chunk],
        metadatas=[{"fuente": "Informe_AUIP_2017", "chunk_num": i}],
    )

    t_chunk_total = time.time() - t_chunk
    print(f"  ✓ Chunk {i + 1:>3}/{len(chunks)} indexado en {t_chunk_total:.2f}s")

t_total = time.time() - t_inicio_total
t_embed = time.time() - t_inicio_embed

print(f"\n{'=' * 60}")
print(f"  INDEXACIÓN COMPLETA")
print(f"  Chunks indexados : {len(chunks)}")
print(f"  Tiempo embeddings: {t_embed:.1f}s")
print(f"  Tiempo total     : {t_total:.1f}s")
print(f"  Promedio/chunk   : {t_embed / len(chunks):.2f}s")
print(f"{'=' * 60}\n")
