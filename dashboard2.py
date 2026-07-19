import numpy as np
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
AMBER = "#f0883e"

# Shared chart chrome so every figure reads as one instrument panel.
CHART_FONT = dict(family="DM Mono, SF Mono, monospace", color=TEXT, size=12)
HOVER = dict(bgcolor=PANEL, bordercolor=GRID,
             font=dict(family="DM Mono, monospace", color=TEXT, size=12))


def style_axes(fig, xtitle=None, ytitle=None, xgrid=True, ygrid=True):
    """Apply consistent, low-contrast instrument-panel axes to a figure."""
    fig.update_xaxes(gridcolor=GRID, zeroline=False, color=MUTED,
                     title_text=xtitle, showgrid=xgrid,
                     linecolor=GRID, ticks="outside", tickcolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, color=MUTED,
                     title_text=ytitle, showgrid=ygrid,
                     linecolor=GRID, ticks="outside", tickcolor=GRID)
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=CHART_FONT, hoverlabel=HOVER, bargap=0.12,
        margin=dict(l=10, r=10, t=10, b=10),
    )
    return fig


st.markdown(f"""
<style>
    .stApp {{ background:
        radial-gradient(1200px 600px at 15% -10%, #12181f 0%, {BG} 55%); }}
    html, body, [class*="css"] {{ font-family: 'DM Mono','SF Mono',monospace; color: {TEXT}; }}
    h1, h2, h3 {{ font-family: 'DM Mono',monospace !important; letter-spacing: -0.5px; }}
    h3 {{ font-size: 15px !important; text-transform: uppercase; letter-spacing: 1.5px;
         color: {MUTED} !important; font-weight: 600; margin-bottom: 2px; }}
    [data-testid="stMetric"] {{
        background: linear-gradient(180deg, {PANEL} 0%, #12171d 100%);
        border: 1px solid {GRID}; border-radius: 10px; padding: 18px 20px;
        box-shadow: 0 1px 0 rgba(255,255,255,0.03) inset, 0 6px 16px rgba(0,0,0,0.25);
        transition: border-color .2s ease;
    }}
    [data-testid="stMetric"]:hover {{ border-color: {AMBER}; }}
    [data-testid="stMetricValue"] {{ font-size: 30px; }}
    [data-testid="stMetricLabel"] {{ color: {MUTED}; text-transform: uppercase; letter-spacing: 1px; font-size: 11px; }}
    .block-container {{ padding-top: 2.5rem; max-width: 1300px; }}
    hr {{ border-color: {GRID}; }}
    /* Chart panels: give every plot a framed instrument-card look */
    [data-testid="stPlotlyChart"] {{
        background: {PANEL}; border: 1px solid {GRID};
        border-radius: 10px; padding: 10px 8px 4px;
        box-shadow: 0 6px 16px rgba(0,0,0,0.25);
    }}
    section[data-testid="stSidebar"] {{ background: {PANEL}; border-right: 1px solid {GRID}; }}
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
c1.metric("Events", f"{len(df):,}")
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
    # Subtle outline + glow makes overlapping epicenters legible.
    fig_map.update_traces(marker=dict(
        opacity=0.85, line=dict(width=0.6, color="rgba(13,17,23,0.9)")))
    fig_map.update_geos(
        bgcolor="rgba(0,0,0,0)", showland=True, landcolor="#11161d",
        showocean=True, oceancolor="#0b0f14", showcountries=True,
        countrycolor=GRID, coastlinecolor="#2b323b", showframe=False,
        showlakes=False, resolution=110,
        lataxis_showgrid=True, lonaxis_showgrid=True,
        lataxis_gridcolor="#171d24", lonaxis_gridcolor="#171d24",
    )
    fig_map.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", height=460,
        margin=dict(l=0, r=0, t=0, b=0),
        coloraxis_colorbar=dict(
            title=dict(text="M", font=dict(color=MUTED)),
            tickfont=dict(color=MUTED), thickness=10, len=0.7,
            outlinewidth=0, ticks="outside",
        ),
        font=CHART_FONT, hoverlabel=HOVER,
    )
    st.plotly_chart(fig_map, use_container_width=True)
else:
    st.info("No events match the current filters.")

# ---- Histogram + region bar side by side ----
col_l, col_r = st.columns(2)

with col_l:
    st.markdown("### Magnitude distribution")
    if len(mags):
        # Bin manually so each bar can be colored by its magnitude, letting the
        # histogram itself carry the low→high scale (per-point color on
        # go.Histogram is unreliable since bars are aggregates).
        counts, edges = np.histogram(mags["magnitude"], bins=32)
        centers = (edges[:-1] + edges[1:]) / 2
        fig_hist = go.Figure(go.Bar(
            x=centers, y=counts, width=(edges[1] - edges[0]) * 0.92,
            marker=dict(
                color=centers, colorscale=SCALE, showscale=False,
                line=dict(color=BG, width=1),
            ),
            hovertemplate="M %{x:.1f}<br>%{y} events<extra></extra>",
        ))
        fig_hist.update_layout(height=320)
        style_axes(fig_hist, xtitle="Magnitude", ytitle="Count", xgrid=False)
        st.plotly_chart(fig_hist, use_container_width=True)
    else:
        st.info("No magnitudes to plot.")

with col_r:
    st.markdown("### Events by region")
    region_counts = df["region"].value_counts().head(10).sort_values()
    fig_region = go.Figure(go.Bar(
        x=region_counts.values, y=region_counts.index, orientation="h",
        marker=dict(
            color=region_counts.values, colorscale=SCALE, showscale=False,
            line=dict(color=BG, width=1),
        ),
        text=region_counts.values, textposition="auto",
        textfont=dict(color=BG, family="DM Mono, monospace"),
        hovertemplate="%{y}<br>%{x} events<extra></extra>",
    ))
    fig_region.update_layout(height=320)
    style_axes(fig_region, xtitle="Count", ygrid=False)
    st.plotly_chart(fig_region, use_container_width=True)

# ---- Events per hour ----
st.markdown("### Events per hour")
hourly = df.set_index("time").resample("1h").size().reset_index(name="count")
fig_hourly = go.Figure(go.Scatter(
    x=hourly["time"], y=hourly["count"], mode="lines",
    line=dict(color=AMBER, width=2.5, shape="spline", smoothing=0.6),
    fill="tozeroy", fillcolor="rgba(240,136,62,0.10)",
    hovertemplate="%{x|%b %d %H:%M}<br>%{y} events<extra></extra>",
))
# Faint marker layer for the actual sampled points.
fig_hourly.add_trace(go.Scatter(
    x=hourly["time"], y=hourly["count"], mode="markers",
    marker=dict(color="#f2cc60", size=5, line=dict(color=BG, width=1)),
    hoverinfo="skip", showlegend=False,
))
fig_hourly.update_layout(height=300, showlegend=False)
style_axes(fig_hourly, xtitle="Time (UTC)", ytitle="Count")
st.plotly_chart(fig_hourly, use_container_width=True)

# ---- Top 10 strongest ----
st.markdown("### Strongest events")
if len(mags):
    top10 = mags.nlargest(10, "magnitude").sort_values("magnitude")
    fig_top = go.Figure(go.Bar(
        x=top10["magnitude"], y=top10["place"], orientation="h",
        marker=dict(
            color=top10["magnitude"], colorscale=SCALE, showscale=False,
            line=dict(color=BG, width=1),
        ),
        text=top10["magnitude"].round(1), textposition="outside",
        textfont=dict(color=TEXT, family="DM Mono, monospace"),
        hovertemplate="%{y}<br>M %{x:.1f}<extra></extra>",
    ))
    fig_top.update_layout(height=380)
    style_axes(fig_top, xtitle="Magnitude", ygrid=False)
    # Headroom so outside labels aren't clipped.
    fig_top.update_xaxes(range=[0, top10["magnitude"].max() * 1.12])
    st.plotly_chart(fig_top, use_container_width=True)

# ---- Event log ----
st.markdown("### Event log")
st.dataframe(
    df[["time", "place", "magnitude", "depth", "felt", "tsunami"]],
    use_container_width=True, hide_index=True,
    column_config={
        "time": st.column_config.DatetimeColumn("Time (UTC)", format="MMM D, HH:mm"),
        "place": st.column_config.TextColumn("Location"),
        "magnitude": st.column_config.NumberColumn(
            "Magnitude", format="%.1f",
            help="Moment magnitude (logarithmic)",
        ),
        "depth": st.column_config.NumberColumn("Depth", format="%.0f km"),
        "felt": st.column_config.NumberColumn("Felt reports", format="%d"),
        "tsunami": st.column_config.CheckboxColumn("Tsunami"),
    },
)
