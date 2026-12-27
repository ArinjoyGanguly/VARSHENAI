// VARSHA AI — Google Earth Engine starter export
// Run at https://code.earthengine.google.com/ after enabling Earth Engine.
// Export IMD and CHIRPS as separate products. Do NOT treat them as identical sources.

var india = ee.Geometry.Rectangle([68.0, 6.0, 98.0, 37.5], null, false);
var start = '2001-01-01';
var end = '2025-01-01';

// IMD 0.25-degree daily rainfall (daily accumulated rainfall; mm).
var imd = ee.ImageCollection('IMD/RAINFALL')
  .filterDate(start, end)
  .filterBounds(india);
print('IMD collection', imd.limit(3));

// CHIRPS daily precipitation (mm/day), separate satellite/gauge product.
var chirps = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY')
  .filterDate(start, end)
  .filterBounds(india);
print('CHIRPS collection', chirps.limit(3));

// Example monthly accumulation export for a selected year/month.
// Change year/month, then Run. For daily export, select a date and export that image.
var year = 2024;
var month = 7;
var monthStart = ee.Date.fromYMD(year, month, 1);
var monthEnd = monthStart.advance(1, 'month');

var imdMonthly = imd.filterDate(monthStart, monthEnd).sum().clip(india);
var chirpsMonthly = chirps.filterDate(monthStart, monthEnd).sum().clip(india);

Map.centerObject(india, 4);
Map.addLayer(imdMonthly, {min: 0, max: 1000, palette: ['white', 'cyan', 'blue', 'purple']}, 'IMD monthly total');
Map.addLayer(chirpsMonthly, {min: 0, max: 1000, palette: ['white', 'yellow', 'orange', 'red']}, 'CHIRPS monthly total');

Export.image.toDrive({
  image: imdMonthly,
  description: 'VARSHA_IMD_monthly_' + year + '_' + month,
  folder: 'VARSHA_AI_Exports',
  region: india,
  scale: 25000,
  maxPixels: 1e13,
  fileFormat: 'GeoTIFF'
});
Export.image.toDrive({
  image: chirpsMonthly,
  description: 'VARSHA_CHIRPS_monthly_' + year + '_' + month,
  folder: 'VARSHA_AI_Exports',
  region: india,
  scale: 5500,
  maxPixels: 1e13,
  fileFormat: 'GeoTIFF'
});
