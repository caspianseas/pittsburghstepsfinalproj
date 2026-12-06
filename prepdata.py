#note that much of this code is reused from my midterm project with some modifications to add 311 data and missing data flags.

from pathlib import Path
import geopandas as gpd
import numpy as np
import pandas as pd
import certifi
import requests


BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "dataraw"
CLEAN_DIR = BASE_DIR / "dataclean"
CLEAN_DIR.mkdir(exist_ok=True)


def find_col(df, prefix):
    matches = [c for c in df.columns if c.startswith(prefix)]
    if not matches:
        raise KeyError(f"Could not find column starting with '{prefix}'.")
    return matches[0]


# 1. CENSUS INCOME & POPULATION copied over from analyze_stairs.py midterm

income_df = pd.read_csv(RAW_DIR / "income.csv", header=0, skiprows=[1])
pop_df = pd.read_csv(RAW_DIR / "pop.csv", header=0, skiprows=[1])

inc_col = find_col(income_df, "B19013")
pop_col = find_col(pop_df, "B01003")

income_df["GEOID"] = (
    income_df["GEO_ID"].astype(str).str.replace(".*US", "", regex=True).str.zfill(11)
)
pop_df["GEOID"] = (
    pop_df["GEO_ID"].astype(str).str.replace(".*US", "", regex=True).str.zfill(11)
)

income_df["median_hh_income"] = pd.to_numeric(income_df[inc_col], errors="coerce")
pop_df["total_population"] = pd.to_numeric(pop_df[pop_col], errors="coerce")

census_df = pd.merge(
    income_df[["GEOID", "median_hh_income"]],
    pop_df[["GEOID", "total_population"]],
    on="GEOID",
    how="inner",
)



# 2. PITTSBURGH BOUNDARY, TRACTS & INCOME TERTILES
places = gpd.read_file(f"zip://{RAW_DIR / 'tl_2024_42_place.zip'}").to_crs(epsg=3857)
pgh_boundary = places[places["NAME"] == "Pittsburgh"]

tracts = gpd.read_file(f"zip://{RAW_DIR / 'tl_2024_42_tract.zip'}").to_crs(epsg=3857)
allegheny_tracts = tracts[tracts["COUNTYFP"] == "003"].copy()

pgh_tracts = allegheny_tracts[
    allegheny_tracts.geometry.centroid.within(pgh_boundary.union_all())
].copy()

pgh_tracts["GEOID"] = pgh_tracts["GEOID"].astype(str).str.zfill(11)
pgh_tracts = pgh_tracts.merge(census_df, on="GEOID", how="inner")

# [REUSED] Same residential tract filter (>50 pop and >$0 income)
analysis_gdf = pgh_tracts[
    (pgh_tracts["total_population"] > 50) & (pgh_tracts["median_hh_income"] > 0)
].copy()

# [MODIFIED] Same pd.qcut tertiles from analyze_stairs.py, converted to string so GeoJSON export works cleanly
analysis_gdf["income_group"] = pd.qcut(
    analysis_gdf["median_hh_income"],
    q=3,
    labels=["Lower Income", "Middle Income", "Higher Income"],
).astype(str)


# 3. STAIRWAYS SPATIAL JOIN & MISSING-DATA AUDIT
stairs = gpd.read_file(RAW_DIR / "pittsburgh_steps.geojson").to_crs(epsg=3857)

stairs_pts = gpd.GeoDataFrame(
    stairs[["id"]].copy(),
    geometry=stairs.geometry.representative_point(),
    crs=stairs.crs,
)

stairs_to_tract = (
    gpd.sjoin(
        stairs_pts,
        analysis_gdf[["GEOID", "median_hh_income", "income_group", "geometry"]],
        how="left",
        predicate="within",
    )
    .drop_duplicates(subset=["id"])
    .drop(columns=["geometry", "index_right"])
)


stairs_audited = stairs.merge(stairs_to_tract, on="id", how="left")
stairs_audited["has_assessment_score"] = stairs_audited["overall_score"].notna()
stairs_audited["has_installed_date"] = stairs_audited["installed"].notna()

stair_stats = (
    stairs_audited.dropna(subset=["GEOID"])
    .groupby("GEOID")
    .agg(
        stairway_count=("id", "count"),
        unscored_stair_count=("has_assessment_score", lambda s: (~s).sum()),
    )
    .reset_index()
)


analysis_gdf = analysis_gdf.merge(stair_stats, on="GEOID", how="left")
analysis_gdf["stairway_count"] = analysis_gdf["stairway_count"].fillna(0).astype(int)
analysis_gdf["unscored_stair_count"] = (
    analysis_gdf["unscored_stair_count"].fillna(0).astype(int)
)
analysis_gdf["stairs_per_1k"] = (
    (analysis_gdf["stairway_count"] / analysis_gdf["total_population"]) * 1000
).round(2)



