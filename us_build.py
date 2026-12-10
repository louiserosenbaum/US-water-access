"""Build the national tables (steps 06 and 07) and write the small CSVs the U.S. map uses.

The national violations file is about 4 GB. If data/raw/ holds the small extracts
health_viol.parquet and geo_counties.parquet, they are used instead of the big CSVs
(same rows, already filtered), which turns a several-minute run into seconds.
"""
from pathlib import Path

import duckdb

RAW = Path("data/raw")
PWS = "data/raw/SDWA_PUB_WATER_SYSTEMS.csv"
if not Path(PWS).exists() and (RAW / "SDWA_PUB_WATER_SYSTEMS_national.csv").exists():
    PWS = "data/raw/SDWA_PUB_WATER_SYSTEMS_national.csv"

VIOL_CSV = """SELECT DISTINCT PWSID AS pwsid, VIOLATION_ID AS violation_id,
       TRY_STRPTIME(NON_COMPL_PER_BEGIN_DATE, '%m/%d/%Y')::DATE AS began
FROM read_csv('data/raw/SDWA_VIOLATIONS_ENFORCEMENT.csv', all_varchar = true)
WHERE IS_HEALTH_BASED_IND = 'Y';"""
GEO_CSV = """SELECT PWSID AS pwsid, MIN(ANSI_ENTITY_CODE) AS county3      -- one home county per system
FROM read_csv('data/raw/SDWA_GEOGRAPHIC_AREAS.csv', all_varchar = true)
WHERE AREA_TYPE_CODE = 'CN' AND ANSI_ENTITY_CODE IS NOT NULL
GROUP BY PWSID;"""


def load(name):
    sql = Path("sql", name).read_text().replace("data/raw/SDWA_PUB_WATER_SYSTEMS.csv", PWS)
    if (RAW / "health_viol.parquet").exists():
        sql = sql.replace(VIOL_CSV, "SELECT pwsid, violation_id, began FROM 'data/raw/health_viol.parquet';")
    if (RAW / "geo_counties.parquet").exists():
        sql = sql.replace(GEO_CSV, """SELECT pwsid, MIN(ansi) AS county3 FROM 'data/raw/geo_counties.parquet'
WHERE area_type = 'CN' AND ansi IS NOT NULL GROUP BY pwsid;""")
    return sql


con = duckdb.connect()
for f in ["06_national_tribal.sql", "07_us_counties.sql"]:
    print("Running", f)
    con.execute(load(f))

con.execute("COPY (SELECT * FROM us_county_summary ORDER BY fips) TO 'output/us_county_summary.csv' (HEADER)")
con.execute("COPY (SELECT * FROM us_tribal_by_region) TO 'output/us_tribal_by_region_counts.csv' (HEADER)")
# State-by-state small-system violation rates and a size/source breakdown, for the "What stands out" section
con.execute("""COPY (
  SELECT state, COUNT(*) FILTER (population_served < 500) AS small_systems,
         COUNT(*) FILTER (population_served < 500 AND has_violation) AS small_with_violation,
         COUNT(*) AS systems, SUM(population_served) AS people_served,
         SUM(CASE WHEN on_wells THEN population_served ELSE 0 END) / NULLIF(SUM(population_served), 0) AS share_on_wells
  FROM us_state_systems GROUP BY state ORDER BY state) TO 'output/us_state_summary.csv' (HEADER)""")
con.execute("""COPY (
  SELECT CASE WHEN population_served < 100 THEN '1 under 100'
              WHEN population_served < 500 THEN '2 100-499'
              WHEN population_served < 3300 THEN '3 500-3,299'
              WHEN population_served < 10000 THEN '4 3,300-9,999'
              ELSE '5 10,000+' END AS size_band,
         CASE WHEN on_wells THEN 'wells' ELSE 'surface' END AS source,
         COUNT(*) AS systems, COUNT(*) FILTER (has_violation) AS with_violation
  FROM us_state_systems GROUP BY ALL ORDER BY 1, 2) TO 'output/us_size_source.csv' (HEADER)""")
print(con.sql("""SELECT COUNT(*) AS counties, SUM(systems) AS systems, SUM(people_served) AS people_served,
                 ROUND(100.0 * SUM(small_with_violation) / SUM(small_systems), 1) AS small_viol_pct
                 FROM us_county_summary"""))
