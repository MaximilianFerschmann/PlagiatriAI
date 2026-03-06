from fastapi import FastAPI

app = FastAPI()  # ← "app" muss genau so heißen!

@app.get("/api/hello")
def hello():
    return {"message": "Hallo von Backend!"}