# 4. 311 STEP SERVICE REQUESTS
df_311 = pd.read_csv(RAW_DIR / "pgh_311_steps.csv")
df_311["longitude"] = pd.to_numeric(df_311["longitude"], errors="coerce")
df_311["latitude"] = pd.to_numeric(df_311["latitude"], errors="coerce")

total_311_raw = len(df_311)
df_311_valid = df_311.dropna(subset=["longitude", "latitude"]).copy()

# Convert lat/lon columns into a GeoDataFrame and match the CRS (EPSG:3857) of analysis_gdf
gdf_311 = gpd.GeoDataFrame(
    df_311_valid,
    geometry=gpd.points_from_xy(df_311_valid["longitude"], df_311_valid["latitude"]),
    crs="EPSG:4326",
).to_crs(epsg=3857)

# Spatial join: find which residential census tract each 311 ticket falls inside
tickets_joined = gpd.sjoin(
    gdf_311,
    analysis_gdf[["GEOID", "median_hh_income", "income_group", "geometry"]],
    how="inner",
    predicate="within",
).drop(columns=["index_right"])

# Count 311 tickets per tract and compute tickets per staircase
ticket_counts = (
    tickets_joined.groupby("GEOID").size().reset_index(name="step_311_count")
)
analysis_gdf = analysis_gdf.merge(ticket_counts, on="GEOID", how="left")
analysis_gdf["step_311_count"] = analysis_gdf["step_311_count"].fillna(0).astype(int)
analysis_gdf["tickets_per_stair"] = np.where(
    analysis_gdf["stairway_count"] > 0,
    (analysis_gdf["step_311_count"] / analysis_gdf["stairway_count"]).round(2),
    0.0,
)



# 5. EXPORT CLEAN LAYERS FOR STREAMLIT + LEAFMAP
keep_tract_cols = [
    "GEOID",
    "NAME",
    "median_hh_income",
    "total_population",
    "income_group",
    "stairway_count",
    "unscored_stair_count",
    "stairs_per_1k",
    "step_311_count",
    "tickets_per_stair",
    "geometry",
]
analysis_gdf[keep_tract_cols].to_crs(epsg=4326).to_file(
    CLEAN_DIR / "tracts_summary.geojson", driver="GeoJSON"
)

keep_stair_cols = [
    "id",
    "name",
    "material",
    "number_of_steps",
    "length",
    "installed",
    "overall_score",
    "detour_score",
    "transit_score",
    "maintenance_responsibility",
    "image",
    "GEOID",
    "income_group",
    "has_assessment_score",
    "has_installed_date",
    "geometry",
]
stairs_audited[keep_stair_cols].to_crs(epsg=4326).to_file(
    CLEAN_DIR / "steps_audited.geojson", driver="GeoJSON"
)

keep_311_cols = [
    c
    for c in [
        "request_id",
        "created_date_et",
        "closed_date_et",
        "status",
        "subject",
        "legacy_subject",
        "neighborhood",
        "origin",
        "geo_accuracy",
        "GEOID",
        "income_group",
        "geometry",
    ]
    if c in tickets_joined.columns
]
tickets_joined[keep_311_cols].to_crs(epsg=4326).to_file(
    CLEAN_DIR / "tickets_311_steps.geojson", driver="GeoJSON"
)


# 6. DATA AUDIT SUMMARY PRINTOUT
print("\n" + "DATA AUDIT SUMMARY".center(50, "="))
print(f"Residential tracts analyzed: {len(analysis_gdf)}")
print(f"Total staircases in WPRDC inventory: {len(stairs_audited)}")
print(
    f"Staircases MISSING 2018 overall_score: "
    f"{(~stairs_audited['has_assessment_score']).sum()} "
    f"({(~stairs_audited['has_assessment_score']).mean()*100:.1f}%)"
)
print(
    f"Staircases MISSING installed date: "
    f"{(~stairs_audited['has_installed_date']).sum()} "
    f"({(~stairs_audited['has_installed_date']).mean()*100:.1f}%)"
)
print(f"\n311 step tickets downloaded: {total_311_raw}")
print(f"311 step tickets with valid lat/lon: {len(df_311_valid)}")
print(f"311 step tickets inside residential tracts: {len(tickets_joined)}")
if "geo_accuracy" in tickets_joined.columns:
    print("\n311 Geo-Accuracy Breakdown:")
    print(tickets_joined["geo_accuracy"].value_counts(dropna=False).to_string())

print("\nSummary by Income Group:")
summary = analysis_gdf.groupby("income_group")[
    ["stairway_count", "unscored_stair_count", "step_311_count"]
].sum()
summary["pct_unscored"] = (
    summary["unscored_stair_count"] / summary["stairway_count"] * 100
).round(1)
print(summary.to_string())
print("====================================================\n")
print("GeoJSONs saved to data_clean/")