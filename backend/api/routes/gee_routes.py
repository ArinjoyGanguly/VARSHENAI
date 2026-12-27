from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.data_pipeline.database.models import District
from backend.data_pipeline.database.session import get_db
from backend.services.gee_service import (
    fetch_gee_chirps_district,
    fetch_gee_era5_district,
    fetch_gee_soilgrids_district,
    get_gee_status,
)

router = APIRouter(prefix="/gee", tags=["google-earth-engine"])


@router.get("/status")
def gee_status():
    return get_gee_status()


@router.get("/district/{district_id}")
def gee_district_era5(
    district_id: str,
    start_date: str = Query("2026-12-01"),
    end_date: str = Query("2026-12-08"),
    db: Session = Depends(get_db),
):
    district = db.scalar(select(District).where(District.district_code == district_id))
    if not district or district.centroid_lat is None or district.centroid_lon is None:
        raise HTTPException(status_code=404, detail=f"District centroid not found for '{district_id}'.")

    status = get_gee_status()
    if status["status"] != "connected":
        raise HTTPException(
            status_code=503,
            detail=status.get("error") or "Google Earth Engine is not authenticated.",
        )

    try:
        records = fetch_gee_era5_district(
            lat=district.centroid_lat,
            lon=district.centroid_lon,
            start_date=start_date,
            end_date=end_date,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Google Earth Engine query failed: {exc}") from exc

    return {
        "district_id": district.district_code,
        "district_name": district.name,
        "centroid": [district.centroid_lat, district.centroid_lon],
        "dataset": "ECMWF/ERA5_LAND/HOURLY",
        "records": records,
    }


@router.get("/district/{district_id}/chirps")
def gee_district_chirps(
    district_id: str,
    start_date: str = Query("2026-11-01"),
    end_date: str = Query("2026-12-08"),
    db: Session = Depends(get_db),
):
    district = db.scalar(select(District).where(District.district_code == district_id))
    if not district or district.centroid_lat is None or district.centroid_lon is None:
        raise HTTPException(status_code=404, detail=f"District centroid not found for '{district_id}'.")

    status = get_gee_status()
    if status["status"] != "connected":
        raise HTTPException(
            status_code=503,
            detail=status.get("error") or "Google Earth Engine is not authenticated.",
        )

    try:
        records = fetch_gee_chirps_district(
            lat=district.centroid_lat,
            lon=district.centroid_lon,
            start_date=start_date,
            end_date=end_date,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Google Earth Engine CHIRPS query failed: {exc}") from exc

    return {
        "district_id": district.district_code,
        "district_name": district.name,
        "centroid": [district.centroid_lat, district.centroid_lon],
        "dataset": "UCSB-CHG/CHIRPS/DAILY",
        "records": records,
    }


@router.get("/district/{district_id}/soilgrids")
def gee_district_soilgrids(
    district_id: str,
    db: Session = Depends(get_db),
):
    district = db.scalar(select(District).where(District.district_code == district_id))
    if not district or district.centroid_lat is None or district.centroid_lon is None:
        raise HTTPException(status_code=404, detail=f"District centroid not found for '{district_id}'.")

    status = get_gee_status()
    if status["status"] != "connected":
        raise HTTPException(
            status_code=503,
            detail=status.get("error") or "Google Earth Engine is not authenticated.",
        )

    try:
        soil = fetch_gee_soilgrids_district(
            lat=district.centroid_lat,
            lon=district.centroid_lon,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Google Earth Engine SoilGrids query failed: {exc}") from exc

    return {
        "district_id": district.district_code,
        "district_name": district.name,
        "centroid": [district.centroid_lat, district.centroid_lon],
        "dataset": "ISRIC SoilGrids 250m",
        "soil": soil,
    }
