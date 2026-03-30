import time

import chromadb
from openai import OpenAI

# --- CONFIGURACIÓN ---
LMSTUDIO_URL = "http://localhost:1234/v1"
EMBEDDING_MODEL = "text-embedding-embeddinggemma-300m"
LLM_MODEL = "lfm2.5-1.2b-instruct"
N_CHUNKS = 4  # cuántos chunks recuperar por pregunta

cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")
chroma = chromadb.PersistentClient(path="./chroma_db")
coleccion = chroma.get_or_create_collection(name="empresa_docs")


def buscar_chunks(pregunta, n=N_CHUNKS, filtro_fuente=None):
    respuesta = cliente.embeddings.create(model=EMBEDDING_MODEL, input=pregunta)
    vector = respuesta.data[0].embedding

    # Si el usuario quiere filtrar por documento específico
    where = {"fuente": filtro_fuente} if filtro_fuente else None

    resultados = coleccion.query(query_embeddings=[vector], n_results=n, where=where)
    return list(
        zip(
            resultados["documents"][0],
            resultados["metadatas"][0],
            resultados["distances"][0],
        )
    )


def preguntar(pregunta, filtro_fuente=None):
    print(f"\n{'=' * 60}")
    print(f"  PREGUNTA: {pregunta}")
    if filtro_fuente:
        print(f"  FILTRO: solo en '{filtro_fuente}'")
    print(f"{'=' * 60}")

    t_busqueda = time.time()
    chunks = buscar_chunks(pregunta, filtro_fuente=filtro_fuente)
    t_busqueda = time.time() - t_busqueda

    print(f"\n🔍 Búsqueda completada en {t_busqueda:.3f}s\n")
    print(f"{'─' * 60}")
    print(f"  CONTEXTO RECUPERADO ({len(chunks)} chunks)")
    print(f"{'─' * 60}")

    contexto = ""
    fuentes_usadas = set()

    for doc, meta, distancia in chunks:
        similitud = 1 - distancia
        fuente = meta["fuente"]
        fuentes_usadas.add(fuente)

        print(
            f"\n  📎 Fuente: {fuente} | Chunk local #{meta['chunk_local']} | Similitud: {similitud:.3f}"
        )
        print(f"  {'·' * 50}")
        print(f"  {' '.join(doc.split())[:400]}{'...' if len(doc) > 400 else ''}")
        print(f"  {'·' * 50}")

        contexto += f"[Fuente: {fuente}]\n{doc}\n\n"

    print(f"\n{'─' * 60}")
    print(f"  GENERANDO RESPUESTA...")
    print(f"{'─' * 60}\n")

    prompt_sistema = """Eres un asistente empresarial que responde preguntas basándose en reportes e informes internos.
Respondé SOLO con información del contexto proporcionado.
Cuando uses información de un documento específico, mencioná su nombre como fuente.
Si no encuentras la información, mencionalo claramente.
Sé preciso con números y datos concretos."""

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
    t_llm = time.time() - t_llm

    print(f"🤖 RESPUESTA:\n\n  {respuesta.choices[0].message.content}")
    print(f"\n{'─' * 60}")
    print(f"  📚 Fuentes consultadas: {', '.join(fuentes_usadas)}")
    print(
        f"  ⏱  Búsqueda: {t_busqueda:.3f}s | LLM: {t_llm:.3f}s | Total: {t_busqueda + t_llm:.3f}s"
    )
    print(f"{'─' * 60}\n")


# --- LOOP ---
print(f"\n{'=' * 60}")
print(f"  RAG MULTI-DOCUMENTO")
print(f"  Modelo: {LLM_MODEL}")
print(f"{'=' * 60}")
print("  Comandos:")
print("  - Escribí tu pregunta normalmente")
print("  - '@nombre_doc pregunta' para filtrar por documento")
print("  - 'salir' para terminar\n")

while True:
    entrada = input("Pregunta: ").strip()
    if not entrada:
        continue
    if entrada.lower() == "salir":
        break

    # Detectar filtro por documento con @
    filtro = None
    if entrada.startswith("@"):
        partes = entrada.split(" ", 1)
        filtro = partes[0][1:]  # nombre sin el @
        entrada = partes[1] if len(partes) > 1 else ""

    if entrada:
        preguntar(entrada, filtro_fuente=filtro)
