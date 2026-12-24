
import sys
import json
import asyncio
import requests

from datetime import date, datetime
from pathlib import Path
from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, HTTPException, Query

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import text

from src.assistant.routers.assistant import router as assistant_router

SRC = Path(__file__).resolve().parents[1]

for sub in ["database", "analytics"]:
    sys.path.insert(0, str(SRC / sub))

from db import get_engine
from vendor_risk import confidence, risk_band

AS_OF = date(2026, 12, 13)
PERIOD = "2025-2026"

app = FastAPI(

    title="Supply Chain and Vendor Risk API (portfolio prototype, SYNTHETIC data)"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://chainiq-phi.vercel.app",
        "http://localhost:5173",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(assistant_router)
