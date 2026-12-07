from pathlib import Path
import html

import pandas as pd
import plotly.express as px
import streamlit as st


st.set_page_config(page_title="Sahulat | Operations Intelligence", page_icon="◈", layout="wide", initial_sidebar_state="expanded")

ROOT = Path(__file__).resolve().parent
FILES = {"bookings": ROOT / "bookings_cleaned.csv", "customers": ROOT / "customers_cleaned.csv", "payments": ROOT / "payments_cleaned.csv"}
REQUIRED = {
    "bookings": {"booking_id", "customer_id", "area", "booked_at", "status"},
    "customers": {"customer_id", "area", "signup_date", "preferred_language"},
    "payments": {"payment_id", "booking_id", "method", "amount_pkr", "paid_at", "is_flagged_fraud"},
}

COLORS = {"bg": "#07111f", "panel": "#0e1c2d", "border": "#20344b", "text": "#e8f0f7", "muted": "#8fa4b8", "teal": "#2dd4bf", "cyan": "#53c7f2", "amber": "#f5b85b", "red": "#fb7185"}


def load_csv(key):
    path = FILES[key]
    if not path.exists():
        return pd.DataFrame(), f"Missing file: {path.name}"
    try:
        df = pd.read_csv(path)
    except Exception as exc:
        return pd.DataFrame(), f"Could not read {path.name}: {exc}"
    missing = REQUIRED[key] - set(df.columns)
    if missing:
        return df, f"{path.name} is missing required cleaned fields: {', '.join(sorted(missing))}"
    return df, ""


@st.cache_data
def load_data():
    data, errors = {}, {}
    for key in FILES:
        data[key], errors[key] = load_csv(key)
    return data, errors


def money(value):
    return "—" if pd.isna(value) else f"PKR {value:,.0f}"


def count_label(value):
    return f"{int(value):,}"


def prep_dates(df, column):
    out = df.copy()
    if column in out:
        out[column] = pd.to_datetime(out[column], errors="coerce")
        out["month"] = out[column].dt.to_period("M").astype(str)
    return out


def base_plot(fig, height=340):
    fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=COLORS["text"], family="Inter, sans-serif"), margin=dict(l=10, r=10, t=35, b=10), legend=dict(orientation="h", y=1.08, x=0), hoverlabel=dict(bgcolor=COLORS["panel"], font_color=COLORS["text"]), coloraxis_showscale=False)
    fig.update_xaxes(showgrid=False, linecolor=COLORS["border"])
    fig.update_yaxes(showgrid=True, gridcolor="#193047", zeroline=False)
    return fig


def insight(title, purpose, key, recommendation):
    st.markdown(f"<div class='insight'><div class='insight-title'>{html.escape(title)}</div><div><b>Purpose</b> · {html.escape(purpose)}</div><div><b>Key insight</b> · {html.escape(key)}</div><div><b>Recommendation</b> · {html.escape(recommendation)}</div></div>", unsafe_allow_html=True)


def card(label, value, note=""):
    st.markdown(f"<div class='kpi'><div class='kpi-label'>{html.escape(label)}</div><div class='kpi-value'>{html.escape(str(value))}</div><div class='kpi-note'>{html.escape(note)}</div></div>", unsafe_allow_html=True)


def download(df, filename, label):
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=filename, mime="text/csv", use_container_width=True)


