from fastapi import FastAPI, File, UploadFile, Form, BackgroundTasks
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import RealDictCursor
from google import genai
from google.genai import types
import os
import json
import uuid

# cargar .env
load_dotenv()

app = FastAPI()

DATABASE_URL = os.getenv("DATABASE_URL")

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
model_gemini = "models/gemini-2.5-flash"
qdrant = QdrantClient(
    url=os.getenv("QDRANT_URL"), 
    api_key=os.getenv("API_KEY_QDRANT"),
)

COLLECTION_NAME = "repo_embeddings"

ALLOWED_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",    
}

@app.get("/documentos")
def listar_documentos():

    conn = psycopg2.connect(
        DATABASE_URL,
        cursor_factory=RealDictCursor
    )

    cursor = conn.cursor()

    cursor.execute("""
        SELECT * 
        FROM repositorio.documentos d
    """)

    documentos = cursor.fetchall()

    cursor.close()
    conn.close()

    return documentos


async def extraer_contenido_gemini(file_bytes: bytes, content_type: str) -> dict:
    prompt = """
    Analiza visualmente este documento y extrae la siguiente información en formato JSON puro, sin bloques de código ni texto adicional:

    {
        "titulo": "título principal del documento, en caso de no encontrar un titulo adecuado puedes intuir un titulo segun el contenido del documento o iamgen, en casos extremos de no encontrar nada solo agrega 'Documento sin tutilo a presentar'",
        "descripcion": "descripción o resumen del contenido del documento",
        "codigo": "código, número de referencia, folio, o identificador que aparezca en el documento",
        "fecha_evento": "fecha del evento o documento en formato YYYY-MM-DD, null si no existe",
        "contenido_completo": "Contenido completo del contenido sin obviar nada"
    }

    Si algún campo no se encuentra en el documento, devuelve null en ese campo.
    Responde ÚNICAMENTE con el JSON, sin explicaciones ni texto extra.
    """
    response = client.models.generate_content(
        model=model_gemini,
        contents=[
            types.Part.from_bytes(data=file_bytes, mime_type=content_type),
            prompt
        ]
    )
    clean = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(clean)


def get_embedding(texto: str) -> list[float]:
    response = client.models.embed_content(
        model="models/gemini-embedding-001",
        contents=texto
    )
    return response.embeddings[0].values


def generar_embedding(contenido: str):
    try:
        if not qdrant.collection_exists(COLLECTION_NAME):
            qdrant.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=3072, distance=Distance.COSINE)
            )

        vector = get_embedding(contenido)
        qdrant.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload={"page_content": contenido}
                )
            ]
        )
    except Exception as e:
        print(f"Error generando embedding: {str(e)}")


@app.post("/embeddings-text")
async def generate_embeddings(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    try:
        content_type = file.content_type
        file_bytes = await file.read()
        data = await extraer_contenido_gemini(file_bytes, content_type)
        contenido_completo = data.pop("contenido_completo", None)
        if contenido_completo:
            background_tasks.add_task(generar_embedding, contenido_completo)

        return {
            "success": True,
            "message": "Los embeddings se estan generando en 2 plano correctamente..."
        }
    except Exception as e:
        return {
            "success":False,
            "message": "Ocurrio un error al generar los embeddings"
        }
    


@app.post("/extract-text")
async def extract_text(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    id_categoria: int = Form(...),
    id_usuario: int = Form(...),
    ruta_archivo: str = Form(...)
):
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    content_type = file.content_type

    if content_type not in ALLOWED_TYPES:
        return {"success": False, "message": "El tipo de archivo no es soportado."}

    try:
        file_bytes = await file.read()

        data = await extraer_contenido_gemini(file_bytes, content_type)
        contenido_completo = data.pop("contenido_completo", None)

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO repositorio.documentos 
                (id_categoria, id_usuario_registro, titulo, descripcion, codigo, fecha_documento, ruta_archivo)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id_documento
        """, (
            id_categoria,
            id_usuario,
            data.get("titulo"),
            data.get("descripcion"),
            data.get("codigo"),
            data.get("fecha_evento"),
            ruta_archivo
        ))
        id_documento = cursor.fetchone()["id_documento"]
        conn.commit()
        cursor.close()

        if contenido_completo:
            background_tasks.add_task(generar_embedding, contenido_completo)

        return {
            "success": True,
            "message": "Documento procesado e insertado correctamente.",
            "id_documento": id_documento,
            "data": data
        }

    except json.JSONDecodeError:
        return {"success": False, "message": "Gemini no devolvió un JSON válido."}

    except psycopg2.errors.ForeignKeyViolation:
        conn.rollback()
        return {"success": False, "message": "El id_categoria o id_usuario no existe en la base de datos."}

    except psycopg2.Error as e:
        conn.rollback()
        return {"success": False, "message": f"Error en base de datos: {str(e)}"}

    except Exception as e:
        return {"success": False, "message": f"Error inesperado: {str(e)}"}

    finally:
        conn.close()


@app.post("/chat")
async def chat(
    pregunta: str = Form(...)
):
    try:
        vector_pregunta = get_embedding(pregunta)

        resultados = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=vector_pregunta,
            limit=5
        ).points

        contexto = "\n\n".join([
            f"- {r.payload['page_content']}"
            for r in resultados
            if r.payload.get("page_content")
        ])

        prompt = f"""
            Eres un asistente inteligente de un sistema de repositorio digital de documentos.
            Puedes mantener conversaciones normales y también ayudar al usuario a encontrar 
            información sobre documentos almacenados como eventos, horarios, repositorios, 
            archivos, entre otros.

            Sigue estas reglas:
            - Si el usuario saluda o hace una pregunta general, responde de forma natural y amigable.
            - Si el usuario pregunta sobre algún documento, evento, horario o archivo, 
            usa el contexto proporcionado para responder con detalle.
            - Si hay contexto relevante, menciona la información encontrada de forma clara.
            - Si no hay contexto relevante o el contexto está vacío, simplemente responde 
            de forma natural sin mencionar que no encontraste documentos.
            - Responde siempre en texto plano, sin usar Markdown, sin asteriscos, sin símbolos 
            de formato, sin guiones como viñetas, sin negritas ni cursivas.

            CONTEXTO DE DOCUMENTOS:
            {contexto}

            PREGUNTA DEL USUARIO:
            {pregunta}
        """

        response = client.models.generate_content(
            model=model_gemini,
            contents=prompt
        )

        return {
            "success": True,
            "pregunta": pregunta,
            "respuesta": response.text
        }

    except Exception as e:
        return {"success": False, "message": f"Error inesperado: {str(e)}"}


@app.get("/modelos-embedding")
def listar_modelos():
    models = client.models.list()
    embedding_models = [
        m.name for m in models 
        if "embed" in m.name.lower() or "embedding" in m.name.lower()
    ]
    return {"modelos": embedding_models}

