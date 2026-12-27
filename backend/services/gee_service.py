from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

GEE_CATALOG = [
    {
        "id": "ECMWF/ERA5_LAND/HOURLY",
        "name": "ERA5-Land Hourly Reanalysis",
        "provider": "ECMWF / Copernicus C3S via Google Earth Engine",
        "resolution": "0.1° × 0.1° (~11.1 km)",
        "bands": ["total_precipitation_hourly", "temperature_2m", "volumetric_soil_water_layer_1"],
    },
    {
        "id": "UCSB-CHG/CHIRPS/DAILY",
        "name": "CHIRPS Daily Gridded Precipitation",
        "provider": "UCSB Climate Hazards Center via Google Earth Engine",
        "resolution": "0.05° × 0.05° (~5.5 km)",
        "bands": ["precipitation"],
    },
    {
        "id": "IMD/RAINFALL",
        "name": "IMD 0.25° Daily Gridded Rainfall",
        "provider": "India Meteorological Department via Google Earth Engine",
        "resolution": "0.25° × 0.25° (~25 km)",
        "bands": ["rainfall"],
    },
    {
        "id": "projects/soilgrids-isric",
        "name": "ISRIC SoilGrids 250m (pH, SOC, Sand, Silt, Clay, Bulk Density)",
        "provider": "ISRIC World Soil Information via Google Earth Engine",
        "resolution": "250 m (0–5 cm topsoil)",
        "bands": ["phh2o_0-5cm_mean", "soc_0-5cm_mean", "sand_0-5cm_mean", "silt_0-5cm_mean", "clay_0-5cm_mean", "bdod_0-5cm_mean"],
    },
]


def _credentials_path() -> Path:
    return Path(os.path.expanduser("~/.config/earthengine/credentials"))


def _has_credentials() -> bool:
    if _credentials_path().exists():
        return True
    if os.getenv("GEE_SERVICE_ACCOUNT_KEY") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        return True
    return False


def initialize_gee() -> tuple[bool, str | None]:
    """Initialize Google Earth Engine using available credentials. Never fabricates data."""
    try:
        import ee  # type: ignore
    except ImportError as exc:
        return False, f"earthengine-api is not installed: {exc}"

    project_id = os.getenv("GEE_PROJECT_ID") or "arinjoyg"
    sa_email = os.getenv("GEE_SERVICE_ACCOUNT_EMAIL")
    sa_key = os.getenv("GEE_SERVICE_ACCOUNT_KEY") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

    try:
        if sa_email and sa_key and Path(sa_key).exists():
            creds = ee.ServiceAccountCredentials(sa_email, sa_key)
            ee.Initialize(credentials=creds, project=project_id)
            return True, None
        if _credentials_path().exists():
            ee.Initialize(project=project_id)
            return True, None
        return False, "Google Earth Engine credentials not found. Run `earthengine authenticate` or set GEE_SERVICE_ACCOUNT_KEY."
    except Exception as exc:
        return False, str(exc)


def get_gee_status() -> dict[str, Any]:
    try:
        import ee  # type: ignore  # noqa: F401
        pkg_installed = True
    except ImportError:
        pkg_installed = False

    creds_present = _has_credentials()
    connected, err = initialize_gee() if pkg_installed else (False, "earthengine-api not installed")

    return {
        "status": "connected" if connected else ("auth_required" if pkg_installed else "unavailable"),
        "package_installed": pkg_installed,
        "credentials_present": creds_present,
        "project_id": os.getenv("GEE_PROJECT_ID") or "arinjoyg",
        "catalog": GEE_CATALOG,
        "auth_command": "earthengine authenticate",
        "error": err,
    }


def fetch_gee_era5_district(
    lat: float,
    lon: float,
    start_date: str,
    end_date: str,
) -> list[dict[str, Any]]:
    """Fetch daily ERA5-Land precipitation (mm), 2m temperature (°C), and soil moisture from GEE."""
    ok, err = initialize_gee()
    if not ok:
        raise RuntimeError(err or "Google Earth Engine is not initialized")

    import ee  # type: ignore

    point = ee.Geometry.Point([float(lon), float(lat)])
    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")
    n_days = max(1, min(31, (end_dt - start_dt).days + 1))

    collection = (
        ee.ImageCollection("ECMWF/ERA5_LAND/HOURLY")
        .filterBounds(point)
        .filterDate(start_date, (end_dt + timedelta(days=1)).strftime("%Y-%m-%d"))
        .select(["total_precipitation_hourly", "temperature_2m", "volumetric_soil_water_layer_1"])
    )

    def _daily_feature(offset: Any) -> Any:
        d = ee.Date(start_date).advance(offset, "day")
        day_col = collection.filterDate(d, d.advance(1, "day"))
        precip_img = day_col.select("total_precipitation_hourly").sum().multiply(1000.0)
        temp_img = day_col.select("temperature_2m").mean().subtract(273.15)
        soil_img = day_col.select("volumetric_soil_water_layer_1").mean()
        combined = precip_img.addBands(temp_img).addBands(soil_img)
        vals = combined.reduceRegion(
            reducer=ee.Reducer.first(),
            geometry=point,
            scale=11132,
        )
        return ee.Feature(None, vals).set("date", d.format("YYYY-MM-dd"))

    fc = ee.FeatureCollection(ee.List.sequence(0, n_days - 1).map(_daily_feature)).getInfo()
    records: list[dict[str, Any]] = []
    for feat in (fc or {}).get("features", []):
        props = feat.get("properties") or {}
        records.append(
            {
                "date": props.get("date"),
                "precipitation_mm": round(float(props["total_precipitation_hourly"]), 3)
                if props.get("total_precipitation_hourly") is not None
                else None,
                "temperature_c": round(float(props["temperature_2m"]), 2)
                if props.get("temperature_2m") is not None
                else None,
                "soil_moisture_m3m3": round(float(props["volumetric_soil_water_layer_1"]), 4)
                if props.get("volumetric_soil_water_layer_1") is not None
                else None,
                "source": "ECMWF/ERA5_LAND/HOURLY",
            }
        )

    return records


