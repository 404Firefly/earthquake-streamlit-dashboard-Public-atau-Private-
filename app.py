
import streamlit as st
import pandas as pd
import plotly.express as px

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide",
)

st.title("🌍 Global Earthquake Monitoring Dashboard")
st.caption(
    "Pipeline: USGS API → PySpark (Google Colab) "
    "→ Supabase PostgreSQL → Streamlit Cloud"
)


# ==========================================
# DATABASE CONNECTION
# ==========================================

@st.cache_resource
def get_engine():
    cfg = st.secrets["database"]

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["dbname"],
        query={"sslmode": "require"},
    )

    return create_engine(
        url,
        poolclass=NullPool,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 15},
    )


# ==========================================
# LOAD DATA
# ==========================================

@st.cache_data(ttl=60)
def load_data():
    engine = get_engine()

    with engine.connect() as conn:

        df_clean = pd.read_sql_query(
            text("""
                SELECT *
                FROM public.earthquakes_clean
                ORDER BY event_time DESC
            """),
            conn,
        )

        df_summary = pd.read_sql_query(
            text("""
                SELECT *
                FROM public.earthquakes_summary
                ORDER BY total_events DESC
            """),
            conn,
        )

    return df_clean, df_summary


# ==========================================
# REFRESH DATA
# ==========================================

if st.button("🔄 Refresh Data from Supabase"):
    load_data.clear()
    st.rerun()

try:
    df_clean, df_summary = load_data()

except Exception as e:
    st.error("Gagal mengambil data dari Supabase.")
    st.exception(e)
    st.stop()


# ==========================================
# FILTER DATA
# ==========================================

st.sidebar.header("Filter Data")

min_mag = st.sidebar.slider(
    "Minimum Magnitude",
    0.0,
    8.0,
    2.0,
    0.5,
)

search_place = st.sidebar.text_input(
    "Search Location (e.g., Alaska, Japan)"
)

filtered = df_clean[
    df_clean["magnitude"] >= min_mag
].copy()

if search_place:
    filtered = filtered[
        filtered["place"].str.contains(
            search_place,
            case=False,
            na=False,
        )
    ]


# ==========================================
# KPI METRICS
# ==========================================

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Events", len(filtered))

c2.metric(
    "Average Magnitude",
    f"{filtered['magnitude'].mean():.2f}"
    if len(filtered) else "0.00",
)

c3.metric(
    "Max Magnitude",
    f"{filtered['magnitude'].max():.2f}"
    if len(filtered) else "0.00",
)

c4.metric(
    "Tsunami Alerts",
    int(filtered["tsunami"].fillna(0).sum())
    if len(filtered) else 0,
)


# ==========================================
# CHART & MAP
# ==========================================

col_left, col_right = st.columns([1, 1.3])

with col_left:
    st.subheader("Events by Magnitude Category")

    fig_bar = px.bar(
        df_summary,
        x="magnitude_category",
        y="total_events",
        color="magnitude_category",
        text="total_events",
    )

    st.plotly_chart(
        fig_bar,
        use_container_width=True,
    )


with col_right:
    st.subheader("Earthquake Epicenter Map")

    if len(filtered) > 0:
        st.map(
            filtered.rename(
                columns={
                    "latitude": "lat",
                    "longitude": "lon",
                }
            )
        )
    else:
        st.info("No earthquake events match the selected filters.")


# ==========================================
# DATA TABLE
# ==========================================

st.subheader("Cleaned Earthquake Records")

st.dataframe(
    filtered,
    use_container_width=True,
)
