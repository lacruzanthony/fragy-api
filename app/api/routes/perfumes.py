from uuid import UUID
from fastapi import APIRouter, File, UploadFile, HTTPException
from pydantic import BaseModel
from app.services import recognition
from app.services.recognition import scan_perfume
from app.services.exceptions import (
    ImageUnreadableError, 
    PerfumeNotFoundError, 
    ServiceError,
    SessionNotFoundError
)
from app.services.supabase import supabase_client

router = APIRouter()

@router.post("/identify")
async def identify_perfume(file: UploadFile = File(...)):
    try:
        image_bytes = await file.read()
        perfume = await scan_perfume(image_bytes)
        
        return {
            "id": perfume.get("id"),
            "perfume": {
                "name": perfume.get("name"),
                "brand": perfume.get("brand"),
            }
        }

    except ImageUnreadableError as e:
        raise HTTPException(
            status_code=422, 
            detail="Could not clearly identify the perfume bottle. Please try a clearer photo."
        )
    except PerfumeNotFoundError as e:
        raise HTTPException(
            status_code=404, 
            detail="Perfume identified but not found in our database."
        )
    except ServiceError as e:
        raise HTTPException(
            status_code=500, 
            detail="The identification service is currently unavailable."
        )
    except Exception as e:
        print(f"Unexpected error: {e}")
        raise HTTPException(
            status_code=500, 
            detail="An unexpected error occurred during identification."
        )

class Answer(BaseModel):
    answer: str

def _question_provider():
    """Only our own recognizer can ask questions."""
    if not hasattr(recognition._vision, "start"):
        raise HTTPException(status_code=501, detail="The configured AI provider does not support questions.")
    return recognition._vision

# /recognize is /identify with questions: when unsure, it returns what to ask the user
# instead of accepting the best candidate. The content comes from the recognizer unchanged.
@router.post("/recognize")
async def recognize_perfume(file: UploadFile = File(...)):
    provider = _question_provider()
    try:
        return await provider.start(await file.read())
    except ImageUnreadableError:
        raise HTTPException(status_code=422, detail="Could not clearly identify the perfume bottle. Please try a clearer photo.")
    except ServiceError as e:
        print(f"Recognizer error: {e}")
        raise HTTPException(status_code=500, detail="The identification service is currently unavailable.")

@router.post("/recognize/{session}")
async def answer_question(session: UUID, body: Answer):
    provider = _question_provider()
    try:
        return await provider.answer(session.hex, body.answer)
    except SessionNotFoundError:
        raise HTTPException(status_code=404, detail="The session has expired or already finished. Send the photo again.")
    except ServiceError as e:
        print(f"Recognizer error: {e}")
        raise HTTPException(status_code=500, detail="The identification service is currently unavailable.")

@router.get("/{perfume_id}")
async def get_perfume(perfume_id: int):
    try:
        response = supabase_client.table("perfumes") \
            .select("*") \
            .eq("id", perfume_id) \
            .execute()

        if not response.data:
            raise HTTPException(status_code=404, detail="Perfume metadata not found.")

        perfume = response.data[0]

        # Filas importadas antes del arreglo del importador guardan espacios sobrantes.
        return {
            "id": perfume.get("id"),
            "name": (perfume.get("name") or "").strip(),
            "brand": (perfume.get("brand") or "").strip(),
            "image_url": perfume.get("image_url"),
            "notes": {
                "top": perfume.get("notes_top"),
                "heart": perfume.get("notes_heart"),
                "base": perfume.get("notes_base"),
                "flat": perfume.get("notes_flat"),
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error querying Supabase: {e}")
        raise HTTPException(status_code=500, detail="Error retrieving perfume metadata.")
