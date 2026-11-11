"""Deploy the chapter's real release-policy computation as a bounded lab API."""

import json
import os
import socket
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from domain import evaluate

app = FastAPI(title="Chapter 39 isolated delivery lab")
PROFILE = json.loads(Path(__file__).with_name("profile.json").read_text())


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    wave_percent: int = Field(default=10, ge=1, le=100)


@app.get("/health")
def health():
    return {"status": "ready", "release": os.environ.get("LAB_RELEASE", "v1")}


@app.post("/evaluate")
def review(payload: Review):
    release = os.environ.get("LAB_RELEASE", "v1")
    if release == "broken-canary":
        raise HTTPException(503, "Deliberately broken synthetic canary")
    result = evaluate(PROFILE["records"][0], payload.model_dump())
    return {"release": release, "instance": socket.gethostname(), "evaluation": result}