print("Wrote output/us_county_summary.csv")

# Per-state lists of each county's largest systems, loaded by the map's side panel when a county is clicked
import json
from pathlib import Path as _P
_out = _P("docs/us/systems"); _out.mkdir(parents=True, exist_ok=True)
rows = con.execute(f"""
  WITH names AS (SELECT PWSID, ANY_VALUE(PWS_NAME) AS name FROM read_csv('{PWS}', all_varchar = true) GROUP BY PWSID),
  ranked AS (
    SELECT s.state, s.fips, n.name, s.population_served AS pop, s.on_wells, s.has_violation,
           ROW_NUMBER() OVER (PARTITION BY s.fips ORDER BY s.population_served DESC) AS rk
    FROM us_state_systems s LEFT JOIN names n ON n.PWSID = s.pwsid)
  SELECT state, fips, name, pop, on_wells, has_violation FROM ranked WHERE rk <= 12 ORDER BY state, fips, rk""").fetchall()
by_state = {}
for st_, fips, name, pop, wells, viol in rows:
    by_state.setdefault(st_, {}).setdefault(fips, []).append([(name or "").title(), int(pop or 0), 1 if wells else 0, 1 if viol else 0])
for st_, counties in by_state.items():
    (_out / f"{st_}.json").write_text(json.dumps(counties, separators=(",", ":")))
print(f"Wrote docs/us/systems/ ({len(by_state)} states)")


# Private wells: USGS 2015 county water-use estimates, people who supply their own water (almost all wells).
# EPA's people-served counts double-count water sold between systems, so they can't be used for this nationally.
USGS = RAW / "usco2015v2.0.csv"
if USGS.exists():
    con.execute(f"""COPY (
      SELECT FIPS AS fips, TRY_CAST("TP-TotPop" AS DOUBLE) * 1000 AS population_2015,
             TRY_CAST("DO-SSPop" AS DOUBLE) * 1000 AS self_supplied_2015,
             ROUND(100 * TRY_CAST("DO-SSPop" AS DOUBLE) / NULLIF(TRY_CAST("TP-TotPop" AS DOUBLE), 0), 1) AS pct_self_supplied
      FROM read_csv('{USGS}', skip = 1, header = true, all_varchar = true)
      ORDER BY fips) TO 'output/us_private_wells.csv' (HEADER)""")
    print(con.sql(f"""SELECT ROUND(SUM(TRY_CAST("DO-SSPop" AS DOUBLE))/1000, 1) AS millions_self_supplied,
                      ROUND(100*SUM(TRY_CAST("DO-SSPop" AS DOUBLE))/SUM(TRY_CAST("TP-TotPop" AS DOUBLE)), 1) AS pct
                      FROM read_csv('{USGS}', skip = 1, header = true, all_varchar = true)"""))
    print("Wrote output/us_private_wells.csv")
else:
    print("Skipping private wells (data/raw/usco2015v2.0.csv not found)")


# Newer: USGS 2020 modeled estimates (Larsen and others, 2025, doi:10.5066/P13BILQT), lower 48 only.
# Each 2020 census block is classed as mostly self-supplied or not; this sums households by county.
# Built on the laptop from data.zip -> 2020_estimation_data/2020_block_ss_estimates.csv (171 MB) as:
#   SELECT LEFT(LPAD(geoid, 15, '0'), 5) fips, SUM(bl_hous) households_2020,
#          SUM(bl_hous) FILTER (ssup_flg = 1) self_supplied_households_2020 ... GROUP BY 1
USGS20 = RAW / "usgs_2020_ss_households_county.csv"
if USGS20.exists():
    con.execute(f"""COPY (
      SELECT LPAD(fips::VARCHAR, 5, '0') AS fips, households_2020,
             COALESCE(self_supplied_households_2020, 0) AS self_supplied_households_2020,
             ROUND(100 * COALESCE(self_supplied_households_2020, 0) / NULLIF(households_2020, 0), 1) AS pct_self_supplied_2020
      FROM read_csv('{USGS20}', types = {{'fips': 'VARCHAR'}}) ORDER BY 1) TO 'output/us_private_wells_2020.csv' (HEADER)""")
    print("Wrote output/us_private_wells_2020.csv")
