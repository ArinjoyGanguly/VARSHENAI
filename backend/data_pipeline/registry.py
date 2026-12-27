from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from backend.config.settings import RAW_DATA_DIR, REGISTRY_PATH


@dataclass(frozen=True)
class DatasetRegistryEntry:
    source_key: str
    name: str
    full_name: str
    provider: str
    resolution: str
    temporal_coverage: str
    official_url: str
    license: str
    local_glob: str
    availability_status: str  # available | manual_required | planned
    acquisition_instructions: str
    file_format: str


DEFAULT_REGISTRY_ENTRIES: list[DatasetRegistryEntry] = [
    DatasetRegistryEntry(
        source_key="imd_district_csv",
        name="IMD District-Wise Daily Rainfall CSV",
        full_name="India Meteorological Department District-Wise Daily, Weekly, Cumulative & Monthly Rainfall",
        provider="India Meteorological Department (IMD)",
        resolution="District-level administrative units",
        temporal_coverage="Detected dynamically from ingested CSV",
        official_url="https://mausam.imd.gov.in/",
        license="IMD Open Data / Research Attribution",
        local_glob="rainfall_districtwise_daily_imd*.csv",
        availability_status="available",
        acquisition_instructions="Place the IMD district-wise daily CSV file inside backend/data/raw/.",
        file_format="CSV",
    ),
    DatasetRegistryEntry(
        source_key="geoboundaries_ind_adm2",
        name="geoBoundaries India ADM2 District Polygons",
        full_name="geoBoundaries Open Administrative Level 2 (District) & Level 1 (State) Polygons for India",
        provider="geoBoundaries / Pathways Data / lgdirectory.gov.in",
        resolution="Vector Polygons (EPSG:4326)",
        temporal_coverage="2021 Boundary Snapshot (Build Nov 2026)",
        official_url="https://www.geoboundaries.org/",
        license="Open Data Commons Open Database License 1.0 (ODbL)",
        local_glob="boundaries/geoBoundaries-IND-ADM2*.geojson",
        availability_status="available",
        acquisition_instructions="Download via https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/ into backend/data/raw/boundaries/.",
        file_format="GeoJSON",
    ),
    DatasetRegistryEntry(
        source_key="imd_gridded_netcdf",
        name="IMD Historical 0.25° Gridded Rainfall (NetCDF)",
        full_name="IMD High Spatial Resolution (0.25° × 0.25°) Long Period Daily Gridded Rainfall Dataset",
        provider="India Meteorological Department (IMD), Pune",
        resolution="0.25° × 0.25° (~25 km)",
        temporal_coverage="1901 – Present (Yearly NetCDF files)",
        official_url="https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html",
        license="IMD Research & Academic Data Terms",
        local_glob="imd_netcdf/*.nc",
        availability_status="manual_required",
        acquisition_instructions=(
            "IMD Pune serves yearly NetCDF4 files via interactive web download at "
            "https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html. Download desired yearly "
            ".nc files (e.g., RF25_ind2023_rfp25.nc) and place them in backend/data/raw/imd_netcdf/."
        ),
        file_format="NetCDF4 (.nc)",
    ),
    DatasetRegistryEntry(
        source_key="chirps",
        name="CHIRPS v3 / v2.0 Gridded Precipitation",
        full_name="Climate Hazards Center InfraRed Precipitation with Station Data",
        provider="UC Santa Barbara Climate Hazards Center (CHC)",
        resolution="0.05° × 0.05° (~5.5 km)",
        temporal_coverage="1981 – Near Real-Time",
        official_url="https://www.chc.ucsb.edu/data",
        license="Public Domain",
        local_glob="chirps/*.nc",
        availability_status="planned",
        acquisition_instructions=(
            "Download CHIRPS daily/monthly NetCDF or GeoTIFF files from "
            "https://data.chc.ucsb.edu/products/CHIRPS-2.0/ or CHIRPS v3 releases and place them in "
            "backend/data/raw/chirps/ (India bounding box or global subset)."
        ),
        file_format="NetCDF / GeoTIFF",
    ),
    DatasetRegistryEntry(
        source_key="era5_land",
        name="ERA5-Land Hourly / Daily Reanalysis",
        full_name="ECMWF Copernicus C3S ERA5-Land Climate Variables (Precipitation, Temperature, Soil Moisture)",
        provider="ECMWF / Copernicus Climate Change Service",
        resolution="0.1° × 0.1° (~9 km)",
        temporal_coverage="1950 – Present",
        official_url="https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_HOURLY",
        license="Copernicus C3S License",
        local_glob="era5_land/*.nc",
        availability_status="planned",
        acquisition_instructions=(
            "Export ERA5-Land NetCDF subsets via Copernicus CDS API (requires CDS API key) or "
            "Google Earth Engine (ECMWF/ERA5_LAND/HOURLY) and place .nc files in backend/data/raw/era5_land/."
        ),
        file_format="NetCDF / GRIB",
    ),
]


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


class DatasetRegistry:
    def __init__(self, raw_dir: Path | None = None, registry_path: Path | None = None):
        self.raw_dir = raw_dir or RAW_DATA_DIR
        self.registry_path = registry_path or REGISTRY_PATH
        self.entries = list(DEFAULT_REGISTRY_ENTRIES)

    def discover_files(self, source_key: str) -> list[Path]:
        entry = self.get_entry(source_key)
        if not entry:
            return []
        matches = sorted(self.raw_dir.glob(entry.local_glob))
        # Also detect .tif/.tiff for CHIRPS if placed
        if source_key == "chirps":
            matches.extend(sorted(self.raw_dir.glob("chirps/*.tif")))
            matches.extend(sorted(self.raw_dir.glob("chirps/*.tiff")))
        return sorted(set(p for p in matches if p.is_file()))

    def get_entry(self, source_key: str) -> DatasetRegistryEntry | None:
        for entry in self.entries:
            if entry.source_key == source_key:
                return entry
        return None

    def inspect_all(self) -> list[dict[str, Any]]:
        snapshot: list[dict[str, Any]] = []
        for entry in self.entries:
            files = self.discover_files(entry.source_key)
            file_records = [
                {
                    "path": str(f.relative_to(self.raw_dir)) if f.is_relative_to(self.raw_dir) else str(f),
                    "size_bytes": f.stat().st_size,
                    "sha256": compute_sha256(f),
                }
                for f in files
            ]
            effective_status = "available" if file_records else entry.availability_status
            if not file_records and entry.availability_status == "available":
                effective_status = "missing_local_file"
            payload = asdict(entry)
            payload["effective_status"] = effective_status
            payload["detected_files"] = file_records
            snapshot.append(payload)
        return snapshot

    def write_registry_json(self) -> Path:
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "platform": "VARSHAAI",
            "registry_version": "1.0.0",
            "sources": self.inspect_all(),
        }
        with self.registry_path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        return self.registry_path
