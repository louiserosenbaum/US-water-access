"""Build docs/us/index.html: a first national county map of community water systems.

Inputs (all small, all in the repo): output/us_county_summary.csv, output/us_tribal_by_region.csv,
data/geo/us_counties.json. Run us_build.py first to refresh the CSVs.
"""
import json
import os
from pathlib import Path

import pandas as pd
import os as _os
_raw = 'data/raw/SDWA_PUB_WATER_SYSTEMS_national.csv'
EPA_DATE = pd.Timestamp(_os.path.getmtime(_raw), unit='s').strftime('%B %Y') if _os.path.exists(_raw) else 'November 2026'
from plotly.offline import get_plotlyjs_version
from shapely.geometry import shape

import site_nav

PLOTLY_JS = f"https://cdn.plot.ly/plotly-{get_plotlyjs_version()}.min.js"
MIN_SMALL = 5           # counties need at least this many small systems for a violation rate

geo = json.loads(Path("data/geo/us_counties.json").read_text())
names, cents = {}, {}
for f in geo["features"]:
    names[f["id"]] = f["properties"]["name"]
    c = shape(f["geometry"]).representative_point()
    cents[f["id"]] = [round(c.x, 3), round(c.y, 3)]

d = pd.read_csv("output/us_county_summary.csv", dtype={"fips": str})
# Private wells: USGS 2020 household estimates (lower 48). Falls back to 2015 people estimates if 2020 isn't built.
# 2020 is off by default: it classes whole census blocks as self-supplied or not, so it misses mixed suburban
# blocks (Anoka County MN: 12% in 2020 vs. 24% in USGS 2015 and 23% in this project's own Minnesota estimate).
P2020 = os.environ.get("USE_2020_WELLS") == "1" and Path("output/us_private_wells_2020.csv").exists()
if P2020:
    pw = pd.read_csv("output/us_private_wells_2020.csv", dtype={"fips": str}).rename(
        columns={"pct_self_supplied_2020": "pct_self_supplied", "self_supplied_households_2020": "self_supplied", "households_2020": "base"})
else:
    pw = pd.read_csv("output/us_private_wells.csv", dtype={"fips": str}).rename(
        columns={"self_supplied_2015": "self_supplied", "population_2015": "base"})
# Counties with private-well estimates but no community system still belong on the map
d = d.merge(pw[["fips", "pct_self_supplied", "self_supplied"]], on="fips", how="outer")
d = d[d["fips"].isin(names)].copy()
FIPS_STATE = {"01":"AL","02":"AK","04":"AZ","05":"AR","06":"CA","08":"CO","09":"CT","10":"DE","11":"DC","12":"FL","13":"GA",
  "15":"HI","16":"ID","17":"IL","18":"IN","19":"IA","20":"KS","21":"KY","22":"LA","23":"ME","24":"MD","25":"MA","26":"MI",
  "27":"MN","28":"MS","29":"MO","30":"MT","31":"NE","32":"NV","33":"NH","34":"NJ","35":"NM","36":"NY","37":"NC","38":"ND",
  "39":"OH","40":"OK","41":"OR","42":"PA","44":"RI","45":"SC","46":"SD","47":"TN","48":"TX","49":"UT","50":"VT","51":"VA",
  "53":"WA","54":"WV","55":"WI","56":"WY","72":"PR"}
d["state"] = d["state"].fillna(d["fips"].str[:2].map(FIPS_STATE))
d = d[d["state"].notna()]
for c in ["systems", "people_served", "small_systems", "small_with_violation"]:
    d[c] = d[c].fillna(0)
nat_private = 100 * pw["self_supplied"].sum() / pw["base"].sum()
private_m = pw["self_supplied"].sum() / 1e6
PW_UNIT = "households" if P2020 else "people"
PW_YEAR = "2020" if P2020 else "2015"
d["name"] = d["fips"].map(names)
d["wells_pct"] = (100 * d["share_on_wells"]).round(1)
d["viol_pct"] = (100 * d["small_with_violation"] / d["small_systems"]).where(d["small_systems"] >= MIN_SMALL).round(1)
d["private_pct"] = d["pct_self_supplied"].round(1)

nat_rate = 100 * d["small_with_violation"].sum() / d["small_systems"].sum()
nat_wells = 100 * (d["share_on_wells"] * d["people_served"]).sum() / d["people_served"].sum()
counties_rated = int(d["viol_pct"].notna().sum())

st = pd.read_csv("output/us_state_summary.csv")
st["viol"] = (100 * st["small_with_violation"] / st["small_systems"]).where(st["small_systems"] >= MIN_SMALL)
st["wells"] = 100 * st["share_on_wells"]
big = st[st["small_systems"] >= 30].assign(r=lambda x: 100 * x.small_with_violation / x.small_systems).sort_values("r")
RANK = {s_: i + 1 for i, s_ in enumerate(big["state"])}          # 1 = lowest violation rate
STATE = {r.state: {"viol": None if pd.isna(r.viol) else round(r.viol, 1), "wells": round(r.wells, 1),
                   "rank": RANK.get(r.state), "systems": int(r.systems), "served": int(r.people_served)}
         for r in st.itertuples()}
NRANK = len(big)
STATE_NAMES = {"AL":"Alabama","AK":"Alaska","AZ":"Arizona","AR":"Arkansas","CA":"California","CO":"Colorado","CT":"Connecticut",
  "DE":"Delaware","DC":"District of Columbia","FL":"Florida","GA":"Georgia","HI":"Hawaii","ID":"Idaho","IL":"Illinois","IN":"Indiana",
  "IA":"Iowa","KS":"Kansas","KY":"Kentucky","LA":"Louisiana","ME":"Maine","MD":"Maryland","MA":"Massachusetts","MI":"Michigan",
  "MN":"Minnesota","MS":"Mississippi","MO":"Missouri","MT":"Montana","NE":"Nebraska","NV":"Nevada","NH":"New Hampshire",
  "NJ":"New Jersey","NM":"New Mexico","NY":"New York","NC":"North Carolina","ND":"North Dakota","OH":"Ohio","OK":"Oklahoma",
  "OR":"Oregon","PA":"Pennsylvania","RI":"Rhode Island","SC":"South Carolina","SD":"South Dakota","TN":"Tennessee","TX":"Texas",
  "UT":"Utah","VT":"Vermont","VA":"Virginia","WA":"Washington","WV":"West Virginia","WI":"Wisconsin","WY":"Wyoming","PR":"Puerto Rico"}