def filtered_controls(bookings, payments):
    st.sidebar.markdown("### Scope filters")
    areas = sorted(set(bookings.get("area", pd.Series(dtype=str)).dropna().astype(str)))
    selected_areas = st.sidebar.multiselect("Area", areas, default=areas, key="areas")
    statuses = sorted(set(bookings.get("status", pd.Series(dtype=str)).dropna().astype(str)))
    selected_statuses = st.sidebar.multiselect("Booking status", statuses, default=statuses, key="statuses")
    methods = sorted(set(payments.get("method", pd.Series(dtype=str)).dropna().astype(str)))
    selected_methods = st.sidebar.multiselect("Payment method", methods, default=methods, key="methods")
    b = bookings[bookings["area"].isin(selected_areas) & bookings["status"].isin(selected_statuses)].copy() if not bookings.empty else bookings
    p = payments[payments["method"].isin(selected_methods)].copy() if not payments.empty else payments
    all_dates = []
    for df, col in [(b, "booked_at"), (p, "paid_at")]:
        if col in df:
            all_dates.extend(pd.to_datetime(df[col], errors="coerce").dropna().dt.date.tolist())
    date_range = None
    if all_dates:
        lo, hi = min(all_dates), max(all_dates)
        date_range = st.sidebar.date_input("Date range", (lo, hi), min_value=lo, max_value=hi)
        if isinstance(date_range, tuple) and len(date_range) == 2:
            bdates = pd.to_datetime(b["booked_at"], errors="coerce").dt.date
            pdates = pd.to_datetime(p["paid_at"], errors="coerce").dt.date
            b = b[bdates.between(date_range[0], date_range[1])]
            p = p[pdates.between(date_range[0], date_range[1])]
    if st.sidebar.button("Reset filters", use_container_width=True):
        for key in ["areas", "statuses", "methods"]:
            st.session_state.pop(key, None)
        st.rerun()
    return b, p


def header(eyebrow, title, description):
    st.markdown(f"<div class='eyebrow'>{html.escape(eyebrow)}</div><h1>{html.escape(title)}</h1><p class='lead'>{html.escape(description)}</p>", unsafe_allow_html=True)


def overview(b, p, errors):
    header("SAHULAT · FEMHACK 2026", "Operations intelligence, grounded in clean data", "A focused view of service demand, customer reach and payment health for Sahulat’s Karachi marketplace.")
    if errors["customers"]:
        st.warning("Customer analytics are paused: customers_cleaned.csv does not contain customer fields. No messy data is used as a substitute. Replace that cleaned export with the correct customer schema to activate the section.")
    cols = st.columns(4)
    total_amount = pd.to_numeric(p.get("amount_pkr", pd.Series(dtype=float)), errors="coerce").sum(min_count=1)
    metrics = [("Bookings", count_label(len(b)), "filtered service requests"), ("Customers represented", count_label(b["customer_id"].nunique()) if "customer_id" in b else "—", "unique IDs in bookings"), ("Payments", count_label(len(p)), "filtered transactions"), ("Recorded payment value", money(total_amount), "missing amounts excluded")]
    for col, (label, value, note) in zip(cols, metrics):
        with col: card(label, value, note)
    st.markdown("### Executive readout")
    c1, c2, c3 = st.columns(3)
    top_area = b["area"].value_counts().idxmax() if len(b) and "area" in b else "—"
    top_status = b["status"].value_counts().idxmax() if len(b) and "status" in b else "—"
    flagged = int(pd.to_numeric(p.get("is_flagged_fraud", pd.Series(dtype=float)), errors="coerce").fillna(0).sum())
    with c1: card("Highest-volume area", top_area, "by filtered bookings")
    with c2: card("Most common status", top_status, "by filtered bookings")
    with c3: card("Flagged records", count_label(flagged), "potentially suspicious; not confirmed fraud")
    st.markdown("### Data quality guardrails")
    st.markdown("<div class='quality'><span>✓</span><div><b>Analysis source</b><br>Only cleaned CSV files are loaded. Payment amounts are never imputed; the 30 missing values remain missing.</div></div>", unsafe_allow_html=True)
    if not b.empty:
        area = b["area"].value_counts().head(8).rename_axis("area").reset_index(name="bookings")
        fig = base_plot(px.bar(area, x="bookings", y="area", orientation="h", title="Where demand is concentrated", color_discrete_sequence=[COLORS["teal"]]), 330)
        st.plotly_chart(fig, use_container_width=True)
        insight("Demand footprint", "Identify where service capacity and outreach matter most.", f"{top_area} is the leading area with {len(b[b['area'] == top_area]):,} filtered bookings.", "Use area-level demand to plan provider coverage and targeted service campaigns.")


