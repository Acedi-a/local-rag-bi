import os
import time

import chromadb
import fitz
from openai import OpenAI

# --- CONFIGURACIÓN ---
LMSTUDIO_URL = "http://localhost:1234/v1"
EMBEDDING_MODEL = "text-embedding-embeddinggemma-300m"
CARPETA_DOCS = "documentos"
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100

cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")
chroma = chromadb.PersistentClient(path="./chroma_db")

# Una sola colección para todos los documentos
coleccion = chroma.get_or_create_collection(name="empresa_docs")


# --- CHUNKING HÍBRIDO (mismo del Paso 2) ---
def crear_chunks(texto, chunk_size=800, overlap=100):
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
                    chunks.append(parrafo[inicio : inicio + chunk_size])
                    inicio += chunk_size - overlap
            else:
                chunk_actual = parrafo
    if chunk_actual.strip():
        chunks.append(chunk_actual.strip())
    return chunks


# --- LEER TODOS LOS PDFs DE LA CARPETA ---
pdfs = [f for f in os.listdir(CARPETA_DOCS) if f.endswith(".pdf")]

if not pdfs:
    print("❌ No se encontraron PDFs en la carpeta documentos/")
    exit()

print(f"\n{'=' * 60}")
print(f"  INDEXACIÓN MÚLTIPLE — {len(pdfs)} documento(s) encontrado(s)")
print(f"{'=' * 60}")
for pdf in pdfs:
    print(f"  📄 {pdf}")
print()

t_inicio_total = time.time()
chunk_id_global = 0  # ID único para cada chunk de todos los documentos

for pdf in pdfs:
    ruta = os.path.join(CARPETA_DOCS, pdf)
    nombre_doc = os.path.splitext(pdf)[0]  

    print(f"\n{'─' * 60}")
    print(f"  Procesando: {pdf}")
    print(f"{'─' * 60}")

    # Extraer texto
    doc = fitz.open(ruta)
    num_paginas = len(doc)
    texto = ""
    for num_pag, pagina in enumerate(doc):
        texto += f"\n[Página {num_pag + 1}]\n{pagina.get_text()}"
    doc.close()

    print(f"  ✅ {num_paginas} páginas | {len(texto):,} caracteres")

    # Chunking
    chunks = crear_chunks(texto, CHUNK_SIZE, CHUNK_OVERLAP)
    print(f"  🔪 {len(chunks)} chunks generados")

    # Indexar con metadata de fuente
    t_doc = time.time()
    for i, chunk in enumerate(chunks):
        respuesta = cliente.embeddings.create(model=EMBEDDING_MODEL, input=chunk)
        vector = respuesta.data[0].embedding

        coleccion.add(
            ids=[f"doc_{chunk_id_global}"],
            embeddings=[vector],
            documents=[chunk],
            metadatas=[
                {
                    "fuente": nombre_doc,
                    "archivo": pdf,
                    "paginas": num_paginas,
                    "chunk_local": i,  # posición dentro del documento
                }
            ],
        )
        chunk_id_global += 1
        print(f"  Chunk {i + 1}/{len(chunks)}...", end="\r")

    t_doc = time.time() - t_doc
    print(f"  ✅ Indexado en {t_doc:.1f}s                    ")

t_total = time.time() - t_inicio_total
print(f"\n{'=' * 60}")
print(f"  INDEXACIÓN COMPLETA")
print(f"  Documentos  : {len(pdfs)}")
print(f"  Total chunks: {chunk_id_global}")
print(f"  Tiempo total: {t_total:.1f}s")
print(f"{'=' * 60}\n")
