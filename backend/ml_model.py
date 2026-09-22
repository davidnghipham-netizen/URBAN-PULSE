from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

MODEL_PATH = Path(__file__).resolve().parent.parent / "data" / "temperature_model.joblib"

FEATURES = ["latitude", "longitude", "humidity", "hour", "day_of_year"]

def train_model(rows):
    if len(rows) < 20:
        raise ValueError("Need at least 20 measurements to train the model.")

    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["hour"] = df["timestamp"].dt.hour + df["timestamp"].dt.minute / 60
    df["day_of_year"] = df["timestamp"].dt.dayofyear

    X = df[FEATURES]
    y = df["temperature"]

    split = max(int(len(df) * 0.8), 1)
    if split >= len(df):
        split = len(df) - 1

    X_train, X_test = X.iloc[:split], X.iloc[split:]
    y_train, y_test = y.iloc[:split], y.iloc[split:]

    model = RandomForestRegressor(
        n_estimators=150,
        random_state=42,
        min_samples_leaf=2
    )
    model.fit(X_train, y_train)

    pred = model.predict(X_test)
    metrics = {
        "mae": float(mean_absolute_error(y_test, pred)),
        "rmse": float(mean_squared_error(y_test, pred) ** 0.5),
        "r2": float(r2_score(y_test, pred)) if len(y_test) > 1 else None,
        "samples": len(df)
    }

    joblib.dump(model, MODEL_PATH)
    return metrics

def predict(latitude, longitude, humidity, hour, day_of_year):
    if not MODEL_PATH.exists():
        raise ValueError("Model has not been trained yet.")
    model = joblib.load(MODEL_PATH)
    X = pd.DataFrame([{
        "latitude": latitude,
        "longitude": longitude,
        "humidity": humidity,
        "hour": hour,
        "day_of_year": day_of_year
    }])
    return float(model.predict(X)[0])
