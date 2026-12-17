import os
import sys
import joblib
import pandas as pd
import numpy as np
import unicodedata


# Project paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_PATH = os.path.join(BASE_DIR, "data", "raw", "master_weather.csv")
MODEL_DIR = os.path.join(BASE_DIR, "models")


# Load dataset
df = pd.read_csv(DATA_PATH)
df["date"] = pd.to_datetime(df["date"])


# Load trained models
temperature_model = joblib.load(
    os.path.join(MODEL_DIR, "temperature_model.pkl")
)

humidity_model = joblib.load(
    os.path.join(MODEL_DIR, "humidity_model.pkl")
)

rainfall_model = joblib.load(
    os.path.join(MODEL_DIR, "rainfall_model.pkl")
)

snowfall_model = joblib.load(
    os.path.join(MODEL_DIR, "snowfall_model.pkl")
)

features = joblib.load(
    os.path.join(MODEL_DIR, "feature_cols.pkl")
)


# Normalize city names
def normalize_name(name):
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")
    return name.lower().strip()


# Generate 7-day forecast
def generate_forecast(city):

    # City name aliases
    city_aliases = {
        "bangalore": "bengaluru",
        "bombay": "mumbai",
        "madras": "chennai",
        "calcutta": "kolkata"
    }

    # Convert alternative names to dataset names
    search_city = city_aliases.get(
        normalize_name(city),
        normalize_name(city)
    )

    # Find city
    city_data = df[
        df["city"].apply(normalize_name) == search_city
    ].copy()

    if city_data.empty:
        print("City not found!")
        print("Available cities:", sorted(df["city"].unique()))
        return

    city_data = city_data.sort_values("date").reset_index(drop=True)

    # Keep historical records for recursive prediction
    history = city_data.copy()

    # Preserve typical daily temperature range
    temp_max_offset = (
        history["temperature_2m_max"].iloc[-1]
        - history["temperature_2m_mean"].iloc[-1]
    )

    temp_min_offset = (
        history["temperature_2m_min"].iloc[-1]
        - history["temperature_2m_mean"].iloc[-1]
    )

    forecast_results = []

    # Start from tomorrow
    start_date = pd.Timestamp.today().normalize()

    for day in range(1, 8):

        forecast_date = start_date + pd.Timedelta(days=day)

        # Get recent records
        last = history.iloc[-1]
        previous = history.iloc[-2]
        recent3 = history.tail(3)
        recent7 = history.tail(7)

        # Seasonal features
        day_of_year = forecast_date.day_of_year

        season_sin = np.sin(2 * np.pi * day_of_year / 365.25)
        season_cos = np.cos(2 * np.pi * day_of_year / 365.25)

        # Prepare model input
        input_data = pd.DataFrame([{

            "latitude": last["latitude"],
            "longitude": last["longitude"],

            "season_sin": season_sin,
            "season_cos": season_cos,

            "temp_lag1": last["temperature_2m_mean"],
            "temp_lag2": previous["temperature_2m_mean"],
            "temp_roll3": recent3["temperature_2m_mean"].mean(),
            "temp_roll7": recent7["temperature_2m_mean"].mean(),

            "humidity_lag1": last["relative_humidity_2m_mean"],
            "humidity_lag2": previous["relative_humidity_2m_mean"],
            "humidity_roll3": recent3["relative_humidity_2m_mean"].mean(),
            "humidity_roll7": recent7["relative_humidity_2m_mean"].mean(),

            "rain_lag1": last["rain_sum"],
            "rain_lag2": previous["rain_sum"],
            "rain_roll7": recent7["rain_sum"].sum(),

            "snow_lag1": last["snowfall_sum"],
            "snow_roll7": recent7["snowfall_sum"].sum(),

            "wind_lag1": last["windspeed_10m_max"],

            "temp_max_lag1": last["temperature_2m_max"],
            "temp_min_lag1": last["temperature_2m_min"]

        }])

        # Match training feature order
        input_data = input_data[features]

        # Predict all four variables
        temperature = temperature_model.predict(input_data)[0]
        humidity = humidity_model.predict(input_data)[0]
        rainfall = rainfall_model.predict(input_data)[0]
        snowfall = snowfall_model.predict(input_data)[0]

        # Apply basic physical limits
        humidity = np.clip(humidity, 0, 100)
        rainfall = max(0, rainfall)
        snowfall = max(0, snowfall)

        # Estimate maximum and minimum temperatures
        temp_max = temperature + temp_max_offset
        temp_min = temperature + temp_min_offset

        # Store result
        forecast_results.append({

            "date": forecast_date.strftime("%Y-%m-%d"),

            "temperature": round(temperature, 1),

            "humidity": round(humidity, 1),

            "rainfall": round(rainfall, 1),

            "snowfall": round(snowfall, 1),

            "windspeed": round(
                last["windspeed_10m_max"], 1
            )

        })

        # Add predictions to history for next day's prediction
        new_row = last.copy()

        new_row["date"] = forecast_date
        new_row["temperature_2m_mean"] = temperature
        new_row["temperature_2m_max"] = temp_max
        new_row["temperature_2m_min"] = temp_min
        new_row["relative_humidity_2m_mean"] = humidity
        new_row["rain_sum"] = rainfall
        new_row["snowfall_sum"] = snowfall

        history = pd.concat(
            [history, pd.DataFrame([new_row])],
            ignore_index=True
        )

    # Display forecast
    result = pd.DataFrame(forecast_results)

    print("\n7-DAY ML WEATHER FORECAST")
    print("City:", city)
    print("-" * 85)

    print(result.to_string(index=False))

    print("-" * 85)

    return result


# Run from terminal
if __name__ == "__main__":

    if len(sys.argv) < 2:
        print("Usage: python forecast.py <city>")
    else:
        city_name = " ".join(sys.argv[1:])
        generate_forecast(city_name)