hi3 = ", ".join(f"{r.state} {r.r:.0f}%" for r in big.tail(3)[::-1].itertuples())
lo3 = ", ".join(f"{r.state} {r.r:.0f}%" for r in big.head(3).itertuples())
mn = big[big.state == "MN"].iloc[0]
mn_rank = int((big["r"] < mn.r).sum()) + 1

z = pd.read_csv("output/us_size_source.csv")
z["band"] = z["size_band"].str[2:]
z["pct"] = 100 * z["with_violation"] / z["systems"]
zp = z.pivot(index="band", columns="source", values="pct").reindex([b[2:] for b in sorted(z["size_band"].unique())])
size_rows = "".join(f"<tr><td>{b}</td><td>{r['wells']:.0f}%</td><td>{r['surface']:.0f}%</td></tr>" for b, r in zp.iterrows())
sw_all = 100 * z[z.source == "surface"].with_violation.sum() / z[z.source == "surface"].systems.sum()
gw_all = 100 * z[z.source == "wells"].with_violation.sum() / z[z.source == "wells"].systems.sum()


pw["st"] = pw["fips"].str[:2].map(FIPS_STATE)
_sp = pw.groupby("st")[["self_supplied", "base"]].sum()
for code, info in STATE.items():
    info["name"] = STATE_NAMES.get(code, code)
    info["private"] = round(100 * _sp.loc[code, "self_supplied"] / _sp.loc[code, "base"], 1) if code in _sp.index and _sp.loc[code, "base"] else None
    pts = [cents[f] for f in d.loc[d["state"] == code, "fips"]]
    if pts and code not in ("AK", "HI"):           # the U.S. projection draws these as insets, so don't zoom them
        lons, lats = [p[0] for p in pts], [p[1] for p in pts]
        span = max(max(lons) - min(lons), 1.3 * (max(lats) - min(lats)), 1.0)
        info["center"] = [round((max(lons) + min(lons)) / 2, 2), round((max(lats) + min(lats)) / 2, 2)]
        info["scale"] = round(min(7, max(1.5, 24 / span)), 2)


def num(v):
    return None if pd.isna(v) else float(v)

data = {
    "fips": d["fips"].tolist(),
    "label": [f"{n}, {s}" for n, s in zip(d["name"], d["state"])],
    "systems": d["systems"].astype(int).tolist(),
    "served": d["people_served"].astype(int).tolist(),
    "small": d["small_systems"].astype(int).tolist(),
    "small_hit": d["small_with_violation"].astype(int).tolist(),
    "wells": [num(v) for v in d["wells_pct"]],
    "viol": [num(v) for v in d["viol_pct"]],
    "private": [num(v) for v in d["private_pct"]],
    "cent": [cents[f] for f in d["fips"]],
    "state": d["state"].tolist(),
    "pop": [None if pd.isna(v) else int(v) for v in d["population"]],
}

tr = pd.read_csv("output/us_tribal_by_region.csv", dtype={"epa_region": str})
REGION_NAMES = {  # EPA's region names and member states (territories left out)
    "01": ("New England", "CT, MA, ME, NH, RI, VT"),
    "02": ("New York and New Jersey", "NJ, NY"),
    "03": ("Mid-Atlantic", "DC, DE, MD, PA, VA, WV"),
    "04": ("Southeast", "AL, FL, GA, KY, MS, NC, SC, TN"),
    "05": ("Great Lakes", "IL, IN, MI, MN, OH, WI"),
    "06": ("South Central", "AR, LA, NM, OK, TX"),
    "07": ("Midwest", "IA, KS, MO, NE"),
    "08": ("Mountains and Plains", "CO, MT, ND, SD, UT, WY"),
    "09": ("Pacific Southwest", "AZ, CA, HI, NV"),
    "10": ("Pacific Northwest", "AK, ID, OR, WA"),
}
rows = []
_byreg = {r["epa_region"]: r for _, r in tr.iterrows()}
for reg, (rname, rstates) in REGION_NAMES.items():
    label = (f"<td><b>Region {reg.lstrip('0')}: {rname}</b><span class=\"sts\">{rstates}</span></td>")
    if reg in _byreg:
        r = _byreg[reg]
        n, hit = int(r["tribal_systems"]), int(r["tribal_with_violation"])
        tribal = f"{hit} of {n} ({100 * hit / n:.0f}%)"
        state = f"{r['state_pct']:.0f}%"
        if n >= 10:
            rr = r["ratio"]
            what = (f"<b>{rr:.2g}x higher</b> for tribal systems" if rr >= 1.1 else
                    f"<b>{1 / rr:.2g}x lower</b> for tribal systems" if rr <= 0.9 else "<b>About the same</b>")
            few = False
        else:
            what, few = "Too few to compare", True
    else:
        # no small tribal systems: still show the state rate for the region, from the state summary
        sts = [x.strip() for x in rstates.split(",")]
        sub = st[st["state"].isin(sts)]
        state = f"{100 * sub.small_with_violation.sum() / sub.small_systems.sum():.0f}%" if sub.small_systems.sum() else "&ndash;"
        tribal, what, few = "None", "Nothing to compare", True
    rows.append(f"<tr{' class=\"few\"' if few else ''}>{label}<td>{tribal}</td><td>{state}</td><td>{what}</td></tr>")
