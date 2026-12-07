import pandas as pd

data = [
    {
        "sl_no": 1,
        "zone": "Secunderabad",
        "police_station": "Domalguda",
        "road_no": "NH-44",
        "location_name": "Children Park, Tankbund",
        "location_limits": "Alluri Seetharamaju Statue to Komaram Bheem Statue",
        "start_km": 3.8,
        "end_km": 3.3,
        "accidents_2023": 5,
        "accidents_2024": 1,
        "accidents_2025": 2,
        "total_accidents": 8,
        "fatalities_2023": 3,
        "fatalities_2024": 0,
        "fatalities_2025": 1,
        "total_fatalities": 4
    },

    {
        "sl_no": 2,
        "zone": "Secunderabad",
        "police_station": "Domalguda",
        "road_no": "NH-44",
        "location_name": "Old Love / Bade Miya Kabab, Upper Tankbund",
        "location_limits": "Yellama Temple to Maqboom Mohiuddin Statue",
        "start_km": 3.2,
        "end_km": 2.7,
        "accidents_2023": 1,
        "accidents_2024": 3,
        "accidents_2025": 2,
        "total_accidents": 6,
        "fatalities_2023": 1,
        "fatalities_2024": 3,
        "fatalities_2025": 2,
        "total_fatalities": 6
    }
]

df = pd.DataFrame(data)

df.to_csv(
    "data/processed/hyderabad_black_spots.csv",
    index=False
)

df.to_excel(
    "data/processed/hyderabad_black_spots.xlsx",
    index=False
)

print("Dataset created successfully!")
print(df)