def bookings_page(b):
    header("01 · BOOKINGS", "Demand and service delivery", "Understand booking mix, geographic concentration and booking momentum.")
    if b.empty: st.info("No bookings match the current filters."); return
    completed = (b["status"].eq("Completed").sum() / len(b)) if "status" in b else float("nan")
    booking_metrics = [
        ("Bookings", count_label(len(b)), "filtered service requests"),
        ("Customers", count_label(b["customer_id"].nunique()) if "customer_id" in b else "—", "unique customers"),
        ("Completed rate", f"{completed:.1%}" if pd.notna(completed) else "—", "completed bookings"),
        ("Areas served", count_label(b["area"].nunique()) if "area" in b else "—", "distinct service areas"),
    ]
    cols = st.columns(4)
    for col, (label, value, note) in zip(cols, booking_metrics):
        with col: card(label, value, note)
    c1, c2 = st.columns(2)
    status = b["status"].value_counts().rename_axis("status").reset_index(name="bookings")
    with c1:
        st.plotly_chart(base_plot(px.pie(status, names="status", values="bookings", hole=.64, title="Booking status mix", color_discrete_sequence=[COLORS["teal"], COLORS["cyan"], COLORS["amber"], COLORS["red"], "#8b9db0"]), 350), use_container_width=True)
        lead = status.iloc[0]
        insight("Status mix", "See how much demand is completed versus still requiring attention.", f"{lead['status']} is the largest status with {int(lead['bookings']):,} bookings ({lead['bookings']/len(b):.1%}).", "Track pending, cancelled and no-show volumes as an operational queue for follow-up.")
    area = b["area"].value_counts().rename_axis("area").reset_index(name="bookings")
    with c2:
        st.plotly_chart(base_plot(px.bar(area, x="bookings", y="area", orientation="h", title="Bookings by service area", color_discrete_sequence=[COLORS["cyan"]]), 350), use_container_width=True)
        lead = area.iloc[0]
        insight("Area concentration", "Compare local demand to help allocate supply.", f"{lead['area']} leads with {int(lead['bookings']):,} bookings.", "Review provider availability and response times in the highest-volume areas first.")
    m = prep_dates(b, "booked_at").dropna(subset=["month"]).groupby("month").size().reset_index(name="bookings")
    st.plotly_chart(base_plot(px.line(m, x="month", y="bookings", markers=True, title="Monthly booking momentum", color_discrete_sequence=[COLORS["teal"]]), 350), use_container_width=True)
    insight("Booking momentum", "Reveal seasonality and changes in demand over time.", f"The visible period contains {len(m):,} months; the highest month is {m.loc[m['bookings'].idxmax(), 'month']} with {int(m['bookings'].max()):,} bookings.", "Use peaks for provider scheduling and compare future months against this baseline.")
    download(b, "sahulat_filtered_bookings.csv", "Download filtered bookings")


def customers_page(df, error):
    header("02 · CUSTOMERS", "Customer reach and preferences", "A dedicated view for who Sahulat serves and how customers prefer to engage.")
    if error or not REQUIRED["customers"].issubset(df.columns):
        st.error("Customer analysis is unavailable from the supplied cleaned data.")
        missing = sorted(REQUIRED["customers"] - set(df.columns))
        st.markdown(f"The cleaned customer export is missing: {', '.join(missing)}. Because this dashboard is restricted to cleaned files, the customer charts are withheld until the export is corrected.")
        return

    customers = df.copy()
    customers["signup_date"] = pd.to_datetime(customers["signup_date"], errors="coerce")
    customers["area_display"] = customers["area"].astype("string").str.strip().replace({
        "Dha": "DHA",
        "Fb Area": "FB Area",
        "Gulistan-E-Johar": "Gulistan-e-Johar",
        "Gulshan-E-Iqbal": "Gulshan-e-Iqbal",
        "Pechs": "PECHS",
    })
    customers["language_display"] = customers["preferred_language"].astype("string").str.strip()

    top_language = customers["language_display"].value_counts().idxmax() if not customers.empty else "—"
    customer_metrics = [
        ("Customers", count_label(len(customers)), "cleaned customer records"),
        ("Areas represented", count_label(customers["area_display"].nunique()), "customer locations"),
        ("Leading language", top_language, "most selected preference"),
        ("Missing emails", count_label(customers["email"].isna().sum()), "records needing contact cleanup"),
    ]
    cols = st.columns(4)
    for col, (label, value, note) in zip(cols, customer_metrics):
        with col: card(label, value, note)

    c1, c2 = st.columns(2)
    area = customers["area_display"].value_counts().rename_axis("area").reset_index(name="customers")
    with c1:
        st.plotly_chart(base_plot(px.bar(area, x="customers", y="area", orientation="h", title="Customers by service area", color_discrete_sequence=[COLORS["cyan"]]), 350), use_container_width=True)
        lead = area.iloc[0]
        insight("Customer footprint", "See where the customer base is concentrated for local service planning.", f"{lead['area']} has the largest customer base with {int(lead['customers']):,} customers.", "Prioritize provider coverage and customer outreach in the areas with the greatest reach.")

    language = customers["language_display"].value_counts().rename_axis("language").reset_index(name="customers")
    with c2:
        st.plotly_chart(base_plot(px.pie(language, names="language", values="customers", hole=.64, title="Preferred language mix", color_discrete_sequence=[COLORS["teal"], COLORS["cyan"], COLORS["amber"]]), 350), use_container_width=True)
        lead = language.iloc[0]
        insight("Language preferences", "Understand how to make customer communication easier to access.", f"{lead['language']} is the leading preference with {int(lead['customers']):,} customers ({lead['customers']/len(customers):.1%}).", "Keep customer messages available in the leading languages and use the mix to guide support coverage.")

    signup = customers.dropna(subset=["signup_date"]).assign(month=lambda x: x["signup_date"].dt.to_period("M").astype(str)).groupby("month").size().reset_index(name="signups")
    st.plotly_chart(base_plot(px.line(signup, x="month", y="signups", markers=True, title="Monthly customer signups", color_discrete_sequence=[COLORS["teal"]]), 350), use_container_width=True)
    if not signup.empty:
        peak = signup.loc[signup["signups"].idxmax()]
        insight("Customer growth", "Reveal when customer acquisition accelerated or slowed.", f"The strongest signup month was {peak['month']} with {int(peak['signups']):,} new customers.", "Use signup peaks to time onboarding support and evaluate which acquisition channels brought in the most customers.")
    else:
        st.info("No valid signup dates are available for the customer trend.")
    download(customers.drop(columns=["area_display", "language_display"]), "sahulat_customers.csv", "Download customer data")


