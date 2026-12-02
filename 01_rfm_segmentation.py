# %% [markdown]
# # Customer Segmentation: RFM + K-Means + Cohort Retention
# Open as a notebook (cells marked `# %%`) or convert: `jupytext --to ipynb python/01_rfm_segmentation.py`
#
# **Business questions**
# 1. Who are our most valuable customers and how concentrated is revenue?
# 2. Which customers are slipping away and worth a win-back campaign?
# 3. How well do we retain customers after their first purchase?

# %%
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

sns.set_theme(style="whitegrid")
PATH = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else Path("data/raw/online_retail_II.csv")
OUT = Path("images"); OUT.mkdir(exist_ok=True)
PROCESSED = Path("data/processed"); PROCESSED.mkdir(parents=True, exist_ok=True)

# %% [markdown]
# ## 1. Load and clean
# Works with the Kaggle CSV (`online_retail_II.csv`) or the UCI Excel file (both sheets).

# %%
if PATH.suffix == ".xlsx":
    raw = pd.concat(pd.read_excel(PATH, sheet_name=None).values(), ignore_index=True)
else:
    raw = pd.read_csv(PATH, encoding="latin-1")

raw = raw.rename(columns={"Invoice": "invoice", "StockCode": "stock_code", "Description": "description",
                          "Quantity": "quantity", "InvoiceDate": "invoice_date", "Price": "price",
                          "Customer ID": "customer_id", "Country": "country",
                          "InvoiceNo": "invoice", "UnitPrice": "price", "CustomerID": "customer_id"})
raw["invoice_date"] = pd.to_datetime(raw["invoice_date"])
print(f"Raw rows: {len(raw):,}")

profile = {
    "missing_customer_id": int(raw["customer_id"].isna().sum()),
    "cancellations": int(raw["invoice"].astype(str).str.startswith("C").sum()),
    "non_positive_qty": int((raw["quantity"] <= 0).sum()),
    "non_positive_price": int((raw["price"] <= 0).sum()),
    "duplicate_rows": int(raw.duplicated().sum()),
}
print(profile)

# %%
df = raw.dropna(subset=["customer_id"]).copy()
df = df[~df["invoice"].astype(str).str.startswith("C")]
df = df[(df["quantity"] > 0) & (df["price"] > 0)]
df = df[df["stock_code"].astype(str).str.match(r"^\d{5}")]      # drop postage / fees / adjustments
df = df.drop_duplicates()
df["customer_id"] = df["customer_id"].astype(int).astype(str)
df["line_total"] = df["quantity"] * df["price"]
print(f"Clean rows: {len(df):,} | customers: {df['customer_id'].nunique():,} | "
      f"{df['invoice_date'].min().date()} to {df['invoice_date'].max().date()}")

# %% [markdown]
# ## 2. Build RFM table

# %%
snapshot = df["invoice_date"].max().normalize() + pd.Timedelta(days=1)
rfm = (df.groupby("customer_id")
         .agg(recency=("invoice_date", lambda s: (snapshot - s.max()).days),
              frequency=("invoice", "nunique"),
              monetary=("line_total", "sum"))
         .reset_index())

# quintile scores (rank first so ties never break qcut)
rfm["r_score"] = pd.qcut(rfm["recency"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)


def label(r) -> str:
    if r.r_score >= 4 and r.f_score >= 4: return "Champions"
    if r.r_score >= 3 and r.f_score >= 3: return "Loyal"
    if r.r_score >= 4 and r.f_score <= 2: return "New / Promising"
    if r.r_score == 3 and r.f_score <= 2: return "Needs Attention"
    if r.r_score <= 2 and r.f_score >= 4: return "At Risk (high value)"
    if r.r_score <= 2 and r.f_score >= 2: return "About to Sleep"
    return "Lost"


rfm["segment"] = rfm.apply(label, axis=1)

summary = (rfm.groupby("segment")
              .agg(customers=("customer_id", "count"), revenue=("monetary", "sum"), avg_spend=("monetary", "mean"))
              .assign(pct_customers=lambda d: d["customers"] / d["customers"].sum() * 100,
                      pct_revenue=lambda d: d["revenue"] / d["revenue"].sum() * 100)
              .sort_values("revenue", ascending=False).round(1))
print(summary)

top20 = rfm.sort_values("monetary", ascending=False).head(int(len(rfm) * 0.2))["monetary"].sum() / rfm["monetary"].sum()
print(f"\nTop 20% of customers generate {top20:.1%} of revenue")

# %%
fig, ax = plt.subplots(figsize=(9, 5))
sns.barplot(data=summary.reset_index(), y="segment", x="pct_revenue", color="#2563eb", ax=ax)
ax.set(title="Share of revenue by RFM segment", xlabel="% of revenue", ylabel="")
fig.tight_layout(); fig.savefig(OUT / "revenue_by_segment.png", dpi=150); plt.show()

# %% [markdown]
# ## 3. Data-driven check: K-Means clustering
# RFM rules are interpretable but arbitrary. K-Means gives an independent view of the structure.

# %%
X = np.log1p(rfm[["recency", "frequency", "monetary"]])      # log to tame skew
X = StandardScaler().fit_transform(X)

scores = {}
for k in range(2, 8):
    km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
    scores[k] = silhouette_score(X, km.labels_, sample_size=min(5000, len(X)), random_state=42)
print({k: round(v, 3) for k, v in scores.items()})
best_k = max(scores, key=scores.get)
print("Best k by silhouette:", best_k)

# %%
rfm["cluster"] = KMeans(n_clusters=best_k, n_init=10, random_state=42).fit_predict(X)
cluster_profile = rfm.groupby("cluster").agg(
    customers=("customer_id", "count"),
    recency=("recency", "median"), frequency=("frequency", "median"), monetary=("monetary", "median")).round(1)
print(cluster_profile)

pd.crosstab(rfm["segment"], rfm["cluster"]).to_csv(PROCESSED / "segment_vs_cluster.csv")

# %% [markdown]
# ## 4. Cohort retention

# %%
df["order_month"] = df["invoice_date"].dt.to_period("M")
df["cohort_month"] = df.groupby("customer_id")["order_month"].transform("min")
df["month_index"] = (df["order_month"] - df["cohort_month"]).apply(lambda x: x.n)

cohort = (df.groupby(["cohort_month", "month_index"])["customer_id"].nunique().reset_index()
            .pivot(index="cohort_month", columns="month_index", values="customer_id"))
retention = cohort.divide(cohort[0], axis=0) * 100

fig, ax = plt.subplots(figsize=(13, 7))
sns.heatmap(retention.iloc[:, :13], annot=True, fmt=".0f", cmap="Blues", vmin=0, vmax=60,
            cbar_kws={"label": "% of cohort active"}, ax=ax)
ax.set(title="Monthly cohort retention (%)", xlabel="Months since first purchase", ylabel="Cohort")
fig.tight_layout(); fig.savefig(OUT / "cohort_retention.png", dpi=150); plt.show()

print("Avg month-1 retention: %.1f%%" % retention[1].mean())

# %% [markdown]
# ## 5. Export for Power BI

# %%
rfm.to_csv(PROCESSED / "rfm_customers.csv", index=False)
retention.reset_index().assign(cohort_month=lambda d: d["cohort_month"].astype(str)).to_csv(PROCESSED / "cohort_retention.csv", index=False)
summary.reset_index().to_csv(PROCESSED / "segment_summary.csv", index=False)
print("Exported to", PROCESSED)
