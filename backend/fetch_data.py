import requests
import pandas as pd
import os
import time

# Pull ~3 years of daily historical weather
START_DATE = "2022-01-01"
END_DATE = "2024-12-31"


# List of Indian cities
cities = [
    # Andhra Pradesh
    "Tirupati", "Vijayawada", "Visakhapatnam", "Nellore",
    "Kurnool", "Kadapa", "Anantapur", "Rajahmundry",

    # Tamil Nadu
    "Chennai", "Coimbatore", "Madurai", "Tiruchirappalli",
    "Salem", "Vellore", "Tirunelveli",

    # Telangana
    "Hyderabad", "Warangal", "Karimnagar", "Nizamabad",

    # Karnataka
    "Bengaluru", "Mysuru", "Mangaluru", "Hubli", "Belagavi",

    # Kerala
    "Kochi", "Thiruvananthapuram", "Kozhikode", "Thrissur",

    # Maharashtra
    "Mumbai", "Pune", "Nagpur", "Nashik", "Aurangabad",

    # Northern India
    "Delhi", "Srinagar", "Jammu", "Shimla", "Manali",
    "Leh", "Dehradun", "Chandigarh", "Amritsar",
    "Jaipur", "Lucknow", "Jodhpur", "Udaipur",

    # Eastern India
    "Kolkata", "Patna", "Ranchi", "Bhubaneswar",
    "Guwahati", "Shillong", "Gangtok",

    # Central and Western India
    "Bhopal", "Indore", "Ahmedabad", "Surat",
    "Vadodara", "Raipur"
]


def get_coordinates(city_name):

    url = "https://geocoding-api.open-meteo.com/v1/search"

    params = {
        "name": city_name,
        "count": 10,
        "countryCode": "IN"
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()

    data = response.json()

    if "results" not in data or len(data["results"]) == 0:
        raise ValueError(f"Couldn't find {city_name}")

    result = data["results"][0]

    return (
        result["latitude"],
        result["longitude"],
        result["name"],
        result.get("country", "")
    )


def fetch_weather_data(city_name):

    lat, lon, resolved_name, country = get_coordinates(city_name)

    print(f"Found: {resolved_name}, {country} ({lat}, {lon})")

    url = "https://archive-api.open-meteo.com/v1/archive"

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": START_DATE,
        "end_date": END_DATE,

        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "temperature_2m_mean",
            "rain_sum",
            "precipitation_sum",
            "windspeed_10m_max",
            "relative_humidity_2m_mean",
            "snowfall_sum"
        ],

        "timezone": "auto"
    }

    print("Fetching historical weather...")

    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()

    data = response.json()

    df = pd.DataFrame(data["daily"])

    df.rename(columns={"time": "date"}, inplace=True)

    # Add location information
    df["city"] = resolved_name
    df["latitude"] = lat
    df["longitude"] = lon

    # Save CSV
    script_dir = os.path.dirname(os.path.abspath(__file__))

    output_dir = os.path.join(
        script_dir, "..", "data", "raw"
    )

    os.makedirs(output_dir, exist_ok=True)

    safe_name = resolved_name.lower().replace(" ", "_")

    output_path = os.path.join(
        output_dir,
        f"{safe_name}_weather.csv"
    )

    df.to_csv(output_path, index=False)

    print(f"Saved {len(df)} rows to {output_path}")

if __name__ == "__main__":

    print("Starting weather data collection...\n")

    script_dir = os.path.dirname(os.path.abspath(__file__))
    raw_dir = os.path.join(script_dir, "..", "data", "raw")

    os.makedirs(raw_dir, exist_ok=True)

    # Download data for each city
    for i, city in enumerate(cities):

        safe_name = city.lower().replace(" ", "_")
        city_path = os.path.join(raw_dir, f"{safe_name}_weather.csv")

        print(f"\n[{i + 1}/{len(cities)}] Processing {city}")

        # Skip already downloaded cities
        if os.path.exists(city_path):
            print(f"Dataset already exists for {city}. Skipping.")
            continue

        # Retry up to 3 times
        for attempt in range(3):

            try:
                fetch_weather_data(city)
                break

            except Exception as e:
                print(f"Attempt {attempt + 1} failed: {e}")

                if attempt < 2:
                    wait_time = 10 * (attempt + 1)
                    print(f"Retrying after {wait_time} seconds...")
                    time.sleep(wait_time)
                else:
                    print(f"Skipping {city} after 3 failed attempts.")

        time.sleep(3)

    # Combine downloaded city datasets
    print("\nCombining datasets...")

    all_data = []

    for file in os.listdir(raw_dir):

        if file.endswith("_weather.csv"):

            path = os.path.join(raw_dir, file)

            try:
                df = pd.read_csv(path)

                if not df.empty:
                    all_data.append(df)
                    print(f"Included: {file} ({len(df)} rows)")

            except Exception as e:
                print(f"Could not read {file}: {e}")

    if all_data:

        master_df = pd.concat(all_data, ignore_index=True)

        master_path = os.path.join(raw_dir, "master_weather.csv")

        master_df.to_csv(master_path, index=False)

        # Verify saved file
        if os.path.exists(master_path):

            print("\nMaster dataset created successfully!")
            print("Saved location:", os.path.abspath(master_path))
            print("Total records:", len(master_df))
            print("Total cities:", master_df["city"].nunique())
            print("File size:", os.path.getsize(master_path), "bytes")

        else:
            print("ERROR: Master dataset was not saved!")

    else:
        print("No datasets available to combine.")

    print("\nData collection completed!")