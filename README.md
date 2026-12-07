# Sahulat Operations Intelligence

Premium Streamlit dashboard for the FemHack 2026 Sahulat data-cleaning project.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app loads only `bookings_cleaned.csv`, `customers_cleaned.csv`, and `payments_cleaned.csv` using paths relative to `app.py`.

## Data integrity note

The dashboard loads only the cleaned CSV exports and validates their required fields before rendering analysis. It never falls back to the messy files or creates unsupported statistics. Customer contact fields and payment amounts may remain missing; these are shown as data-quality items rather than imputed values.

Payment amounts remain missing when absent. Flagged records are described as records for review, not confirmed fraud.
