# Customer Segmentation & Retention Analysis (RFM, K-Means, Cohorts)

**Tools:** PostgreSQL · Python (pandas, scikit-learn, seaborn) · Power BI

> **Business problem:** A UK online retailer sends the same marketing to every customer. Who are the high-value customers worth protecting, who is slipping away, and how well does the business keep customers after their first purchase?

![Dashboard](images/dashboard_overview.png)
<!-- Replace with your Power BI screenshot -->

## Key findings
<!-- Fill in with YOUR numbers. Format: finding → evidence → action. -->
1. **Concentration:** _The top 20% of customers generate X% of revenue._
2. **Champions:** _X% of customers (Champions) drive Y% of revenue._
3. **At-risk value:** _N previously frequent, high-spend customers haven't ordered in 90+ days, representing R£X of historical revenue._
4. **Retention:** _Average month-1 retention is X%; the best cohort was ... and the worst was ..._
5. **Validation:** _K-Means (k=…) broadly agrees with the RFM segments, confirming ..._

## Recommended actions by segment
| Segment | Action |
|---|---|
| Champions | Early access, loyalty rewards, referral programme |
| Loyal | Upsell and bundle offers |
| New / Promising | Onboarding series to drive the second purchase |
| Needs Attention | Time-limited offer, reminder on usual buying cycle |
| At Risk (high value) | Personal win-back outreach, highest priority |
| About to Sleep / Lost | Low-cost reactivation email, then suppress |

## Approach
| Step | Where | What |
|---|---|---|
| 1. Clean | `sql/01_schema_and_cleaning.sql`, notebook §1 | Remove cancellations, guest checkouts, non-product lines, duplicates |
| 2. RFM | `sql/02_rfm_and_cohorts.sql`, notebook §2 | Recency, frequency, monetary; quintile scoring; segment rules |
| 3. Validate | notebook §3 | K-Means with silhouette-based choice of k |
| 4. Retention | SQL + notebook §4 | Monthly acquisition cohorts and retention heatmap |
| 5. Report | `powerbi/` | 3-page dashboard with a win-back target list |

## Skills demonstrated
Data cleaning · `NTILE`, `FIRST_VALUE`, `PERCENT_RANK` window functions · cohort analysis · unsupervised learning · translating segments into marketing actions · DAX

## How to run
```bash
pip install -r requirements.txt
python python/01_rfm_segmentation.py data/raw/online_retail_II.csv
```
Outputs go to `images/` and `data/processed/`.

## Limitations
- About a fifth of rows have no customer ID (guest checkouts) and are excluded, so totals understate real revenue.
- Wholesale buyers inflate monetary values; a retailer would likely analyse them separately.
- Two years of data limit how long a customer must be silent before "lost" is reliable.
