import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import create_engine

from config import DB_URL

st.set_page_config(page_title="Seismic Monitor", layout="wide", page_icon="📡")

# ---- Theme tokens (seismograph / instrument panel) ----
BG = "#0d1117"
PANEL = "#161b22"
GRID = "#21262d"
TEXT = "#c9d1d9"
MUTED = "#6e7681"
SCALE = ["#f2cc60", "#f0883e", "#db6d28", "#cf3e2e", "#8e1519"]  # low→high magnitude

st.markdown(f"""
<style>
    .stApp {{ background: {BG}; }}
    html, body, [class*="css"] {{ font-family: 'DM Mono','SF Mono',monospace; color: {TEXT}; }}
    h1, h2, h3 {{ font-family: 'DM Mono',monospace !important; letter-spacing: -0.5px; }}
    [data-testid="stMetric"] {{
        background: {PANEL}; border: 1px solid {GRID};
        border-radius: 6px; padding: 16px 18px;
    }}
    [data-testid="stMetricValue"] {{ font-size: 30px; }}
    [data-testid="stMetricLabel"] {{ color: {MUTED}; text-transform: uppercase; letter-spacing: 1px; font-size: 11px; }}
    .block-container {{ padding-top: 2.5rem; max-width: 1300px; }}
    hr {{ border-color: {GRID}; }}
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300)
def get_data():
    engine = create_engine(DB_URL)
    return pd.read_sql("SELECT * FROM earthquakes ORDER BY time DESC", engine)


raw = get_data()

# ---- Sidebar filters ----
def to_continent(lat, lon):
    if lat > 34 and -25 <= lon <= 45:
        return "Europe"
    if lat < 34 and -20 <= lon <= 55:
        return "Africa"
    if lon > 45 and lat > 0:
        return "Asia"
    if lon > 100 and lat <= 0:
        return "Oceania"
    if lon < -30 and lat > 12:
        return "North America"
    if lon < -30 and lat <= 12:
        return "South America"
    return "Other / Ocean"


raw = raw.assign(region=[to_continent(la, lo_) for la, lo_ in
                         zip(raw["latitude"], raw["longitude"])])

st.sidebar.markdown("## Filters")

mag_floor = float(raw["magnitude"].min())
mag_ceil = float(raw["magnitude"].max())
lo, hi = st.sidebar.slider("Magnitude range", mag_floor, mag_ceil,
                           (mag_floor, mag_ceil), step=0.1)

hours = st.sidebar.radio("Time window", [6, 12, 24, None],
                         format_func=lambda h: f"Last {h} hours" if h else "All time",
                         index=3)

regions = sorted(raw["region"].unique())
picked = st.sidebar.multiselect("Regions", regions, default=[])

# apply filters
if hours:
    cutoff = raw["time"].max() - pd.Timedelta(hours=hours)
    df = raw[raw["time"] >= cutoff]
else:
    df = raw
df = df[df["magnitude"].isna() | ((df["magnitude"] >= lo) & (df["magnitude"] <= hi))]
if picked:
    df = df[df["region"].isin(picked)]

st.sidebar.caption(f"{len(df)} events shown")

mags = df.dropna(subset=["magnitude"])

# ---- Header ----
st.markdown("# 📡 Seismic Monitor")
st.markdown(f"<span style='color:{MUTED}'>USGS global feed · magnitudes on a logarithmic scale · times in UTC</span>",
            unsafe_allow_html=True)

# ---- Tsunami alert strip (conditional) ----
tsunami_events = df[df["tsunami"] == 1]
if len(tsunami_events) > 0:
    places = ", ".join(tsunami_events["place"].head(3))
    st.warning(f"⚠ {len(tsunami_events)} event(s) triggered tsunami alerts — {places}")

st.markdown("<hr>", unsafe_allow_html=True)

# ---- Metrics ----
c1, c2, c3, c4 = st.columns(4)
c1.metric("Events", len(df))
c2.metric("Strongest", f"M {mags['magnitude'].max():.1f}" if len(mags) else "—")
felt_total = int(df["felt"].fillna(0).sum())
c3.metric("Felt by", f"{felt_total:,} people")
c4.metric("Latest (UTC)", df["time"].max().strftime("%H:%M") if len(df) else "—")

st.markdown("<br>", unsafe_allow_html=True)

# ---- Map ----
st.markdown("### Epicenters")
if len(mags):
    map_df = mags.copy()
    map_df["size"] = (map_df["magnitude"] - map_df["magnitude"].min() + 1) ** 2.2
    fig_map = px.scatter_geo(
        map_df, lat="latitude", lon="longitude",
        color="magnitude", size="size",
        color_continuous_scale=SCALE,
        hover_name="place",
        hover_data={"magnitude": ":.1f", "depth": ":.0f", "size": False,
                    "latitude": False, "longitude": False},
        projection="natural earth",
    )
    fig_map.update_geos(
        bgcolor=BG, showland=True, landcolor=PANEL,
        showocean=True, oceancolor=BG, showcountries=True,
        countrycolor=GRID, coastlinecolor=GRID, showframe=False,
    )
    fig_map.update_layout(
        paper_bgcolor=BG, height=460, margin=dict(l=0, r=0, t=0, b=0),
        coloraxis_colorbar=dict(title=dict(text="M", font=dict(color=MUTED)),
                                tickfont=dict(color=MUTED)),
        font=dict(color=TEXT),
    )
    st.plotly_chart(fig_map, use_container_width=True)
else:
    st.info("No events match the current filters.")

# ---- Histogram + region bar side by side ----
col_l, col_r = st.columns(2)

with col_l:
    st.markdown("### Magnitude distribution")
    fig_hist = go.Figure(go.Histogram(
        x=mags["magnitude"], nbinsx=32, marker_color="#db6d28",
        marker_line_color=BG, marker_line_width=1,
    ))
    fig_hist.update_layout(
        paper_bgcolor=BG, plot_bgcolor=PANEL, height=320,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(gridcolor=GRID, title="Magnitude", color=MUTED),
        yaxis=dict(gridcolor=GRID, title="Count", color=MUTED),
        font=dict(color=TEXT),
    )
    st.plotly_chart(fig_hist, use_container_width=True)

with col_r:
    st.markdown("### Events by region")
    region_counts = df["region"].value_counts().head(10).sort_values()
    fig_region = go.Figure(go.Bar(
        x=region_counts.values, y=region_counts.index, orientation="h",
        marker_color="#f0883e", marker_line_color=BG, marker_line_width=1,
    ))
    fig_region.update_layout(
        paper_bgcolor=BG, plot_bgcolor=PANEL, height=320,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(gridcolor=GRID, title="Count", color=MUTED),
        yaxis=dict(color=MUTED), font=dict(color=TEXT),
    )
    st.plotly_chart(fig_region, use_container_width=True)

# ---- Events per hour ----
st.markdown("### Events per hour")
hourly = df.set_index("time").resample("1h").size().reset_index(name="count")
fig_hourly = go.Figure(go.Scatter(
    x=hourly["time"], y=hourly["count"], mode="lines+markers",
    line=dict(color="#f0883e", width=2), marker=dict(color="#f2cc60", size=5),
    fill="tozeroy", fillcolor="rgba(219,109,40,0.12)",
))
fig_hourly.update_layout(
    paper_bgcolor=BG, plot_bgcolor=PANEL, height=300,
    margin=dict(l=10, r=10, t=10, b=10),
    xaxis=dict(gridcolor=GRID, title="Time (UTC)", color=MUTED),
    yaxis=dict(gridcolor=GRID, title="Count", color=MUTED),
    font=dict(color=TEXT),
)
st.plotly_chart(fig_hourly, use_container_width=True)

# ---- Top 10 strongest ----
st.markdown("### Strongest events")
if len(mags):
    top10 = mags.nlargest(10, "magnitude").sort_values("magnitude")
    fig_top = go.Figure(go.Bar(
        x=top10["magnitude"], y=top10["place"], orientation="h",
        marker_color="#cf3e2e", marker_line_color=BG, marker_line_width=1,
        text=top10["magnitude"].round(1), textposition="outside",
    ))
    fig_top.update_layout(
        paper_bgcolor=BG, plot_bgcolor=PANEL, height=380,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(gridcolor=GRID, title="Magnitude", color=MUTED),
        yaxis=dict(color=MUTED), font=dict(color=TEXT),
    )
    st.plotly_chart(fig_top, use_container_width=True)

# ---- Event log ----
st.markdown("### Event log")
st.dataframe(
    df[["time", "place", "magnitude", "depth", "felt", "tsunami"]],
    use_container_width=True, hide_index=True,
)