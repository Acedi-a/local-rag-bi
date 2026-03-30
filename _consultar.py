import chromadb
from openai import OpenAI

# --- CONFIGURACIÓN ---
LMSTUDIO_URL = "http://localhost:1234/v1"
EMBEDDING_MODEL = (
    "text-embedding-nomic-embed-text-v1.5@q4_k_m" 
)
LLM_MODEL = "lfm2.5-1.2b-instruct"  # el nombre exacto como aparece en LM Studio

cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")

# Conectamos a la base ya indexada
chroma = chromadb.PersistentClient(path="./chroma_db")
coleccion = chroma.get_or_create_collection(name="reportes")


def buscar_chunks(pregunta, n_resultados=2):
    """Convierte la pregunta a vector y busca los chunks más similares."""
    respuesta = cliente.embeddings.create(model=EMBEDDING_MODEL, input=pregunta)
    vector = respuesta.data[0].embedding

    resultados = coleccion.query(query_embeddings=[vector], n_results=n_resultados)
    return resultados["documents"][0]  # lista de chunks relevantes


def preguntar(pregunta):
    """Busca contexto relevante y le pregunta al LLM."""
    print(f"\n🔍 Buscando contexto para: '{pregunta}'")

    chunks = buscar_chunks(pregunta)
    contexto = "\n\n".join(chunks)

    print(f"📄 Contexto encontrado:\n{contexto}\n")
    print("🤖 Respuesta del modelo:")

    prompt_sistema = """Sos un asistente empresarial.
Respondé SOLO basándote en la información del contexto proporcionado.
Si la información no está en el contexto, decí que no tenés esos datos.
Respondé de forma clara y concisa."""

    respuesta = cliente.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": prompt_sistema},
            {
                "role": "user",
                "content": f"Contexto:\n{contexto}\n\nPregunta: {pregunta}",
            },
        ],
        temperature=0.3, 
    )

    print(respuesta.choices[0].message.content)


# --- LOOP DE PREGUNTAS ---
print("=== RAG Empresarial - Chat con tus reportes ===")
print("Escribí 'salir' para terminar\n")

while True:
    pregunta = input("Pregunta: ").strip()
    if pregunta.lower() == "salir":
        break
    if pregunta:
        preguntar(pregunta)
