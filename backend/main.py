from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalyseRequest(BaseModel):
    text: str

@app.post("/api/getAnalyse")
def analyse(request: AnalyseRequest):
    return {"message": "Hallo von Backend!", "text": request.text}