-- Fixes PostgreSQL format() type specifiers (%.1f -> %s with ROUND(..., 1))
-- in get_agriculture_insights and get_district_detail.

CREATE OR REPLACE FUNCTION public.get_agriculture_insights(
  p_start date DEFAULT '2026-08-19',
  p_end date DEFAULT '2026-12-15',
  p_district_id text DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_items jsonb;
BEGIN
  WITH latest_per_dist AS (
    SELECT DISTINCT ON (ddr.district_id)
      d.district_code,
      d.name AS district_name,
      ddr.observation_date,
      ddr.rolling_30d_mm,
      ddr.consec_dry_days,
      ddr.season
    FROM public.district_daily_rainfall ddr
    JOIN public.districts d ON d.id = ddr.district_id
    WHERE ddr.observation_date <= p_end
      AND (p_district_id IS NULL OR d.district_code = lower(p_district_id))
    ORDER BY ddr.district_id, ddr.observation_date DESC
  ),
  formatted AS (
    SELECT
      district_code AS "districtId",
      district_name AS "districtName",
      CASE
        WHEN EXTRACT(MONTH FROM observation_date) IN (6,7,8,9) THEN 'Kharif'
        WHEN EXTRACT(MONTH FROM observation_date) IN (3,4,5) THEN 'Zaid'
        ELSE 'Rabi'
      END AS season,
      ROUND(LEAST(1.0, COALESCE(rolling_30d_mm, 0.0) / 180.0)::numeric, 3)::double precision AS "soilMoistureIndex",
      CASE
        WHEN consec_dry_days >= 35 THEN 'high'
        WHEN consec_dry_days >= 18 THEN 'moderate'
        ELSE 'low'
      END AS "moistureStressLevel",
      CASE
        WHEN consec_dry_days >= 35 THEN 'Moisture Deficit'
        WHEN consec_dry_days >= 18 THEN 'Watchful'
        ELSE 'Favorable'
      END AS "sowingWindowStatus",
      format('Rolling 30-day rainfall %s mm; consecutive dry days: %s (%s).',
             ROUND(COALESCE(rolling_30d_mm, 0.0)::numeric, 1), consec_dry_days, COALESCE(season, 'Seasonal')) AS advisory
    FROM latest_per_dist
    ORDER BY consec_dry_days DESC, district_name
    LIMIT 40
  )
  SELECT COALESCE(jsonb_agg(to_jsonb(f)), '[]'::jsonb)
  INTO v_items
  FROM formatted f;

  RETURN v_items;
END;
$$;

CREATE OR REPLACE FUNCTION public.get_district_detail(
  p_district_id text,
  p_start date DEFAULT '2026-08-19',
  p_end date DEFAULT '2026-12-15'
)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = public, pg_temp
AS $$
DECLARE
  v_d public.districts%ROWTYPE;
  v_m_start date := date_trunc('month', p_start)::date;
  v_m_end date := date_trunc('month', p_end)::date;
  v_obs_sum double precision;
  v_paired_obs_sum double precision;
  v_norm_sum double precision;
  v_dep_pct double precision;
  v_cat text;
  v_peak_mm double precision;
  v_peak_date text;
  v_mean_daily double precision;
  v_rainy_days int := 0;
  v_dry_days int := 0;
  v_heavy_days int := 0;
  v_total_days int := 0;
  v_latest public.district_daily_rainfall%ROWTYPE;
  v_has_latest boolean := false;
  v_daily jsonb;
  v_weekly jsonb;
  v_monthly jsonb;
  v_w_act double precision;
  v_w_norm double precision;
  v_m_act double precision;
  v_m_norm double precision;
  v_flood_score int := 0;
  v_drought_score int := 0;
  v_flood_drivers text[] := ARRAY[]::text[];
  v_drought_drivers text[] := ARRAY[]::text[];
  v_dry_ratio double precision;
  v_ts jsonb;
  v_anom jsonb;
  v_cl_label text;
  v_cl_desc text;
  v_agri jsonb;
BEGIN
  SELECT * INTO v_d
  FROM public.districts
  WHERE district_code = lower(p_district_id)
     OR name ILIKE replace(p_district_id, '-', ' ')
  LIMIT 1;

  IF v_d.id IS NULL THEN
    RETURN NULL;
  END IF;

  WITH daily_part AS (
    SELECT
      observation_date::text AS dt,
      daily_actual_mm AS act,
      daily_normal_mm AS norm,
      1 AS days,
      CASE WHEN daily_actual_mm >= 2.5 THEN 1 ELSE 0 END AS rainy,
      CASE WHEN daily_actual_mm < 2.5 THEN 1 ELSE 0 END AS dry,
      CASE WHEN daily_actual_mm >= 64.5 THEN 1 ELSE 0 END AS heavy,
      daily_actual_mm AS pk
    FROM public.district_daily_rainfall
    WHERE district_id = v_d.id AND observation_date BETWEEN p_start AND p_end
  ),
  monthly_part AS (
    SELECT
      month_start::text AS dt,
      observed_mm AS act,
      normal_mm AS norm,
      obs_days::int AS days,
      rainy_days::int AS rainy,
      GREATEST(0, obs_days - rainy_days)::int AS dry,
      heavy_rain_days::int AS heavy,
      peak_daily_mm AS pk
    FROM public.district_monthly_rainfall
    WHERE district_id = v_d.id
      AND month_start >= v_m_start
      AND month_start <= v_m_end
      AND month_start < DATE '2026-01-01'
  ),
  all_parts AS (
    SELECT * FROM daily_part
    UNION ALL
    SELECT * FROM monthly_part
  )
  SELECT
    ROUND(SUM(act)::numeric, 2)::double precision,
    ROUND(SUM(CASE WHEN norm IS NOT NULL THEN act ELSE NULL END)::numeric, 2)::double precision,
    ROUND(SUM(norm)::numeric, 2)::double precision,
    ROUND(MAX(pk)::numeric, 2)::double precision,
    COALESCE(SUM(rainy), 0)::int,
    COALESCE(SUM(dry), 0)::int,
    COALESCE(SUM(heavy), 0)::int,
    COALESCE(SUM(days), 0)::int
  INTO v_obs_sum, v_paired_obs_sum, v_norm_sum, v_peak_mm, v_rainy_days, v_dry_days, v_heavy_days, v_total_days
  FROM all_parts;

  SELECT dt INTO v_peak_date
  FROM (
    SELECT observation_date::text AS dt, daily_actual_mm AS pk
    FROM public.district_daily_rainfall
    WHERE district_id = v_d.id AND observation_date BETWEEN p_start AND p_end
    UNION ALL
    SELECT month_start::text AS dt, peak_daily_mm AS pk
    FROM public.district_monthly_rainfall
    WHERE district_id = v_d.id AND month_start >= v_m_start AND month_start <= v_m_end AND month_start < DATE '2026-01-01'
  ) p
  ORDER BY pk DESC NULLS LAST
  LIMIT 1;

  v_dep_pct := public.compute_departure(v_paired_obs_sum, v_norm_sum);
  v_cat := public.classify_imd(v_paired_obs_sum, v_norm_sum);
  IF v_total_days > 0 AND v_obs_sum IS NOT NULL THEN
    v_mean_daily := ROUND((v_obs_sum / v_total_days)::numeric, 2)::double precision;
    v_dry_ratio := v_dry_days::double precision / v_total_days::double precision;
  END IF;

  SELECT * INTO v_latest
  FROM public.district_daily_rainfall
  WHERE district_id = v_d.id AND observation_date <= p_end
  ORDER BY observation_date DESC
  LIMIT 1;
  v_has_latest := FOUND;

  IF v_has_latest THEN
    v_daily := jsonb_build_object(
      'actualMm', v_latest.daily_actual_mm,
      'normalMm', v_latest.daily_normal_mm,
      'departurePct', public.compute_departure(v_latest.daily_actual_mm, v_latest.daily_normal_mm),
      'category', v_latest.calculated_category
    );

    v_w_act := COALESCE(v_latest.weekly_actual_mm, v_latest.rolling_7d_mm);
    v_w_norm := v_latest.weekly_normal_mm;
    v_weekly := jsonb_build_object(
      'actualMm', v_w_act,
      'normalMm', v_w_norm,
      'departurePct', public.compute_departure(v_w_act, v_w_norm),
      'category', COALESCE(v_latest.weekly_category, public.classify_imd(v_w_act, v_w_norm)),
      'source', CASE WHEN v_latest.weekly_actual_mm IS NOT NULL THEN 'IMD Weekly' ELSE '7-Day Rolling' END
    );

    v_m_act := COALESCE(v_latest.monthly_actual_mm, v_latest.rolling_30d_mm);
    v_m_norm := v_latest.monthly_normal_mm;
    v_monthly := jsonb_build_object(
      'actualMm', v_m_act,
      'normalMm', v_m_norm,
      'departurePct', public.compute_departure(v_m_act, v_m_norm),
      'category', COALESCE(v_latest.monthly_category, public.classify_imd(v_m_act, v_m_norm)),
      'source', CASE WHEN v_latest.monthly_actual_mm IS NOT NULL THEN 'IMD Monthly' ELSE '30-Day Rolling' END
    );
  END IF;

  IF v_peak_mm IS NOT NULL THEN
    IF v_peak_mm >= 115.6 THEN
      v_flood_score := v_flood_score + 40;
      v_flood_drivers := array_append(v_flood_drivers, format('Very heavy 1-day peak (%s mm >= 115.6 mm IMD threshold)', ROUND(v_peak_mm::numeric, 1)));
    ELSIF v_peak_mm >= 64.5 THEN
      v_flood_score := v_flood_score + 25;
      v_flood_drivers := array_append(v_flood_drivers, format('Heavy 1-day peak (%s mm >= 64.5 mm IMD threshold)', ROUND(v_peak_mm::numeric, 1)));
    ELSIF v_peak_mm >= 35.5 THEN
      v_flood_score := v_flood_score + 12;
      v_flood_drivers := array_append(v_flood_drivers, format('Moderate peak rainfall event (%s mm)', ROUND(v_peak_mm::numeric, 1)));
    END IF;
  END IF;
  IF v_heavy_days >= 3 THEN
    v_flood_score := v_flood_score + 20;
    v_flood_drivers := array_append(v_flood_drivers, format('%s heavy-rain days (>= 64.5 mm) in window', v_heavy_days));
  ELSIF v_heavy_days >= 1 THEN
    v_flood_score := v_flood_score + 10;
    v_flood_drivers := array_append(v_flood_drivers, format('%s heavy-rain day (>= 64.5 mm) recorded', v_heavy_days));
  END IF;
  IF v_dep_pct IS NOT NULL AND v_dep_pct >= 60 THEN
    v_flood_score := v_flood_score + 22;
    v_flood_drivers := array_append(v_flood_drivers, format('Large excess seasonal departure (+%s%%)', ROUND(v_dep_pct::numeric, 1)));
  ELSIF v_dep_pct IS NOT NULL AND v_dep_pct >= 20 THEN
    v_flood_score := v_flood_score + 12;
    v_flood_drivers := array_append(v_flood_drivers, format('Excess departure above normal (+%s%%)', ROUND(v_dep_pct::numeric, 1)));
  END IF;
  IF v_has_latest AND v_latest.consec_wet_days >= 4 THEN
    v_flood_score := v_flood_score + CASE WHEN v_latest.consec_wet_days >= 7 THEN 18 ELSE 9 END;
    v_flood_drivers := array_append(v_flood_drivers, format('%s-day consecutive wet spell', v_latest.consec_wet_days));
  END IF;
  v_flood_score := LEAST(100, v_flood_score);
  IF array_length(v_flood_drivers, 1) IS NULL THEN
    v_flood_drivers := ARRAY['No heavy-rainfall thresholds or excess departure spikes triggered'];
  END IF;

  IF v_has_latest THEN
    IF v_latest.consec_dry_days >= 45 THEN
      v_drought_score := v_drought_score + 42;
      v_drought_drivers := array_append(v_drought_drivers, format('Prolonged %s-day consecutive dry spell', v_latest.consec_dry_days));
    ELSIF v_latest.consec_dry_days >= 25 THEN
      v_drought_score := v_drought_score + 26;
      v_drought_drivers := array_append(v_drought_drivers, format('Extended %s-day consecutive dry spell', v_latest.consec_dry_days));
    ELSIF v_latest.consec_dry_days >= 14 THEN
      v_drought_score := v_drought_score + 14;
      v_drought_drivers := array_append(v_drought_drivers, format('%s consecutive dry days without >= 2.5 mm rain', v_latest.consec_dry_days));
    END IF;
  END IF;
  IF v_dep_pct IS NOT NULL AND v_dep_pct <= -60 THEN
    v_drought_score := v_drought_score + 32;
    v_drought_drivers := array_append(v_drought_drivers, format('Large deficient rainfall departure (%s%%)', ROUND(v_dep_pct::numeric, 1)));
  ELSIF v_dep_pct IS NOT NULL AND v_dep_pct <= -20 THEN
    v_drought_score := v_drought_score + 18;
    v_drought_drivers := array_append(v_drought_drivers, format('Deficient rainfall departure (%s%%)', ROUND(v_dep_pct::numeric, 1)));
  END IF;
  IF v_dry_ratio IS NOT NULL AND v_dry_ratio >= 0.75 THEN
    v_drought_score := v_drought_score + CASE WHEN v_dry_ratio >= 0.90 THEN 14 ELSE 8 END;
    v_drought_drivers := array_append(v_drought_drivers, format('%s%% dry-day share in period', ROUND(v_dry_ratio * 100)));
  END IF;
  IF v_has_latest AND COALESCE(v_latest.rolling_30d_mm, 999) < 10.0 THEN
    v_drought_score := v_drought_score + 12;
    v_drought_drivers := array_append(v_drought_drivers, format('Low 30-day cumulative moisture (%s mm)', ROUND(v_latest.rolling_30d_mm::numeric, 1)));
  END IF;
  v_drought_score := LEAST(100, v_drought_score);
  IF array_length(v_drought_drivers, 1) IS NULL THEN
    v_drought_drivers := ARRAY['Moisture accumulation and wet-day frequency remain adequate'];
  END IF;

  SELECT COALESCE(jsonb_agg(to_jsonb(t)), '[]'::jsonb)
  INTO v_ts
  FROM (
    SELECT date, "observedMm", "normalMm"
    FROM (
      SELECT observation_date::text AS date, daily_actual_mm AS "observedMm", daily_normal_mm AS "normalMm"
      FROM public.district_daily_rainfall
      WHERE district_id = v_d.id AND observation_date BETWEEN p_start AND p_end
      UNION ALL
      SELECT month_start::text AS date, observed_mm AS "observedMm", normal_mm AS "normalMm"
      FROM public.district_monthly_rainfall
      WHERE district_id = v_d.id AND month_start >= v_m_start AND month_start <= v_m_end AND month_start < DATE '2026-01-01'
    ) s
    ORDER BY date
  ) t;

  SELECT COALESCE(jsonb_agg(to_jsonb(a)), '[]'::jsonb)
  INTO v_anom
  FROM (
    SELECT
      id,
      COALESCE(district_code, '') AS "districtId",
      district_name AS "districtName",
      state_name AS state,
      observation_date::text AS date,
      severity,
      score,
      model_name AS model,
      summary
    FROM public.district_anomalies
    WHERE district_code = v_d.district_code
      AND observation_date BETWEEN p_start AND p_end
    ORDER BY observation_date DESC
    LIMIT 20
  ) a;

  IF v_d.cluster_id = 0 THEN
    v_cl_label := 'Moderate Balanced Regime';
    v_cl_desc := 'Moderate daily precipitation with balanced late-monsoon and post-monsoon activity.';
  ELSIF v_d.cluster_id = 1 THEN
    v_cl_label := 'Semi-Arid Dry-Spell Regime';
    v_cl_desc := 'Lower seasonal rainfall totals with extended consecutive dry-day spells.';
  ELSE
    v_cl_label := 'High-Intensity Monsoon Belt';
    v_cl_desc := 'High monsoon intensity, elevated heavy-rain frequency, and strong orographic/coastal peaks.';
  END IF;

  IF v_has_latest THEN
    v_agri := jsonb_build_object(
      'districtId', v_d.district_code,
      'districtName', v_d.name,
      'season', CASE WHEN EXTRACT(MONTH FROM v_latest.observation_date) IN (6,7,8,9) THEN 'Kharif' ELSE 'Rabi' END,
      'soilMoistureIndex', ROUND(LEAST(1.0, COALESCE(v_latest.rolling_30d_mm, 0.0) / 180.0)::numeric, 3),
      'moistureStressLevel', CASE WHEN v_latest.consec_dry_days >= 35 THEN 'high' WHEN v_latest.consec_dry_days >= 18 THEN 'moderate' ELSE 'low' END,
      'sowingWindowStatus', CASE WHEN v_latest.consec_dry_days >= 35 THEN 'Moisture Deficit' WHEN v_latest.consec_dry_days >= 18 THEN 'Watchful' ELSE 'Favorable' END,
      'advisory', format('Rolling 30-day rainfall %s mm, consecutive dry days: %s.', ROUND(COALESCE(v_latest.rolling_30d_mm, 0.0)::numeric, 1), v_latest.consec_dry_days)
    );
  END IF;

  RETURN jsonb_build_object(
    'district', jsonb_build_object(
      'id', v_d.district_code,
      'name', v_d.name,
      'state', v_d.state_name,
      'centroid', jsonb_build_array(v_d.centroid_lat, v_d.centroid_lon),
      'area_sq_km', v_d.area_sq_km,
      'observedRainfallMm', v_obs_sum,
      'normalRainfallMm', v_norm_sum,
      'departurePct', v_dep_pct,
      'category', v_cat,
      'anomalyScore', NULL,
      'clusterId', v_d.cluster_id
    ),
    'precipitationSummary', jsonb_build_object(
      'latestDate', CASE WHEN v_has_latest THEN v_latest.observation_date::text ELSE NULL END,
      'daily', v_daily,
      'weekly', v_weekly,
      'monthly', v_monthly,
      'cumulative', jsonb_build_object(
        'actualMm', v_obs_sum,
        'normalMm', v_norm_sum,
        'departurePct', v_dep_pct,
        'category', v_cat
      ),
      'peakDailyMm', v_peak_mm,
      'peakDailyDate', v_peak_date,
      'meanDailyMm', v_mean_daily,
      'rainyDaysCount', v_rainy_days,
      'dryDaysCount', v_dry_days,
      'heavyRainDaysCount', v_heavy_days,
      'observationDaysCount', v_total_days,
      'consecutiveDryDays', CASE WHEN v_has_latest THEN v_latest.consec_dry_days ELSE 0 END,
      'consecutiveWetDays', CASE WHEN v_has_latest THEN v_latest.consec_wet_days ELSE 0 END,
      'rolling14dMm', CASE WHEN v_has_latest THEN v_latest.rolling_14d_mm ELSE NULL END,
      'rolling90dMm', CASE WHEN v_has_latest THEN v_latest.rolling_90d_mm ELSE NULL END,
      'variabilityCv', CASE WHEN v_has_latest THEN v_latest.variability_cv ELSE NULL END,
      'season', CASE WHEN v_has_latest THEN v_latest.season ELSE NULL END
    ),
    'hazardRisk', jsonb_build_object(
      'flood', jsonb_build_object(
        'level', CASE WHEN v_flood_score >= 65 THEN 'High' WHEN v_flood_score >= 40 THEN 'Elevated' WHEN v_flood_score >= 20 THEN 'Moderate' ELSE 'Low' END,
        'scorePct', v_flood_score,
        'drivers', to_jsonb(v_flood_drivers[1:3])
      ),
      'drought', jsonb_build_object(
        'level', CASE WHEN v_drought_score >= 65 THEN 'High' WHEN v_drought_score >= 40 THEN 'Elevated' WHEN v_drought_score >= 20 THEN 'Moderate' ELSE 'Low' END,
        'scorePct', v_drought_score,
        'drivers', to_jsonb(v_drought_drivers[1:3])
      ),
      'methodologyNote', 'Empirical hydro-climatic indicators computed from IMD rainfall departures, heavy-rain thresholds (>=64.5 mm/day), rolling totals, and dry/wet streaks.'
    ),
    'clusterProfile', CASE WHEN v_d.cluster_id IS NOT NULL THEN jsonb_build_object(
      'clusterId', v_d.cluster_id,
      'label', v_cl_label,
      'description', v_cl_desc,
      'wetDayFractionPct', v_d.wet_day_fraction_pct,
      'p95DailyMm', v_d.p95_daily_mm,
      'historicalMaxDryStreak', v_d.historical_max_dry_streak
    ) ELSE NULL END,
    'timeSeries', v_ts,
    'anomalies', v_anom,
    'agriculture', v_agri
  );
END;
$$;
