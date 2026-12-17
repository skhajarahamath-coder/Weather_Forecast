import os
import pandas as pd
import numpy as np
import joblib

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


# Project paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_PATH = os.path.join(BASE_DIR, "data", "raw", "master_weather.csv")
MODEL_DIR = os.path.join(BASE_DIR, "models")

os.makedirs(MODEL_DIR, exist_ok=True)


# Load dataset
df = pd.read_csv(DATA_PATH)

df["date"] = pd.to_datetime(df["date"])

df = df.sort_values(["city", "date"]).reset_index(drop=True)


# Correct incorrect coordinates
coordinates = {
    "Manali": (32.2432, 77.1892),
    "Hubli": (15.3647, 75.1240)
}

for city, (lat, lon) in coordinates.items():

    df.loc[df["city"] == city, "latitude"] = lat
    df.loc[df["city"] == city, "longitude"] = lon


# Feature engineering
city_data = []

for city, group in df.groupby("city"):

    group = group.copy()

    # Temperature features
    group["temp_lag1"] = group["temperature_2m_mean"].shift(1)
    group["temp_lag2"] = group["temperature_2m_mean"].shift(2)

    group["temp_roll3"] = (
        group["temperature_2m_mean"].shift(1).rolling(3).mean()
    )

    group["temp_roll7"] = (
        group["temperature_2m_mean"].shift(1).rolling(7).mean()
    )

    # Humidity features
    group["humidity_lag1"] = group["relative_humidity_2m_mean"].shift(1)
    group["humidity_lag2"] = group["relative_humidity_2m_mean"].shift(2)

    group["humidity_roll3"] = (
        group["relative_humidity_2m_mean"].shift(1).rolling(3).mean()
    )

    group["humidity_roll7"] = (
        group["relative_humidity_2m_mean"].shift(1).rolling(7).mean()
    )

    # Rainfall features
    group["rain_lag1"] = group["rain_sum"].shift(1)
    group["rain_lag2"] = group["rain_sum"].shift(2)

    group["rain_roll7"] = (
        group["rain_sum"].shift(1).rolling(7).sum()
    )

    # Snowfall features
    group["snow_lag1"] = group["snowfall_sum"].shift(1)

    group["snow_roll7"] = (
        group["snowfall_sum"].shift(1).rolling(7).sum()
    )

    # Wind features
    group["wind_lag1"] = group["windspeed_10m_max"].shift(1)

    # Temperature maximum and minimum
    group["temp_max_lag1"] = group["temperature_2m_max"].shift(1)
    group["temp_min_lag1"] = group["temperature_2m_min"].shift(1)

    # Seasonal features
    day = group["date"].dt.dayofyear

    group["season_sin"] = np.sin(2 * np.pi * day / 365.25)
    group["season_cos"] = np.cos(2 * np.pi * day / 365.25)

    city_data.append(group)


df = pd.concat(city_data, ignore_index=True)


# Input features
features = [
    "latitude",
    "longitude",
    "season_sin",
    "season_cos",

    "temp_lag1",
    "temp_lag2",
    "temp_roll3",
    "temp_roll7",

    "humidity_lag1",
    "humidity_lag2",
    "humidity_roll3",
    "humidity_roll7",

    "rain_lag1",
    "rain_lag2",
    "rain_roll7",

    "snow_lag1",
    "snow_roll7",

    "wind_lag1",
    "temp_max_lag1",
    "temp_min_lag1"
]


# Remove rows without enough historical data
df = df.dropna(subset=features).copy()


# Chronological train-test split
dates = sorted(df["date"].unique())

split_index = int(len(dates) * 0.8)
split_date = dates[split_index]

train = df[df["date"] < split_date]
test = df[df["date"] >= split_date]

X_train = train[features]
X_test = test[features]


# Target variables
targets = {
    "temperature": "temperature_2m_mean",
    "humidity": "relative_humidity_2m_mean",
    "rainfall": "rain_sum",
    "snowfall": "snowfall_sum"
}


# Train four models
for name, target in targets.items():

    print(f"\nTraining {name} model...")

    model = RandomForestRegressor(
        n_estimators=250,
        max_depth=20,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1
    )

    model.fit(X_train, train[target])

    predictions = model.predict(X_test)

    mae = mean_absolute_error(test[target], predictions)
    rmse = np.sqrt(mean_squared_error(test[target], predictions))

    print("MAE:", round(mae, 3))
    print("RMSE:", round(rmse, 3))

    model_path = os.path.join(MODEL_DIR, f"{name}_model.pkl")

    joblib.dump(model, model_path)

    print("Saved:", model_path)


# Save feature names
joblib.dump(
    features,
    os.path.join(MODEL_DIR, "feature_cols.pkl")
)

print("\nAll four models trained successfully!")
print("Training records:", len(train))
print("Testing records:", len(test))
print("Training cutoff:", split_date)