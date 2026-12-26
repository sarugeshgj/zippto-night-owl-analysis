# Zippto Night Owl | analysis package

## Contents

- `report.md`: full decision report and quality/economics/experiment findings.
- `memo.md`: one-page CFO memo.
- `answers.md`: all 12 business questions with query references.
- `queries.sql`: SQL answer queries against the cleaned analysis table.
- `analysis.py`: reproducible cleaning, calculation and experiment analysis.
- `dashboard/app.py`: Streamlit dashboard source.
- `docs/index.html`: live static dashboard with city, band, week and experiment filters plus order drill-down.
- `data/cleaned_delivered_orders.csv.gz`: cleaned row-level dataset for dashboard use.

## Re-run

The source ZIP is included in `data/source_dataset.zip`. Run from this folder:

```powershell
python analysis.py
```

Or run the dashboard from this folder:

```powershell
streamlit run dashboard/app.py
```

The analysis requires Python with pandas, numpy and scipy. The dashboard also uses Streamlit and Plotly. The report explains assumptions and the results file is `data/results.json`.

## Live dashboard

The static dashboard is published with GitHub Pages at https://sarugeshgj.github.io/zippto-night-owl-analysis/. The Streamlit source remains available at `dashboard/app.py`.


- eport.pdf: public-ready report document with the CFO memo included.

