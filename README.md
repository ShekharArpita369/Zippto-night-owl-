# Zippto Night Owl

### Are late-night orders making or losing money?

[**Live Dashboard**](https://zipptonightowldashboard.streamlit.app/) · [**Full Report**](Report.pdf) · [**SQL**](queries.sql)

**Author:** Arpita Shekhar · Data Analyst (Gen AI), Build round · December 2026

---

## Executive summary

**Night delivery is losing money.** Between 28 September and 22 November 2026, each night order (00:00–04:00 IST) lost **₹21.52**, while each day order earned **₹97.17**, for a total night loss of **₹6.32 lakh**. Free delivery raised night orders by 14.85%, but that gain faded within eight weeks and came at a lower margin.

| Night loss | Margin per night order | Night order lift | Lift by week 8 |
|:---:|:---:|:---:|:---:|
| **₹6.32 lakh** | **−₹21.52** | **+14.85%** | **0.0%** |

## Recommendations

| Action | Why |
|---|---|
| **End free night delivery** | Loss per order: ₹32.93 free, ₹8.29 with fee |
| **Test 2 night stores** (Gurugram, Hyderabad) | Too few orders for 4 |
| **Keep Bengaluru, grow Mumbai** | Closest to break-even |

**Expected night margin (8 weeks)**

`Actual −₹6.32L` → `With fee −₹3.7L` → `+ Stop Gurugram & Hyderabad +₹0.6L`

*The last two figures are estimates.*

**Review in 4 weeks:** keep 2 stores if margin per order is ₹0 or more and on-time rate falls by 2 points at most. Otherwise, consider pausing nights there.

## Key findings

**The problem is store cost.** A night order earns ₹48.71 but carries ₹70.23 of store cost. Stores average 33 night orders; about 47 are needed to break even.

<p align="center">
  <img width="100%" alt="Why a night order loses money" src="https://github.com/user-attachments/assets/cc8cd4c4-97ae-40e0-b8fd-fdb13cdc4e62" />
  <br>
  <em><b>Figure 1.</b> Why a night order loses money</em>
</p>
<br>

**The loss is concentrated in two cities.** Gurugram and Hyderabad sell less than half the volume needed to break even.

<p align="center">
  <img width="100%" alt="Night order margin by city" src="https://github.com/user-attachments/assets/164a6a91-ffb0-4f3d-8906-093b3835cc45" />
  <br>
  <em><b>Figure 2.</b> Night order margin by city</em>
</p>
<br>

**Free delivery did not build a proven habit.** The weekly lift fell from 36.6% to zero.

<p align="center">
  <img width="100%" alt="Weekly lift in night orders from free delivery" src="https://github.com/user-attachments/assets/7b40a911-8213-4d0a-a1e8-9ec09a4bd63d" />
  <br>
  <em><b>Figure 3.</b> Weekly lift in night orders from free delivery</em>
</p>
<br>

## Dashboard

Interactive filters cover city, day or night, experiment group and week, with a store drill-down and a 4-week forecast of **14,280 night orders** (backtest error 5.5%). Views below cover weeks 9–16; large card figures show the free delivery group.

<p align="center">
  <img width="100%" alt="Day and night: 4.1% more orders but 3.5% less margin with free delivery" src="https://github.com/user-attachments/assets/557c09f5-d7b5-4a4f-98bd-ab0534d87eaa" />
  <br>
  <em><b>Figure 4.</b> Day and night: 4.1% more orders but 3.5% less margin with free delivery</em>
</p>
<br>

<p align="center">
  <img width="100%" alt="Night: margin per order of −₹32.9 with free delivery against −₹8.3 for control" src="https://github.com/user-attachments/assets/4458c1b3-9b9e-4fde-8cb9-ab60f50b0ba2" />
  <br>
  <em><b>Figure 5.</b> Night: margin per order of −₹32.9 with free delivery against −₹8.3 for control</em>
</p>
<br>

<p align="center">
  <img width="100%" alt="Day: similar margin per order, ₹97.4 against ₹96.9" src="https://github.com/user-attachments/assets/a2ac95e6-46d8-4d29-8fa7-60a32a569096" />
  <br>
  <em><b>Figure 6.</b> Day: similar margin per order, ₹97.4 against ₹96.9</em>
</p>
<br>

## Detailed analysis

<details>
<summary><b>Break-even by city</b></summary>

| City | Margin per night order | Orders per store per night | Needed to break even | Estimated margin with fee restored |
|---|---|---|---|---|
| Bengaluru | −₹1.77 | 45 | 47 | ₹8 |
| Mumbai | −₹9.41 | 40 | 48 | −₹1 |
| Gurugram | −₹50.65 | 23 | 48 | −₹46 |
| Hyderabad | −₹52.14 | 23 | 46 | −₹43 |

</details>

<details>
<summary><b>Experiment results</b></summary>

21,098 users were assigned to free delivery and 20,902 to control. The split is consistent with random assignment (chi-square 0.915).

| Per assigned user, since launch | Free | Control | Difference (95% interval) |
|---|---|---|---|
| Night orders | 0.7467 | 0.6501 | +0.097 (0.067 to 0.126) |
| All orders | 4.2006 | 4.0714 | +0.129 (0.064 to 0.195) |
| Night margin before store cost | ₹27.82 | ₹40.30 | −₹12.48 (−14.16 to −10.80) |
| All-hours margin before store cost | ₹364.37 | ₹371.84 | −₹7.47 (−13.77 to −1.16) |

Weekly lift in night orders since launch: 36.6%, 27.2%, 12.0%, 14.4%, 10.2%, 12.5%, 7.5%, 0.0%.

</details>

<details>
<summary><b>Answers to the 12 business questions</b></summary>

The queries are in [queries.sql](queries.sql). "Since launch" means on or after 28 September 2026.

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning | 316,981 |
| 2 | Net GMV by city | Bengaluru ₹3,21,23,772; Mumbai ₹2,91,64,027; Gurugram ₹1,70,17,373; Hyderabad ₹1,68,15,853 |
| 3 | Night share of orders | 16.89% |
| 4 | Average order value | Night ₹475.08; day ₹575.30 |
| 5 | On-time rate | Night 80.31%; day 66.58% |
| 6 | Margin per order | Night −₹21.52; day ₹97.17 |
| 7 | Worst city per night order | Hyderabad, −₹52.14 |
| 8 | Night repeat rate | 85.72% |
| 9 | Refund rate | Night 2.72%; day 1.81% |
| 10 | Duplicate rows removed | 3,702 |
| 11 | Raw rows stamped in UTC | 102,224 |
| 12 | Night orders per assigned user | Free 0.7467; control 0.6501; lift 14.85% |

</details>

<details>
<summary><b>Data cleaning</b></summary>

| Step | Rows |
|---|---|
| Raw rows | 340,249 |
| City spellings fixed | 102,359 |
| UTC timestamps converted to IST | 102,224 |
| Duplicate rows removed | 3,702 |
| Test rows removed | 900 |
| Refund rows netted against their orders | 10,005 |
| Cancelled rows removed | 8,661 |
| Clean delivered orders | 316,981 |

Checks passed: no unknown cities, no conflicting duplicates and no unmatched refunds.

</details>

<details>
<summary><b>Margin calculation</b></summary>

1. Margin before store cost = 22% × (GMV − discount) + delivery fee − rider cost (rate for the hour) − ₹7 packaging
2. Store cost per night order (by city) = (night stores × ₹2,300 × 56 nights) ÷ night orders
3. Night order margin = margin before store cost − store cost per night order
4. Day order margin = margin before store cost

Store cost includes nights with no orders. Refunds are excluded from margin; including them gives about −₹34 for night and ₹87 for day orders.

</details>

## Project workflow

Raw data → `pipeline.py` → `queries.sql` (DuckDB) → `data/orders_clean.csv.gz` → `app.py` (dashboard) → decision

| File | Purpose |
|---|---|
| `app.py` | Streamlit dashboard |
| `pipeline.py` | Runs the SQL and saves the clean file |
| `queries.sql` | Cleaning, margin and the 12 answers |
| `data/` | Raw, cost and cleaned data |
| `requirements.txt` | Python packages |
| `.streamlit/config.toml` | Dashboard theme |
| `Report.pdf` | CFO memo and full analysis |

## Run locally

```
git clone https://github.com/ShekharArpita369/Zippto-night-owl-.git
cd Zippto-night-owl-
pip install -r requirements.txt
python pipeline.py
streamlit run app.py
```

## Tech stack

- **Languages:** Python, SQL
- **Database engine:** DuckDB
- **Data handling:** pandas, NumPy
- **Dashboard and charts:** Streamlit, Plotly
- **Statistics:** A/B test comparison, 95% confidence intervals, chi-square check of group sizes
- **Forecasting:** same-weekday average with a backtest

## Limitations

- Groups differed slightly before launch (86.8% against 85.8% had ordered).
- Eight weeks is too short to judge long-term habit.
- Lost customers and longer rider trips are not modelled.

---

## Author

**Arpita Shekhar**\
Data Analyst | B.Tech Computer Science Engineering\
[GitHub](https://github.com/ShekharArpita369) · [LinkedIn](https://www.linkedin.com/in/arpita-shekhar3/)
