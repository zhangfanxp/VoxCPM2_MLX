"""Single-model OpenAI-style TTS API for the local MLX VoxCPM2 model."""

from __future__ import annotations

import asyncio
import io
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import mlx.core as mx
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from mlx_audio.audio_io import write as write_audio
from mlx_audio.utils import load_model

MODEL_DIR = Path(os.environ.get("VOXCPM_MODEL_DIR", "models/VoxCPM2-8bit")).resolve()
MODEL_ID = str(MODEL_DIR)
model = None
inference_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mlx-inference")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global model
    if not (MODEL_DIR / "config.json").is_file():
        raise RuntimeError(
            f"VoxCPM2 files not found in {MODEL_DIR}. Run ./download-model.sh first."
        )
    print(f"Loading VoxCPM2 model from {MODEL_DIR} ...", flush=True)
    loop = asyncio.get_running_loop()
    model = await loop.run_in_executor(inference_executor, load_model, MODEL_ID)
    print("VoxCPM2 is ready.", flush=True)
    yield
    model = None
    inference_executor.shutdown(wait=True)


app = FastAPI(title="VoxCPM2 LAN TTS", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class SpeechRequest(BaseModel):
    model: str | None = None
    input: str = Field(min_length=1, max_length=5000)
    voice: str | None = Field(
        default=None,
        description="Optional natural language voice description; used as instruct if instruct is omitted.",
    )
    instruct: str | None = None
    ref_audio: str | None = Field(
        default=None,
        description="Reference audio path readable by the Mac running this service.",
    )
    ref_text: str | None = None
    cfg_value: float = Field(default=2.0, ge=2.0, le=10.0)
    inference_timesteps: int = Field(default=7, ge=1, le=30)
    seed: int | None = Field(default=None, ge=0, le=4_294_967_295)
    max_tokens: int = Field(default=2000, ge=2, le=10000)
    response_format: Literal["wav", "mp3", "flac", "ogg", "opus"] = "wav"


CONTENT_TYPES = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "flac": "audio/flac",
    "ogg": "audio/ogg",
    "opus": "audio/opus",
}


@app.get("/health")
def health():
    return {"status": "ok" if model is not None else "loading", "model": MODEL_ID}


@app.get("/v1/models")
def list_models():
    return {"object": "list", "data": [{"id": MODEL_ID, "object": "model"}]}


def generate_audio(request: SpeechRequest, text: str) -> tuple[bytes, int]:
    if model is None:
        raise RuntimeError("Model is not loaded")
    kwargs = {
        "max_tokens": request.max_tokens,
        "inference_timesteps": request.inference_timesteps,
        "cfg_value": request.cfg_value,
        "instruct": request.instruct or request.voice,
        "ref_audio": request.ref_audio,
        "ref_text": request.ref_text,
    }
    if request.seed is not None:
        mx.random.seed(request.seed)
    results = list(model.generate(text, **kwargs))
    if not results:
        raise ValueError("The model returned no audio")
    audio = np.concatenate([np.asarray(result.audio) for result in results])
    sample_rate = results[-1].sample_rate
    audio_file = io.BytesIO()
    write_audio(audio_file, audio, sample_rate, format=request.response_format)
    audio_file.seek(0)
    return audio_file.read(), sample_rate


@app.post("/v1/audio/speech")
async def synthesize(request: SpeechRequest):
    if model is None:
        raise HTTPException(status_code=503, detail="Model is not loaded")
    text = request.input.strip()
    if not text:
        raise HTTPException(status_code=422, detail="input must not be blank")
    if request.ref_audio and not Path(request.ref_audio).is_file():
        raise HTTPException(
            status_code=400,
            detail="ref_audio must be a file path readable on the server Mac",
        )
    if request.ref_text and not request.ref_audio:
        raise HTTPException(status_code=400, detail="ref_text requires ref_audio")
    try:
        audio_bytes, sample_rate = await asyncio.get_running_loop().run_in_executor(
            inference_executor, generate_audio, request, text
        )
        return Response(
            content=audio_bytes,
            media_type=CONTENT_TYPES[request.response_format],
            headers={"X-Audio-Sample-Rate": str(sample_rate)},
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech generation failed: {exc}") from exc