def payments_page(p):
    header("03 · PAYMENTS", "Payment health and monitoring", "Track collection value, method mix and records that merit review.")
    if p.empty: st.info("No payments match the current filters."); return
    total_amount = pd.to_numeric(p.get("amount_pkr", pd.Series(dtype=float)), errors="coerce").sum(min_count=1)
    flagged_count = int(pd.to_numeric(p.get("is_flagged_fraud", pd.Series(dtype=float)), errors="coerce").fillna(0).eq(1).sum())
    payment_metrics = [
        ("Payments", count_label(len(p)), "filtered transactions"),
        ("Recorded value", money(total_amount), "missing amounts excluded"),
        ("Flagged records", count_label(flagged_count), "for review; not confirmed fraud"),
        ("Missing amounts", count_label(p["amount_pkr"].isna().sum()), "records needing reconciliation"),
    ]
    cols = st.columns(4)
    for col, (label, value, note) in zip(cols, payment_metrics):
        with col: card(label, value, note)
    c1, c2 = st.columns(2)
    methods = p["method"].value_counts().rename_axis("method").reset_index(name="payments")
    with c1:
        st.plotly_chart(base_plot(px.bar(methods, x="payments", y="method", orientation="h", title="Payment method distribution", color_discrete_sequence=[COLORS["cyan"]]), 350), use_container_width=True)
        lead = methods.iloc[0]
        insight("Method mix", "Understand how customers pay so reconciliation and payment experience can be prioritized.", f"{lead['method']} is the most used method with {int(lead['payments']):,} payments.", "Make the leading method reliable while monitoring lower-volume methods for reconciliation gaps.")
    pm = prep_dates(p, "paid_at").dropna(subset=["month"]).groupby("month").agg(payments=("payment_id", "count"), recorded_value=("amount_pkr", "sum")).reset_index()
    with c2:
        st.plotly_chart(base_plot(px.line(pm, x="month", y="recorded_value", markers=True, title="Monthly recorded payment value (PKR)", color_discrete_sequence=[COLORS["teal"]]), 350), use_container_width=True)
        insight("Payment momentum", "Monitor recorded value without disguising missing amounts.", f"The strongest recorded month is {pm.loc[pm['recorded_value'].idxmax(), 'month']} at {money(pm['recorded_value'].max())}.", "Reconcile peaks against booking volume and investigate unusual month-to-month movement.")
    flags = pd.to_numeric(p["is_flagged_fraud"], errors="coerce").fillna(0).astype(int).value_counts().rename_axis("flag").reset_index(name="records")
    flags["label"] = flags["flag"].map({0: "Not flagged", 1: "Flagged for review"}).fillna("Other")
    st.plotly_chart(base_plot(px.bar(flags, x="label", y="records", title="Payment monitoring signals", color="label", color_discrete_map={"Not flagged": COLORS["teal"], "Flagged for review": COLORS["amber"]}), 310), use_container_width=True)
    flagged = int((flags.loc[flags["flag"] == 1, "records"]).sum()) if (flags["flag"] == 1).any() else 0
    missing = int(p["amount_pkr"].isna().sum())
    insight("Review queue", "Surface records that may need investigation before payment reporting is finalized.", f"{flagged:,} records are flagged for review and {missing:,} payment amounts are missing; neither is treated as confirmed fraud or zero value.", "Route flagged records to a review workflow, and resolve missing amounts through source reconciliation rather than estimation.")
    download(p, "sahulat_filtered_payments.csv", "Download filtered payments")


