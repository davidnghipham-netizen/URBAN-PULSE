import sqlite3

import pandas as pd
import streamlit as st


DB_PATH = "data/urban_pulse.db"


def load_data():
    conn = sqlite3.connect(DB_PATH)

    df = pd.read_sql_query(
        """
        SELECT
            id,
            device_id,
            timestamp,
            latitude,
            longitude,
            temperature,
            humidity
        FROM measurements
        ORDER BY timestamp DESC
        """,
        conn,
    )

    conn.close()

    return df


# -------------------------
# Page configuration
# -------------------------

st.set_page_config(
    page_title="Urban Pulse",
    page_icon="🌆",
    layout="wide",
)


# -------------------------
# Title
# -------------------------

st.title("Urban Pulse")

st.write(
    "Urban Environmental Intelligence Dashboard"
)


# -------------------------
# Load database
# -------------------------

df = load_data()


if df.empty:

    st.warning("No measurements found.")

    st.stop()


# -------------------------
# Statistics
# -------------------------

total_measurements = len(df)

average_temperature = df["temperature"].mean()

average_humidity = df["humidity"].mean()

minimum_temperature = df["temperature"].min()

maximum_temperature = df["temperature"].max()


# -------------------------
# Metrics
# -------------------------

col1, col2, col3, col4 = st.columns(4)


col1.metric(
    "Measurements",
    total_measurements,
)


col2.metric(
    "Average temperature",
    f"{average_temperature:.2f} °C",
)


col3.metric(
    "Average humidity",
    f"{average_humidity:.2f} %",
)


col4.metric(
    "Temperature range",
    f"{minimum_temperature:.1f}–{maximum_temperature:.1f} °C",
)


# -------------------------
# Temperature chart
# -------------------------

st.subheader("Temperature over time")


chart_data = df.copy()

chart_data["timestamp"] = pd.to_datetime(
    chart_data["timestamp"]
)

chart_data = chart_data.sort_values("timestamp")

chart_data = chart_data.set_index("timestamp")


st.line_chart(
    chart_data["temperature"]
)


# -------------------------
# Humidity chart
# -------------------------

st.subheader("Humidity over time")


st.line_chart(
    chart_data["humidity"]
)


# -------------------------
# Latest measurements
# -------------------------

st.subheader("Latest measurements")


display_columns = [
    "device_id",
    "timestamp",
    "latitude",
    "longitude",
    "temperature",
    "humidity",
]


st.dataframe(
    df[display_columns].head(20),
    width="stretch",
)