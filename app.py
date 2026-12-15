import streamlit as st
import pandas as pd
import plotly.express as px

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


# =========================================================
# 1. PAGE CONFIGURATION
# =========================================================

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


# =========================================================
# 2. DATABASE CONNECTION
# =========================================================

@st.cache_resource
def get_engine():
    """Create and cache the PostgreSQL database engine."""

    config = st.secrets["database"]

    database_url = URL.create(
        drivername="postgresql+psycopg2",
        username=config["postgres.orwltvojxazeoeigrzrh"],
        password=config["iIjgYnqpI2RhDN09"],
        host=config["aws-1-eu-west-1.pooler.supabase.com"],
        port=int(config["5432"]),
        database=config["postgres"],
        query={"sslmode": "require"},
    )

    return create_engine(
        database_url,
        pool_pre_ping=True,
    )


# =========================================================
# 3. LOAD DATA FROM SUPABASE
# =========================================================

@st.cache_data(ttl=60)
def load_data():
    """Load cleaned earthquake records and summary data."""

    engine = get_engine()

    with engine.connect() as connection:
        df_clean = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_clean
                ORDER BY event_time DESC
            """),
            connection,
        )

        df_summary = pd.read_sql(
            text("""
                SELECT *
                FROM public.earthquakes_summary
                ORDER BY total_events DESC
            """),
            connection,
        )

    return df_clean, df_summary


# =========================================================
# 4. DATA REFRESH
# =========================================================

if st.button("🔄 Refresh Data from Supabase"):
    st.cache_data.clear()

df_clean, df_summary = load_data()


# =========================================================
# 5. SIDEBAR FILTERS
# =========================================================

st.sidebar.header("Filter Data")

min_magnitude = st.sidebar.slider(
    "Minimum Magnitude",
    min_value=0.0,
    max_value=8.0,
    value=2.0,
    step=0.5,
)

search_place = st.sidebar.text_input(
    "Search Location (e.g., Alaska, Japan)"
)


# Apply filters
filtered_data = df_clean[
    df_clean["magnitude"] >= min_magnitude
].copy()

if search_place:
    filtered_data = filtered_data[
        filtered_data["place"].str.contains(
            search_place,
            case=False,
            na=False,
            regex=False,
        )
    ]


# =========================================================
# 6. KPI METRICS
# =========================================================

st.subheader("Earthquake Statistics")

col1, col2, col3, col4 = st.columns(4)

total_events = len(filtered_data)

average_magnitude = (
    filtered_data["magnitude"].mean()
    if total_events > 0
    else 0
)

max_magnitude = (
    filtered_data["magnitude"].max()
    if total_events > 0
    else 0
)

tsunami_alerts = int(
    filtered_data["tsunami"].fillna(0).sum()
)

col1.metric(
    "Total Events",
    f"{total_events:,}",
)

col2.metric(
    "Average Magnitude",
    f"{average_magnitude:.2f}",
)

col3.metric(
    "Max Magnitude",
    f"{max_magnitude:.2f}",
)

col4.metric(
    "Tsunami Alerts",
    f"{tsunami_alerts:,}",
)


# =========================================================
# 7. VISUALIZATIONS
# =========================================================

col_left, col_right = st.columns([1, 1.3])


# Magnitude Category Chart
with col_left:
    st.subheader("Events by Magnitude Category")

    if not df_summary.empty:
        fig_bar = px.bar(
            df_summary,
            x="magnitude_category",
            y="total_events",
            color="magnitude_category",
            text="total_events",
            labels={
                "magnitude_category": "Magnitude Category",
                "total_events": "Total Events",
            },
        )

        fig_bar.update_layout(
            showlegend=False,
            xaxis_title="Magnitude Category",
            yaxis_title="Total Events",
        )

        st.plotly_chart(
            fig_bar,
            use_container_width=True,
        )
    else:
        st.info("No summary data available.")


# Earthquake Epicenter Map
with col_right:
    st.subheader("Earthquake Epicenter Map")

    if not filtered_data.empty:
        map_data = filtered_data.rename(
            columns={
                "latitude": "lat",
                "longitude": "lon",
            }
        )

        st.map(map_data)
    else:
        st.info("No earthquake locations found.")


# =========================================================
# 8. CLEANED EARTHQUAKE RECORDS
# =========================================================

st.subheader("Cleaned Earthquake Records")

st.dataframe(
    filtered_data,
    use_container_width=True,
    hide_index=True,
)
