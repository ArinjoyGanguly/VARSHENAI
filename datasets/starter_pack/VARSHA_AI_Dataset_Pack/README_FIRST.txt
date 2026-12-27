VARSHA AI — DATASET STARTER PACK
================================

This is a source-linked acquisition pack, not a bundle of fabricated observations.
It contains a downloader for the official NWIC district-wise IMD CSV, a Google Earth
Engine export script for IMD + CHIRPS rainfall grids, source metadata, and setup notes.

WHY THE FULL DATA FILES ARE NOT ALL INSIDE THIS ZIP
The NWIC download endpoint did not permit automated retrieval in the build environment.
Some other official products require an Earth Engine account, Copernicus account, or
selection of a spatial/time subset before export. Rather than silently substituting
synthetic or unrelated data, this pack includes the exact official sources and scripts.

START HERE
1. Read DATASET_CATALOG.csv.
2. Install Python requirements: pip install -r requirements.txt
3. Run: python 06_Scripts/download_nwic_imd.py
4. For long-term spatial rainfall, open 06_Scripts/gee_export_imd_chirps.js in the
   Google Earth Engine Code Editor and export India-region GeoTIFF/CSV files.
5. Read 06_Scripts/INTEGRATION_NOTES.md before combining the datasets.

IMPORTANT FOR MODEL TRAINING
- Your previously used rainfall_districtwise_daily_imd.csv had about 118 dates
  (19 Aug–15 Dec 2026) in the inspected copy. That is useful for a live dashboard,
  but far too short for robust multi-year forecasting.
- Use long historical data (ideally 10+ years daily) for forecasting and anomaly models.
- Do not join grid-cell rainfall to district rows until you aggregate grid pixels using
  district boundaries and document the aggregation method.
- Keep observed IMD district rainfall and satellite/reanalysis estimates in separate
  source columns; they are not interchangeable measurements.

OFFICIAL SOURCES
- NWIC / IMD district daily rainfall: https://nwdp.nwic.gov.in/en/dataset/rainfall-daily-imd
- IMD gridded rainfall 1901–2024 (1 degree): https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_1_NetCDF.html
- IMD 0.25 degree rainfall in Google Earth Engine: https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL
- CHIRPS: https://www.chc.ucsb.edu/data/chirps
- ERA5-Land: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land
- SoilGrids: https://isric.org/explore/soilgrids
- India district daily rainfall historical resource (2009–2023 metadata):
  https://ckandev.indiadataportal.com/dataset/climate-data/resource/d97707e6-9309-46a5-ac31-e8482ce8f9eb
