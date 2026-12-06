
"""
this script asks the WPRDC API for all 311 tickets that have "step" 
in the subject or legacy_subject fields, and saves them to a CSV file.
 It also prints a breakdown of the number of tickets by subject and geo accuracy.
 the data is limited to about the last two years.
"""

from pathlib import Path
import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "dataraw"

url = "https://data.wprdc.org/api/3/action/datastore_search_sql"
sql = """
SELECT *
FROM "5202679a-d243-402e-b82a-63189995a942"
WHERE LOWER(subject) LIKE '%step%'
   OR LOWER(legacy_subject) LIKE '%step%'
"""

print("Workin on it king")
response = requests.get(url, params={"sql": sql}, timeout=60)
data = response.json()

if not data.get("success"):
    raise RuntimeError(f"API error: {data}")

df = pd.DataFrame(data["result"]["records"])
out_path = RAW_DIR / "pgh_311_steps.csv"
df.to_csv(out_path, index=False)

print(f"\nSaved {len(df)} total step-related 311 tickets to {out_path}\n")
print("Breakdown by Subject & Geo Accuracy")
print(
    df.groupby(["subject", "legacy_subject", "geo_accuracy"], dropna=False)
    .size()
    .reset_index(name="count")
    .sort_values("count", ascending=False)
    .to_string(index=False)
)