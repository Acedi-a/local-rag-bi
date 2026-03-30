import chromadb
from openai import OpenAI

# --- CONFIGURACIÓN ---
LMSTUDIO_URL = "http://localhost:1234/v1"
EMBEDDING_MODEL = "text-embedding-nomic-embed-text-v1.5@f32"  # el nombre exacto como aparece en LM Studio

cliente = OpenAI(base_url=LMSTUDIO_URL, api_key="lm-studio")

chroma = chromadb.PersistentClient(path="./chroma_db")
coleccion = chroma.get_or_create_collection(name="reportes")

# --- CARGAR Y DIVIDIR EL DOCUMENTO ---
with open("documentos/reportes.txt", "r", encoding="utf-8") as f:
    texto = f.read()

# Dividimos por línea en blanco (cada párrafo = un chunk)
chunks = [c.strip() for c in texto.split("\n\n") if c.strip()]

print(f"📄 Total de chunks: {len(chunks)}\n")

# --- GENERAR EMBEDDINGS Y GUARDAR ---
for i, chunk in enumerate(chunks):
    print(f"Indexando chunk {i + 1}/{len(chunks)}...")

    respuesta = cliente.embeddings.create(model=EMBEDDING_MODEL, input=chunk)
    vector = respuesta.data[0].embedding
    coleccion.add(ids=[f"chunk_{i}"], embeddings=[vector], documents=[chunk])

print("\n✅ Indexación completa. ChromaDB guardado en ./chroma_db")
