import os
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from vision.war_room_agents import run_battle_war_room_bytes

app = FastAPI(title="S.C.O.U.T Vision API")


@app.get("/", response_class=HTMLResponse)
def root():
    return "<h3>S.C.O.U.T Vision Service is running.</h3><p>POST an image to /analyze or open /docs.</p>"


@app.post("/analyze")
async def analyze_village(file: UploadFile = File(...)):
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty file uploaded.")
    return run_battle_war_room_bytes(image_bytes)
