import time

import chromadb
from openai import OpenAI

# --- CONFIGURACIÓN ---
LMSTUDIO_URL = "http://localhost:1234/v1"
EMBEDDING_MODEL = "text-embedding-nomic-embed-text-v1.5@f32"
LLM_MODEL = "lfm2.5-1.2b-instruct"

cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")
chroma = chromadb.PersistentClient(path="./chroma_db")
coleccion = chroma.get_or_create_collection(name="informe_auip")


def buscar_chunks(pregunta, n_resultados=4):
    respuesta = cliente.embeddings.create(model=EMBEDDING_MODEL, input=pregunta)
    vector = respuesta.data[0].embedding
    resultados = coleccion.query(query_embeddings=[vector], n_results=n_resultados)
    return list(
        zip(
            resultados["documents"][0],
            resultados["metadatas"][0],
            resultados["distances"][0],  # similitud/distancia del vector
        )
    )


def preguntar(pregunta):
    print(f"\n{'=' * 60}")
    print(f"  PREGUNTA: {pregunta}")
    print(f"{'=' * 60}")

    # --- BÚSQUEDA EN CHROMADB ---
    t_busqueda = time.time()
    chunks_con_meta = buscar_chunks(pregunta)
    t_busqueda = time.time() - t_busqueda

    print(f"\n🔍 Búsqueda vectorial completada en {t_busqueda:.3f}s\n")

    # --- MOSTRAR CHUNKS RECUPERADOS ---
    print(f"{'─' * 60}")
    print(f"  CONTEXTO RECUPERADO ({len(chunks_con_meta)} chunks)")
    print(f"{'─' * 60}")

    contexto = ""
    for idx, (doc, meta, distancia) in enumerate(chunks_con_meta):
        similitud = 1 - distancia  # convertimos distancia a similitud (0-1)
        print(f"\n  📎 Chunk #{meta['chunk_num']} | Similitud: {similitud:.3f}")
        print(f"  Fuente: {meta['fuente']}")
        print(f"  {'·' * 50}")
        # Mostramos el texto completo del chunk
        texto_limpio = " ".join(doc.split())
        print(f"  {texto_limpio}")
        print(f"  {'·' * 50}")
        contexto += doc + "\n\n"

    # --- LLAMADA AL LLM ---
    print(f"\n{'─' * 60}")
    print(f"  GENERANDO RESPUESTA...")
    print(f"{'─' * 60}\n")

    prompt_sistema = """Sos un asistente que responde preguntas sobre informes institucionales.
Respondé SOLO con información del contexto proporcionado.
Si no encontrás la información, decí claramente que no está disponible.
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

    respuesta_texto = respuesta.choices[0].message.content

    print(f"🤖 RESPUESTA:\n")
    print(f"  {respuesta_texto}")

    # --- MÉTRICAS FINALES ---
    t_total = t_busqueda + t_llm
    print(f"\n{'─' * 60}")
    print(f"  ⏱  TIEMPOS DE EJECUCIÓN")
    print(f"  Búsqueda vectorial : {t_busqueda:.3f}s")
    print(f"  Generación LLM     : {t_llm:.3f}s")
    print(f"  TOTAL              : {t_total:.3f}s")
    print(f"{'─' * 60}\n")


# --- LOOP ---
print(f"\n{'=' * 60}")
print(f"  RAG — Informe AUIP 2017")
print(f"  Modelo: {LLM_MODEL}")
print(f"{'=' * 60}")
print("  Escribí 'salir' para terminar\n")

while True:
    pregunta = input("Pregunta: ").strip()
    if pregunta.lower() == "salir":
        break
    if pregunta:
        preguntar(pregunta)
