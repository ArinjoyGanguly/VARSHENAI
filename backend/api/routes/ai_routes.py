from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/ai", tags=["Gemini AI Brief"])


class DistrictBriefRequest(BaseModel):
    district_name: str
    state_name: str | None = None
    observed_mm: float | None = None
    normal_mm: float | None = None
    departure_pct: float | None = None
    flood_level: str | None = None
    drought_level: str | None = None
    soil_ph: float | None = None
    soil_soc_g_kg: float | None = None
    era5_temp_c: float | None = None
    era5_soil_moisture: float | None = None


@router.get("/status")
def gemini_status() -> dict[str, Any]:
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    return {
        "configured": bool(key),
        "model": "gemini-3.5-flash-lite" if key else None,
        "instructions": None if key else "Set GEMINI_API_KEY in backend/.env and restart FastAPI.",
    }


@router.post("/district-brief")
def generate_district_brief(payload: DistrictBriefRequest) -> dict[str, Any]:
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        return {
            "status": "not_configured",
            "brief": None,
            "message": "GEMINI_API_KEY is not configured. Add it to backend/.env to enable Gemini AI climate briefs.",
        }

    prompt = (
        f"Analyze the verified climate & soil telemetry for {payload.district_name}"
        f"{f', {payload.state_name}' if payload.state_name else ''} in India. "
        f"Telemetry (use ONLY these exact numbers and units): "
        f"Observed Rainfall={payload.observed_mm} mm, IMD Normal={payload.normal_mm} mm, "
        f"Departure={payload.departure_pct}%, Flood Risk={payload.flood_level}, Drought Risk={payload.drought_level}, "
        f"Topsoil pH={payload.soil_ph}, Soil Organic Carbon={payload.soil_soc_g_kg} g/kg, "
        f"2m Air Temp={payload.era5_temp_c} °C, Soil Moisture={payload.era5_soil_moisture} m³/m³. "
        f"Return valid JSON with exactly 4 concise, natural-sounding string keys (no robotic intro, no markdown, no invented numbers): "
        f'"headline" (one crisp 8-12 word takeaway), '
        f'"rainfall_outlook" (1-2 sentences explaining rainfall departure and flood/drought risk), '
        f'"soil_agriculture" (1-2 sentences on soil pH, organic carbon, and crop moisture readiness), '
        f'"recommended_action" (1 practical sentence for local water/agricultural planning).'
    )
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
    }).encode("utf-8")
    last_err = "Gemini request failed"
    for model_name in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            raw_text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
            )
            structured: dict[str, Any] | None = None
            try:
                parsed = json.loads(raw_text)
                if isinstance(parsed, dict):
                    structured = parsed
            except Exception:
                structured = None
            return {
                "status": "ok",
                "model": model_name,
                "brief": structured.get("rainfall_outlook", raw_text) if structured else raw_text,
                "structured": structured,
            }
        except urllib.error.HTTPError as exc:
            last_err = f"Gemini API HTTP {exc.code}: {exc.reason}"
        except Exception as exc:
            last_err = str(exc)
    return {"status": "error", "brief": None, "structured": None, "message": last_err}