def fetch_gee_chirps_district(
    lat: float,
    lon: float,
    start_date: str,
    end_date: str,
) -> list[dict[str, Any]]:
    """Fetch daily CHIRPS precipitation (mm/day) from Google Earth Engine in a single batch."""
    ok, err = initialize_gee()
    if not ok:
        raise RuntimeError(err or "Google Earth Engine is not initialized")

    import ee  # type: ignore

    point = ee.Geometry.Point([float(lon), float(lat)])
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")
    col = (
        ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY")
        .filterBounds(point)
        .filterDate(start_date, (end_dt + timedelta(days=1)).strftime("%Y-%m-%d"))
        .select("precipitation")
    )

    def _to_feat(img: Any) -> Any:
        vals = img.reduceRegion(reducer=ee.Reducer.first(), geometry=point, scale=5566)
        return ee.Feature(None, vals).set("date", img.date().format("YYYY-MM-dd"))

    fc = col.map(_to_feat).getInfo()
    records: list[dict[str, Any]] = []
    for feat in (fc or {}).get("features", []):
        props = feat.get("properties") or {}
        p = props.get("precipitation")
        records.append(
            {
                "date": props.get("date"),
                "precipitation_mm": round(float(p), 3) if p is not None else None,
                "source": "UCSB-CHG/CHIRPS/DAILY",
            }
        )
    return records


def fetch_gee_soilgrids_district(lat: float, lon: float) -> dict[str, Any]:
    """Fetch ISRIC SoilGrids 250m topsoil (0-5 cm) properties from Google Earth Engine."""
    ok, err = initialize_gee()
    if not ok:
        raise RuntimeError(err or "Google Earth Engine is not initialized")

    import ee  # type: ignore

    point = ee.Geometry.Point([float(lon), float(lat)])
    ph = ee.Image("projects/soilgrids-isric/phh2o_mean").select("phh2o_0-5cm_mean")
    soc = ee.Image("projects/soilgrids-isric/soc_mean").select("soc_0-5cm_mean")
    sand = ee.Image("projects/soilgrids-isric/sand_mean").select("sand_0-5cm_mean")
    silt = ee.Image("projects/soilgrids-isric/silt_mean").select("silt_0-5cm_mean")
    clay = ee.Image("projects/soilgrids-isric/clay_mean").select("clay_0-5cm_mean")
    bdod = ee.Image("projects/soilgrids-isric/bdod_mean").select("bdod_0-5cm_mean")

    stack = ph.addBands([soc, sand, silt, clay, bdod])
    vals = stack.reduceRegion(reducer=ee.Reducer.first(), geometry=point, scale=250).getInfo() or {}

    return {
        "ph_h2o": round(float(vals["phh2o_0-5cm_mean"]) / 10.0, 2) if vals.get("phh2o_0-5cm_mean") is not None else None,
        "soc_g_kg": round(float(vals["soc_0-5cm_mean"]) / 10.0, 2) if vals.get("soc_0-5cm_mean") is not None else None,
        "sand_pct": round(float(vals["sand_0-5cm_mean"]) / 10.0, 1) if vals.get("sand_0-5cm_mean") is not None else None,
        "silt_pct": round(float(vals["silt_0-5cm_mean"]) / 10.0, 1) if vals.get("silt_0-5cm_mean") is not None else None,
        "clay_pct": round(float(vals["clay_0-5cm_mean"]) / 10.0, 1) if vals.get("clay_0-5cm_mean") is not None else None,
        "bulk_density_kg_dm3": round(float(vals["bdod_0-5cm_mean"]) / 100.0, 2) if vals.get("bdod_0-5cm_mean") is not None else None,
        "depth": "0-5 cm",
        "source": "ISRIC SoilGrids 250m (GEE)",
    }
