# VARSHAAI Data Acquisition & Source Attribution Guide

Generated: `2026-12-24T07:50:57.765630+00:00`

## IMD District-Wise Daily Rainfall CSV (`imd_district_csv`)
- **Provider:** India Meteorological Department (IMD)
- **Resolution:** District-level administrative units
- **Temporal Coverage:** Detected dynamically from ingested CSV
- **Official URL:** https://mausam.imd.gov.in/
- **License:** IMD Open Data / Research Attribution
- **Current Status:** `available`
- **Detected Local Files:** 1
- **Acquisition Instructions:** Place the IMD district-wise daily CSV file inside backend/data/raw/.

## geoBoundaries India ADM2 District Polygons (`geoboundaries_ind_adm2`)
- **Provider:** geoBoundaries / Pathways Data / lgdirectory.gov.in
- **Resolution:** Vector Polygons (EPSG:4326)
- **Temporal Coverage:** 2021 Boundary Snapshot (Build Nov 2026)
- **Official URL:** https://www.geoboundaries.org/
- **License:** Open Data Commons Open Database License 1.0 (ODbL)
- **Current Status:** `available`
- **Detected Local Files:** 1
- **Acquisition Instructions:** Download via https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/ into backend/data/raw/boundaries/.

## IMD Historical 0.25° Gridded Rainfall (NetCDF) (`imd_gridded_netcdf`)
- **Provider:** India Meteorological Department (IMD), Pune
- **Resolution:** 0.25° × 0.25° (~25 km)
- **Temporal Coverage:** 1901 – Present (Yearly NetCDF files)
- **Official URL:** https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html
- **License:** IMD Research & Academic Data Terms
- **Current Status:** `available`
- **Detected Local Files:** 5
- **Acquisition Instructions:** IMD Pune serves yearly NetCDF4 files via interactive web download at https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html. Download desired yearly .nc files (e.g., RF25_ind2023_rfp25.nc) and place them in backend/data/raw/imd_netcdf/.

## CHIRPS v3 / v2.0 Gridded Precipitation (`chirps`)
- **Provider:** UC Santa Barbara Climate Hazards Center (CHC)
- **Resolution:** 0.05° × 0.05° (~5.5 km)
- **Temporal Coverage:** 1981 – Near Real-Time
- **Official URL:** https://www.chc.ucsb.edu/data
- **License:** Public Domain
- **Current Status:** `available`
- **Detected Local Files:** 2
- **Acquisition Instructions:** Download CHIRPS daily/monthly NetCDF or GeoTIFF files from https://data.chc.ucsb.edu/products/CHIRPS-2.0/ or CHIRPS v3 releases and place them in backend/data/raw/chirps/ (India bounding box or global subset).

## ERA5-Land Hourly / Daily Reanalysis (`era5_land`)
- **Provider:** ECMWF / Copernicus Climate Change Service
- **Resolution:** 0.1° × 0.1° (~9 km)
- **Temporal Coverage:** 1950 – Present
- **Official URL:** https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_HOURLY
- **License:** Copernicus C3S License
- **Current Status:** `planned`
- **Detected Local Files:** 0
- **Acquisition Instructions:** Export ERA5-Land NetCDF subsets via Copernicus CDS API (requires CDS API key) or Google Earth Engine (ECMWF/ERA5_LAND/HOURLY) and place .nc files in backend/data/raw/era5_land/.