t_hit, t_n = int(tr["tribal_with_violation"].sum()), int(tr["tribal_systems"].sum())
s_hit, s_n = int(tr["state_with_violation"].sum()), int(tr["state_systems"].sum())

# State borders drawn on top of the counties, plus two-letter labels, so states are easy to tell apart
from shapely.ops import unary_union
from shapely.geometry import mapping as _mapping
_by_state = {}
for f in geo["features"]:
    st_code = FIPS_STATE.get(f["id"][:2])
    if st_code:
        _by_state.setdefault(st_code, []).append(shape(f["geometry"]).buffer(0))
blon, blat, lab_lon, lab_lat, lab_txt = [], [], [], [], []
for code, polys in _by_state.items():
    u = unary_union(polys).simplify(0.02)
    for poly in (u.geoms if hasattr(u, "geoms") else [u]):
        if poly.area < 0.05:                       # skip tiny islands
            continue
        xs, ys = poly.exterior.coords.xy
        blon += [round(x, 2) for x in xs] + [None]
        blat += [round(y, 2) for y in ys] + [None]
    if code not in ("DC", "PR", "RI", "CT", "DE", "NJ", "MD", "MA", "NH", "VT"):   # too small to label at full view
        c = max((u.geoms if hasattr(u, "geoms") else [u]), key=lambda g: g.area).representative_point()
        lab_lon.append(round(c.x, 2)); lab_lat.append(round(c.y, 2)); lab_txt.append(code)
borders_js = json.dumps({"lon": blon, "lat": blat, "llon": lab_lon, "llat": lab_lat, "ltxt": lab_txt}, separators=(",", ":"))
geo_js = json.dumps(geo, separators=(",", ":"))
data_js = json.dumps(data, separators=(",", ":"))