def main():
    st.markdown("""<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
    :root{--bg:#07111f;--panel:#0e1c2d;--border:#20344b;--text:#e8f0f7;--muted:#8fa4b8;--teal:#2dd4bf}
    .stApp{background:radial-gradient(circle at 85% 0%,#102b3d 0,transparent 28%),var(--bg);color:var(--text);font-family:'DM Sans',sans-serif}.block-container{max-width:1440px;padding-top:2.5rem}h1,h2,h3{font-family:'Space Grotesk',sans-serif;color:var(--text)}h1{font-size:2.6rem;letter-spacing:-.06em;margin:.2rem 0 .4rem}h2{margin-top:2rem}.lead{color:var(--muted);font-size:1.05rem;max-width:760px}.eyebrow{color:var(--teal);font-size:.76rem;font-weight:700;letter-spacing:.16em}.kpi,.insight,.quality{background:linear-gradient(145deg,#102339,#0b1727);border:1px solid var(--border);border-radius:18px;padding:1.1rem 1.2rem}.kpi{min-height:112px}.kpi-label{color:var(--muted);font-size:.78rem;text-transform:uppercase;letter-spacing:.08em}.kpi-value{font-family:'Space Grotesk';font-size:1.75rem;font-weight:700;margin:.45rem 0}.kpi-note{color:var(--muted);font-size:.78rem}.insight{font-size:.86rem;line-height:1.6;margin:.2rem 0 1.3rem;color:#c4d4e1}.insight b{color:var(--text)}.insight-title{color:var(--teal);font-weight:700;margin-bottom:.35rem}.quality{display:flex;gap:1rem;align-items:flex-start;color:#c4d4e1}.quality span{color:var(--teal);font-size:1.3rem}.stSidebar{background:#091725}.stSidebar h3{font-size:.9rem}.stButton>button,.stDownloadButton>button{border:1px solid var(--border);background:#10283a;color:var(--text);border-radius:10px}.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--teal);color:var(--teal)}[data-testid='stMetric']{background:var(--panel)}
    </style>""", unsafe_allow_html=True)
    data, errors = load_data(); b, p = data["bookings"], data["payments"]
    st.sidebar.markdown("<div style='font-family:Space Grotesk;font-size:1.45rem;font-weight:700'>◈ SAHULAT</div><div style='color:#8fa4b8;font-size:.78rem;margin:.2rem 0 1.8rem'>OPERATIONS INTELLIGENCE</div>", unsafe_allow_html=True)
    page = st.sidebar.radio("Navigate", ["Overview", "Bookings analysis", "Customers analysis", "Payments analysis"], label_visibility="collapsed")
    st.sidebar.markdown("<div style='color:#8fa4b8;font-size:.75rem;margin-top:2rem'>FEMHACK 2026<br>Clean-data decision support</div>", unsafe_allow_html=True)
    fb, fp = filtered_controls(b, p)
    if page == "Overview": overview(fb, fp, errors)
    elif page == "Bookings analysis": bookings_page(fb)
    elif page == "Customers analysis": customers_page(data["customers"], errors["customers"])
    else: payments_page(fp)


if __name__ == "__main__":
    main()