html = f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>U.S. drinking water by county</title>
<meta name="description" content="Every U.S. county's community water systems: who is on wells, and how often small systems had health-based violations.">
<meta property="og:title" content="U.S. drinking water by county">
<meta property="og:image" content="https://louiserosenbaum.github.io/US-water-access/us/preview.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="627">
<meta property="og:type" content="website">
<meta property="og:url" content="https://louiserosenbaum.github.io/US-water-access/us/">
<meta property="og:description" content="Public water, private wells and violations in every U.S. county. Click any county to see where it ranks.">
<meta name="description" content="Public water, private wells and violations in every U.S. county. Click any county to see where it ranks.">
<script src="{PLOTLY_JS}"></script>
<style>
  :root {{ --ink:#1f2933; --muted:#5f6b76; --paper:#f4f1e6; --card:#fbfaf4; --line:#e3dfcf; }}
  body {{ margin:0; font-family:Inter, system-ui, -apple-system, sans-serif; color:var(--ink); background:var(--paper); }}
  main {{ max-width:1100px; margin:0 auto; padding:32px 20px 60px; }}
  .kicker {{ font-size:13px; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }}
  h1 {{ font-size:clamp(28px,4vw,42px); margin:6px 0 8px; line-height:1.1; }}
  h1 em {{ font-style:normal; color:#2f7d52; }}
  .lede {{ font-size:18px; line-height:1.55; max-width:760px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:16px; margin-top:20px; }}
  .bar {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; justify-content:space-between; }}
  .chips {{ display:flex; flex-wrap:wrap; gap:8px; }}
  .chip {{ border:1px solid var(--line); background:#fff; color:var(--ink); border-radius:999px; padding:7px 14px;
           font:inherit; font-size:14px; cursor:pointer; }}
  .chip.on {{ background:var(--ink); color:#fff; border-color:var(--ink); }}
  #find {{ font:inherit; font-size:14px; padding:7px 12px; border:1px solid var(--line); border-radius:999px; min-width:230px; background:#fff; }}
  #map {{ width:100%; height:min(48vw,560px); min-height:320px; }}
  .split {{ display:grid; grid-template-columns:minmax(0,1fr) 330px; gap:20px; align-items:start; margin-top:8px; }}
  @media (max-width:900px) {{ .split {{ grid-template-columns:1fr; }} #map {{ height:auto; min-height:0; aspect-ratio:1.9 / 1; }} }}
  #side {{ font-size:14px; line-height:1.5; max-height:620px; overflow:auto; padding-right:4px; }}
  #side h3 {{ margin:2px 0 2px; font-size:20px; }}
  #side .sub {{ color:var(--muted); margin:0 0 12px; }}
  #side .back {{ background:var(--paper, #faf9f5); border:0; padding:6px 0; font:inherit; color:#1f4e79; text-decoration:underline; cursor:pointer; margin-bottom:4px; position:sticky; top:0; z-index:2; width:100%; text-align:left; }}
  .reset {{ font:inherit; font-size:14px; border:1px solid #1f4e79; color:#1f4e79; background:#fff; border-radius:999px; padding:6px 14px; cursor:pointer; margin-left:8px; }}
  .reset:hover {{ background:#1f4e79; color:#fff; }}
  .met {{ margin:12px 0; }}
  .met .top {{ display:flex; justify-content:space-between; gap:8px; }}
  .met .top b {{ white-space:nowrap; }}
  .met .track {{ position:relative; height:9px; background:#ece9de; border-radius:6px; margin:5px 0 3px; }}
  .met .fill {{ position:absolute; left:0; top:0; bottom:0; background:#1f4e79; border-radius:6px; }}
  .met .mark {{ position:absolute; top:-3px; width:2px; height:15px; background:#d2691e; }}
  .met .cap {{ font-size:12px; color:var(--muted); }}
  .stand {{ margin:10px 0 16px; padding:12px 14px 6px; background:#f4f1e8; border-radius:12px; }}
  .stand .big {{ font-size:38px; font-weight:800; color:#1f4e79; line-height:1.05; }}
  .stand .line {{ margin:2px 0 6px; }}
  .stand .rank {{ font-size:13px; color:var(--muted); margin:0 0 4px; }}
  .stand svg {{ width:100%; height:auto; display:block; }}
  .sys {{ border-top:1px solid var(--line); padding:7px 0; }}
  .sys b {{ display:block; font-weight:600; }}
  .sys span {{ color:var(--muted); font-size:13px; }}
  .sys .flag {{ color:#b4471f; font-weight:600; }}
  .rank li {{ margin:2px 0; }}
  .btnrow {{ display:flex; gap:8px; margin:8px 0 4px; }}
  .btnrow button {{ font:inherit; font-size:13px; border:1px solid var(--line); background:var(--paper); border-radius:999px; padding:5px 12px; cursor:pointer; }}
  .legend {{ display:flex; align-items:center; gap:10px; font-size:13px; color:var(--muted); margin:4px 4px 0; }}
  .ramp {{ flex:1; max-width:420px; height:10px; border-radius:6px; }}
  .note {{ font-size:13px; color:var(--muted); line-height:1.5; }}
  #profile {{ font-size:15px; line-height:1.6; min-height:24px; }}
  table {{ border-collapse:collapse; width:100%; font-size:14px; }}
  th, td {{ text-align:left; padding:8px 6px; border-bottom:1px solid var(--line); }}
  th {{ color:var(--muted); font-weight:600; font-size:12px; text-transform:uppercase; letter-spacing:.05em; }}
  tr.few td {{ color:var(--muted); }}
  td .sts {{ display:block; font-size:12px; color:var(--muted); font-weight:400; }}
  h2 {{ margin:44px 0 6px; font-size:26px; }}
  a {{ color:#1f4e79; }}
{site_nav.CSS}{site_nav.TERMS_CSS}
  .finds p {{ font-size:15px; line-height:1.6; margin:0 0 12px; }}
  .toggle {{ font-size:13px; color:var(--muted); display:flex; gap:6px; align-items:center; margin-left:8px; }}
  #profile b.big {{ font-size:17px; }}
  #statebar {{ display:flex; flex-wrap:wrap; gap:8px 16px; align-items:center; justify-content:space-between; background:#fff;
              border:1px solid var(--line); border-radius:12px; padding:10px 14px; margin:10px 0 4px; font-size:14px; line-height:1.5; }}
  #statebar[hidden] {{ display:none; }}
  #statebar .btns {{ display:flex; gap:8px; }}
  #statebar button {{ font:inherit; font-size:13px; border:1px solid var(--line); background:var(--paper); border-radius:999px; padding:5px 12px; cursor:pointer; }}
  .cmp {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:10px; margin-top:8px; }}
  .cmp div {{ background:#fff; border:1px solid var(--line); border-radius:10px; padding:10px 12px; font-size:14px; }}
  .cmp span {{ display:block; color:var(--muted); font-size:12px; }}
</style></head>
<body>
{site_nav.bar('us', '../')}
<main>
  <div class="kicker">National view &middot; EPA drinking water records</div>
  <h1>Where America's tap water <em>comes from</em></h1>
  <p class="lede">Every county's public water systems, from EPA's drinking water records. Pick a layer, or find your county.
     About <b>{nat_wells:.0f}%</b> of people on public water get it from wells rather than rivers and lakes, and
     <b>{nat_rate:.0f}%</b> of small systems had a health-based violation in the last five years.
     About <b>{private_m:.0f} million</b> {PW_UNIT} ({nat_private:.0f}%) aren't on a public system at all, mostly private wells that federal rules don't cover.</p>

  {site_nav.terms_box(["violation", "community", "small", "tribal"])}

  <div class="card">
    <div class="bar">
      <div class="chips" id="chips">
        <button class="chip on" data-k="wells">Public water from wells</button>
        <button class="chip" data-k="private">Private wells</button>
        <button class="chip" data-k="viol">Small-system violations</button>
        <button class="chip" data-k="systems">Number of public systems</button>
        <label class="toggle"><input type="checkbox" id="spk" checked> Spikes: people on public water (counties over 150k)</label>
      </div>
      <input id="find" list="counties" placeholder="Find your county"> <button id="reset" class="reset" hidden>&#x2715; Show all states</button>
      <datalist id="counties"></datalist>
    </div>
    <div class="split">
      <div class="mapcol">
        <div id="map"></div>
        <div class="legend"><span id="lo"></span><div class="ramp" id="ramp"></div><span id="hi"></span></div>
      </div>
      <aside id="side"></aside>
    </div>
  </div>
  <p class="note">Public (community) water systems only, as of EPA's {EPA_DATE} download.
     Each system is counted in one home county. Private wells: {'USGS 2020 modeled estimates of households that supply their own water, lower 48 states (Alaska and Hawaii not covered)' if P2020 else 'USGS 2015 county estimates of people who supply their own water'}. Violation rates need at least {MIN_SMALL} small systems in a county ({counties_rated:,} counties qualify); the rest are left blank.
     Tribal systems are tied to tribal lands rather than counties, so they are compared by region below.</p>

  <h2>What stands out</h2>
  <div class="card finds">
    <p><b>Where you live matters more than anything else in the data.</b> Among small systems, the share with a recent
       health-based violation runs from {hi3} down to {lo3}. Minnesota is {mn.r:.0f}%, {mn_rank}th lowest of {len(big)} states.
       A gap that wide is mostly about state rules, testing and reporting, not just water.</p>
    <p><b>Surface water systems get more violations than well systems, at every size.</b> {sw_all:.0f}% of systems that draw from
       rivers and lakes had one in the last five years, vs. {gw_all:.0f}% of well systems. Surface water needs more treatment,
       and every treatment step is another rule to break.</p>
    <table><tr><th>People served</th><th>Well systems with a violation</th><th>Surface water systems</th></tr>{size_rows}</table>
    <p class="note">State-regulated public water systems. States with at least 30 small systems are ranked.</p>
  </div>

  <h2>Tribal systems, region by region</h2>
  <p class="lede" style="font-size:16px">In Minnesota, small tribal systems had about 3.5x the violation rate of similar state systems.
     Nationally the gap is about <b>{(t_hit/t_n)/(s_hit/s_n):.1f}x</b> ({t_hit} of {t_n} tribal systems, {100*t_hit/t_n:.0f}%, vs. {100*s_hit/s_n:.0f}% of state systems in the same regions),
     and it depends on where you look. EPA splits the country into 10 regions; each row lists its states.</p>
  <div class="card"><table>
    <tr><th>EPA region</th><th>Small tribal systems with a violation</th><th>Small state systems with a violation</th><th>Tribal vs. state</th></tr>
    {''.join(rows)}
  </table></div>
  <p class="note">Small systems (under 500 people), health-based violations in the last five years. Regions with fewer than 10 small tribal systems aren't compared. Navajo Nation runs its own program and is not included.
     Recorded violations reflect testing and reporting, not water quality directly.</p>
  <footer style="border-top:1px solid #e6e3dc;margin-top:56px;padding-top:20px;font-size:14px;color:var(--muted)">
    <p><b>Informational only.</b> This site summarizes public records. It is not a health or legal authority and does not tell you whether your water is safe.
       For your own water, read your utility's annual water quality report, or test your well.</p>
    <p>Data: EPA SDWIS via ECHO (public water systems, geographic areas, violations), U.S. Census Bureau 2025 county population estimates, USGS county water use estimates.
       Built with DuckDB SQL and Python/Plotly. Code and method: <a href="https://github.com/louiserosenbaum/US-water-access">github.com/louiserosenbaum/US-water-access</a> &middot; <a href="../">Minnesota map</a> &middot; Louise Rosenbaum</p>
  </footer>
</main>
<script>
const GEO = {geo_js};
const D = {data_js};
const B = {borders_js};
const borders = () => ({{ type: 'scattergeo', mode: 'lines', lon: B.lon, lat: B.lat, hoverinfo: 'skip',
                         line: {{ color: 'rgba(31,41,51,0.75)', width: 1.1 }} }});
const labels = () => ({{ type: 'scattergeo', mode: 'markers+text', lon: B.llon, lat: B.llat, text: B.ltxt, hoverinfo: 'skip',
                        marker: {{ size: 22, color: 'rgba(255,255,255,0.88)', line: {{ color: 'rgba(31,41,51,0.35)', width: 0.6 }} }},
                        textfont: {{ family: 'Inter, sans-serif', size: 10, color: '#1f2933' }}, textposition: 'middle center' }});
const NAT = {nat_rate:.2f};
const NATW = {nat_wells:.2f};
const NATP = {nat_private:.2f};
const NRANK = {NRANK};
const GREENS = [[0,'#f0eedb'],[0.35,'#b7d9a8'],[0.7,'#5aa469'],[1,'#1e6b3e']];
const STATE = {json.dumps(STATE)};
const PAPER = '#f4f1e6';
const BLUES = [[0,'#eef2ee'],[0.35,'#b9cfdf'],[0.7,'#5a8dbb'],[1,'#1f4e79']];
// green = below the national rate, cream = about average, blue = above (like a happiness map: green good)
const DIV = [[0,'#1e7a46'],[0.25,'#79b98a'],[0.5,'#f0eedb'],[0.75,'#7fa8cf'],[1,'#1f4e79']];
const TEAL = [[0,'#eef2ee'],[0.5,'#8fc0a9'],[1,'#2f7d52']];
const fmt = n => n.toLocaleString('en-US');
const LAYERS = {{
  wells:   {{ z: D.wells, cs: BLUES, zmin: 0, zmax: 100, lo: '0% of public water from wells', hi: '100%',
             tip: i => D.wells[i] === null ? 'no data' : D.wells[i].toFixed(0) + '% of public water comes from wells' }},
  private: {{ z: D.private, cs: GREENS, zmin: 0, zmax: 80, lo: '0% on private wells', hi: '80%+',
             tip: i => D.private[i] === null ? 'no estimate' : D.private[i].toFixed(0) + '% of {PW_UNIT} supply their own water (mostly private wells, {PW_YEAR})' }},
  viol:    {{ z: D.viol, cs: DIV, zmin: 0, zmax: 2 * NAT, lo: '0%', hi: Math.round(2 * NAT) + '%+ (national ' + Math.round(NAT) + '%)',
             tip: i => D.viol[i] === null ? 'too few small systems to rate (' + D.small[i] + ')'
                     : D.small_hit[i] + ' of ' + D.small[i] + ' small systems (' + D.viol[i].toFixed(0) + '%) had a health-based violation' }},
  systems: {{ z: D.systems.map(v => Math.log10(v)), cs: TEAL, zmin: 0, zmax: 2.5, lo: '1 system', hi: '300+',
             tip: i => fmt(D.systems[i]) + ' community water systems' }},
}};
let cur = 'wells';
const TOUCH = window.matchMedia && matchMedia('(hover: none)').matches;   // phones: the side panel replaces the tooltip
const hover = k => D.label.map((l, i) => '<b>' + l + '</b><br>' + LAYERS[k].tip(i) + (D.served[i] ? '<br>' + fmt(D.served[i]) + ' people on public water' : ''));
function trace(k) {{
  const L = LAYERS[k];
  return {{ type: 'choropleth', geojson: GEO, locations: D.fips, z: L.z, zmin: L.zmin, zmax: L.zmax,
           colorscale: L.cs, showscale: false, marker: {{ line: {{ color: PAPER, width: 0.25 }} }},
           text: hover(k), hovertemplate: TOUCH ? null : '%{{text}}<extra></extra>', hoverinfo: TOUCH ? 'none' : 'text' }};
}}
const maxServed = Math.max(...D.served);
function spikes() {{
  const lon = [], lat = [];
  D.served.forEach((v, i) => {{
    if (v < 150000) return;                      // only counties with 150,000+ people served, so the map stays readable
    const h = 6 * Math.pow(v / maxServed, 0.75);
    lon.push(D.cent[i][0] - 0.25, D.cent[i][0], D.cent[i][0] + 0.25, D.cent[i][0] - 0.25, null);
    lat.push(D.cent[i][1], D.cent[i][1] + h, D.cent[i][1], D.cent[i][1], null);
  }});
  return {{ type: 'scattergeo', mode: 'lines', lon, lat, fill: 'toself', fillcolor: 'rgba(31,41,51,0.6)',
           line: {{ color: 'rgba(255,255,255,0.95)', width: 0.7 }}, hoverinfo: 'skip', visible: document.getElementById('spk').checked }};
}}
const hl = {{ type: 'choropleth', geojson: GEO, locations: [], z: [], showscale: false, hoverinfo: 'skip',
             colorscale: [[0,'rgba(0,0,0,0)'],[1,'rgba(0,0,0,0)']], marker: {{ line: {{ color: '#1f2933', width: 2 }} }} }};
const layout = {{ margin: {{ l: 0, r: 0, t: 0, b: 0 }}, paper_bgcolor: PAPER, dragmode: false, showlegend: false,
  geo: {{ scope: 'usa', projection: {{ type: 'albers usa', scale: 1 }}, bgcolor: PAPER, showlakes: false,
         showland: true, landcolor: '#e8e4d4', subunitcolor: '#ffffff', subunitwidth: 0.8 }},
  hoverlabel: {{ bgcolor: '#fff', bordercolor: '#e3dfcf', font: {{ family: 'Inter, sans-serif', size: 13, color: '#1f2933' }} }} }};
Plotly.newPlot('map', [trace(cur), hl, spikes(), {{ type: 'choropleth', geojson: GEO, locations: [], z: [], showscale: false, hoverinfo: 'skip' }}, borders()], layout, {{ displayModeBar: false, responsive: true, scrollZoom: false }});

function legend() {{
  const L = LAYERS[cur];
  document.getElementById('ramp').style.background = 'linear-gradient(90deg,' + L.cs.map(s => s[1] + ' ' + s[0] * 100 + '%').join(',') + ')';
  document.getElementById('lo').textContent = L.lo;
  document.getElementById('hi').textContent = L.hi;
}}
legend();
document.querySelectorAll('.chip').forEach(b => b.onclick = () => {{
  document.querySelectorAll('.chip').forEach(c => c.classList.toggle('on', c === b));
  cur = b.dataset.k;
  if (!selState) {{ Plotly.react('map', [trace(cur), Object.assign({{}}, hl), spikes(), {{ type: 'choropleth', geojson: GEO, locations: [], z: [], showscale: false, hoverinfo: 'skip' }}, borders()], document.getElementById('map').layout); summary(); }}
  legend();
}});
document.getElementById('spk').onchange = () => Plotly.restyle('map', {{ visible: document.getElementById('spk').checked }}, [2]);
const pct = v => v === null || v === undefined ? '&ndash;' : Math.round(v) + '%';
const ordinal = n => n + (n % 10 === 1 && n % 100 !== 11 ? 'st' : n % 10 === 2 && n % 100 !== 12 ? 'nd' : n % 10 === 3 && n % 100 !== 13 ? 'rd' : 'th');
const side = document.getElementById('side');
const ABOUT = {{
  wells:   ['Public water from wells', 'Share of people on public water whose system pumps groundwater from wells, rather than using rivers or lakes.', NATW],
  private: ['Private wells', 'Share of people who supply their own water, almost always a private well. Federal drinking water rules don’t cover these.', NATP],
  viol:    ['Small-system violations', 'Share of small public systems (under 500 people) with a health-based violation in the last five years. Blank counties have fewer than 5 small systems. The Minnesota map counts systems of every size, so its numbers are different.', NAT],
  systems: ['Number of public systems', 'How many public water systems are based in each county. Many small systems usually means many small towns, parks and subdivisions.', null],
}};
function bar(label, val, valText, stateVal, stateCode, usVal, max) {{
  max = max || 100;
  const w = val === null ? 0 : Math.min(100, 100 * val / max), m = stateVal === null || stateVal === undefined ? null : Math.min(100, 100 * stateVal / max);
  return '<div class="met"><div class="top"><span>' + label + '</span><b>' + valText + '</b></div>' +
    '<div class="track"><div class="fill" style="width:' + w + '%"></div>' + (m === null ? '' : '<div class="mark" style="left:' + m + '%"></div>') + '</div>' +
    '<div class="cap">' + (m === null ? '' : stateCode + ' ' + pct(stateVal) + ' (orange line) &middot; ') + 'U.S. ' + pct(usVal) + '</div></div>';
}}
function summary() {{
  const [title, text, nat] = ABOUT[cur];
  const vals = D.fips.map((f, i) => [cur === 'systems' ? D.systems[i] : LAYERS[cur].z[i], i]).filter(x => x[0] !== null && x[0] !== undefined);
  vals.sort((a, b) => (b[0] - a[0]) || (D.served[b[1]] - D.served[a[1]]));   // ties: bigger counties first
  const fmtv = v => cur === 'systems' ? fmt(v) + ' systems' : Math.round(v) + '%';
  const top = vals.slice(0, 5).map(([v, i]) => '<li>' + D.label[i] + ': ' + fmtv(v) + '</li>').join('');
  side.innerHTML = '<h3>' + title + '</h3><p class="sub">' + text + '</p>' +
    (nat === null ? '' : '<p><b>U.S.: ' + pct(nat) + '</b></p>') +
    (cur === 'wells' ? '<p class="sub">' + fmt(vals.filter(x => x[0] >= 99.5).length) + ' counties get all their public water from wells.</p>' : '') +
    '<p style="margin-bottom:2px">Highest' + (cur === 'wells' ? ' (largest counties first)' : '') + ':</p><ol class="rank">' + top + '</ol>' +
    '<p class="sub"><b>Click any county</b> for its full profile, or use Find your county.</p>';
}}
function stateView(code) {{
  const S = STATE[code];
  side.innerHTML = '<button class="back" id="back">&larr; All states</button><h3>' + S.name + '</h3>' +
    '<p class="sub">' + fmt(S.systems) + ' public water systems serving ' + fmt(S.served) + ' people</p>' +
    bar('On private wells', S.private, pct(S.private), null, '', NATP) +
    bar('Public water from wells', S.wells, pct(S.wells), null, '', NATW) +
    bar('Small systems with a violation', S.viol, S.viol === null ? 'too few' : pct(S.viol), null, '', NAT) +
    (S.rank ? '<p>' + (S.rank <= NRANK / 2 ? ordinal(S.rank) + ' lowest' : ordinal(NRANK - S.rank + 1) + ' highest') + ' violation rate of ' + NRANK + ' states.</p>' : '') +
    '<div class="btnrow"><button id="copy">Copy link</button></div><p class="sub"><b>Click a county</b> in ' + S.name + ' for its profile.</p>';
  wire();
}}
const SYS = {{}};
async function systems(code) {{
  if (SYS[code]) return SYS[code];
  try {{ SYS[code] = await (await fetch('systems/' + code + '.json')).json(); }} catch (e) {{ SYS[code] = {{}}; }}
  return SYS[code];
}}

const STAND = {{
  viol:    {{ arr: D.viol, big: i => D.small_hit[i] + ' of ' + D.small[i], line: 'small water systems here had a health-based violation in the last five years', val: v => Math.round(v) + '%', what: 'highest violation rate' }},
  wells:   {{ arr: D.wells, big: i => pct(D.wells[i]), line: 'of public water here is pumped from wells', val: v => Math.round(v) + '%', what: 'most well water' }},
  private: {{ arr: D.private, big: i => pct(D.private[i]), line: 'of people here are on a private well', val: v => Math.round(v) + '%', what: 'most private wells' }},
  systems: {{ arr: D.systems, big: i => fmt(D.systems[i]), line: 'public water systems are based here', val: v => fmt(v), what: 'most systems' }},
}};
function standing(i) {{
  const S = STAND[cur], v = S.arr[i];
  if (v === null || v === undefined)
    return '<div class="stand"><p class="line">Only ' + D.small[i] + ' small system' + (D.small[i] === 1 ? '' : 's') + ' here, too few to rate fairly. Switch layers to see how this county compares.</p></div>';
  const vals = [];
  S.arr.forEach((x, j) => {{ if (x !== null && x !== undefined) vals.push([x, j]); }});
  vals.sort((a, b) => b[0] - a[0]);
  const n = vals.length, above = vals.filter(x => x[0] > v).length, tied = vals.filter(x => x[0] === v).length;
  const rank = above + 1, max = vals[0][0] || 1;
  const W = 300, H = 132, x0 = 6, x1 = 294, yT = 46, yB = 110;
  const sc = cur === 'systems' ? (u => Math.sqrt(u / max)) : (u => u / max);
  const X = k => x0 + (x1 - x0) * k / Math.max(1, n - 1), Y = u => yB - (yB - yT) * sc(u);
  const step = Math.max(1, Math.floor(n / 160));
  let d = 'M' + X(0) + ',' + yB;
  for (let k = 0; k < n; k += step) d += ' L' + X(k).toFixed(1) + ',' + Y(vals[k][0]).toFixed(1);
  d += ' L' + X(n - 1) + ',' + Y(vals[n - 1][0]).toFixed(1) + ' L' + X(n - 1) + ',' + yB + ' Z';
  const mx = X(above + (tied - 1) / 2), my = Y(v);
  const anchor = mx < 70 ? 'start' : mx > 230 ? 'end' : 'middle';
  const top = vals[0][1], ntop = vals.filter(x => x[0] === vals[0][0]).length;
  const topText = ntop > 1 ? fmt(ntop) + ' counties at ' + S.val(vals[0][0]) : 'Highest: ' + D.label[top] + ', ' + S.val(vals[0][0]);
  const svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="All counties ranked">' +
    '<path d="' + d + '" fill="#cdd9e6" stroke="#1f4e79" stroke-width="1.5"/>' +
    '<line x1="' + x0 + '" y1="' + yB + '" x2="' + x1 + '" y2="' + yB + '" stroke="#9aa3ad" stroke-width="1"/>' +
    '<text x="' + x0 + '" y="12" font-size="10" fill="#5b6570">' + topText + '</text>' +
    '<polygon points="' + (mx - 6) + ',' + (my - 13) + ' ' + (mx + 6) + ',' + (my - 13) + ' ' + mx + ',' + (my - 3) + '" fill="#d2691e"/>' +
    '<text x="' + mx + '" y="' + (my - 17) + '" font-size="11" font-weight="700" fill="#b4531a" text-anchor="' + anchor + '">This county</text>' +
    '<text x="' + x0 + '" y="' + (yB + 14) + '" font-size="10" fill="#5b6570">' + S.what + '</text>' +
    '<text x="' + x1 + '" y="' + (yB + 14) + '" font-size="10" fill="#5b6570" text-anchor="end">least</text></svg>';
  const others = fmt(tied - 1) + ' other' + (tied === 2 ? '' : 's');
  const tie = tied < 2 ? '' : rank === 1 ? ', along with ' + others : ' (tied with ' + others + ')';
  return '<div class="stand"><div class="big">' + S.big(i) + '</div><p class="line">' + S.line + '</p>' +
    '<p class="rank">' + (tied > 1 && rank === 1 ? 'Tied for #1' : '#' + fmt(rank)) + ' of ' + fmt(n) + ' counties for ' + S.what + tie + '</p>' + svg + '</div>';
}}
async function countyView(i) {{
  const S = STATE[D.state[i]] || {{}}, st = D.state[i];
  side.innerHTML = '<button class="back" id="back">&larr; ' + (S.name || 'All states') + '</button><h3>' + D.label[i] + '</h3>' +
    '<p class="sub">' + (D.pop[i] ? fmt(D.pop[i]) + ' people (2025)' : '') + '</p>' + standing(i) +
    bar('On private wells', D.private[i], pct(D.private[i]), S.private, st, NATP) +
    bar('Public water from wells', D.wells[i], pct(D.wells[i]), S.wells, st, NATW) +
    bar('Small systems with a violation', D.viol[i], D.viol[i] === null ? 'too few to rate (' + D.small[i] + ')' : D.small_hit[i] + ' of ' + D.small[i] + ' (' + pct(D.viol[i]) + ')', S.viol, st, NAT) +
    '<div class="btnrow"><button id="copy">Copy link to this county</button></div>' +
    '<h4 style="margin:14px 0 2px">' + fmt(D.systems[i]) + ' public water system' + (D.systems[i] === 1 ? '' : 's') + '</h4><div id="syslist" class="sub">Loading&hellip;</div>';
  document.getElementById('back').onclick = () => select(selState, null);
  wire(true);
  const list = (await systems(st))[D.fips[i]] || [];
  const el = document.getElementById('syslist');
  if (!el) return;
  el.className = '';
  el.innerHTML = list.length ? list.map(([n, p, w, v]) => '<div class="sys"><b>' + n + '</b><span>' + fmt(p) + ' people &middot; ' + (w ? 'Wells' : 'River or lake') +
      (v ? ' &middot; <span class="flag">health-based violation</span>' : '') + '</span></div>').join('') +
      (D.systems[i] > list.length ? '<p class="sub">Largest ' + list.length + ' shown.</p>' : '')
    : '<p class="sub">No public systems listed for this county.</p>';
}}
function wire(keepBack) {{
  const b = document.getElementById('back');
  if (b && !keepBack) b.onclick = () => select(null, null);
  const c = document.getElementById('copy');
  if (c) c.onclick = () => {{
    try {{ navigator.clipboard.writeText(location.href); c.textContent = 'Link copied'; }} catch (e) {{ c.textContent = 'Copy the address bar'; }}
  }};
}}

// ---- selection: a whole state, and optionally one county in it; mirrored in the address (#MN or #27053) ----
const hlc = {{ type: 'choropleth', geojson: GEO, locations: [], z: [], showscale: false, hoverinfo: 'skip',
              colorscale: [[0,'rgba(0,0,0,0)'],[1,'rgba(0,0,0,0)']], marker: {{ line: {{ color: '#1f2933', width: 2.5 }} }} }};
let selState = null, selCounty = null;
function draw() {{
  const S = selState ? STATE[selState] : null;
  hl.locations = S ? D.fips.filter((f, i) => D.state[i] === selState) : []; hl.z = hl.locations.map(() => 0);
  hl.marker = {{ line: {{ color: '#1f2933', width: 0.8 }} }};
  hlc.locations = selCounty === null ? [] : [D.fips[selCounty]]; hlc.z = hlc.locations.map(() => 0);
  const zoomed = S && S.center;
  const geo = Object.assign({{}}, layout.geo, zoomed ? {{ center: {{ lon: S.center[0], lat: S.center[1] }}, projection: {{ type: 'albers usa', scale: S.scale }} }}
                                                   : {{ center: {{}}, projection: {{ type: 'albers usa', scale: 1 }} }});
  Plotly.react('map', [trace(cur), hl, Object.assign(spikes(), zoomed ? {{ visible: false }} : {{}}), hlc, borders()],
               Object.assign({{}}, document.getElementById('map').layout, {{ geo }}));
  if (selCounty !== null) countyView(selCounty);
  else if (S) stateView(selState);
  else summary();
}}
function select(state, county) {{
  selState = state; selCounty = county;
  document.getElementById('find').value = county !== null ? D.label[county] : '';
  const h = county !== null ? '#' + D.fips[county] : state ? '#' + state : '';
  try {{ history.replaceState(null, '', location.pathname + location.search + h); }} catch (e) {{}}
  document.getElementById('reset').hidden = !state;
  draw();
}}
document.getElementById('reset').onclick = () => select(null, null);
document.addEventListener('keydown', e => {{ if (e.key === 'Escape' && selState) select(selCounty !== null ? selState : null, null); }});
const onCounty = e => {{ const p = e.points[0]; return p && p.curveNumber === 0 ? p.pointIndex : null; }};
document.getElementById('map').on('plotly_click', e => {{ const i = onCounty(e); if (i === null) return; if (i === selCounty) select(selState, null); else select(D.state[i], i); }});
summary();

const dl = document.getElementById('counties');
dl.innerHTML = D.label.map(l => '<option value="' + l + '">').join('');
document.getElementById('find').addEventListener('input', ev => {{ if (!ev.target.value && selState) select(null, null); }});
document.getElementById('find').addEventListener('change', ev => {{
  const i = D.label.indexOf(ev.target.value);
  if (i >= 0) select(D.state[i], i);
}});
// re-draw with the current selection when the layer changes
document.querySelectorAll('.chip').forEach(b => b.addEventListener('click', () => {{ if (selState) setTimeout(draw, 0); }}));
// open on a shared link (and when the link changes)
window.addEventListener('hashchange', () => openHash());
function openHash() {{
  const h = decodeURIComponent(location.hash.slice(1));
  if (/^\\d{{5}}$/.test(h)) {{ const i = D.fips.indexOf(h); if (i >= 0) {{ select(D.state[i], i); document.getElementById('find').value = D.label[i]; }} }}
  else if (STATE[h.toUpperCase()]) select(h.toUpperCase(), null);
}}
openHash();
</script>
</body></html>
"""
out = Path("docs/us/index.html")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html)
print(f"wrote {out} ({out.stat().st_size // 1024} KB, {len(d)} counties, national small-system rate {nat_rate:.1f}%, wells {nat_wells:.0f}%)")
