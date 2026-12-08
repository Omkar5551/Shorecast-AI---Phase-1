from unicodedata import category

from psycopg.types.json import Jsonb
import os
import requests
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
load_dotenv()
import math
import json

from google import genai
from fastapi import FastAPI, HTTPException
from database import get_connection
from pydantic import BaseModel, Field

app = FastAPI(title="ShoreCast AI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {
        "message": "ShoreCast AI backend is running!"
    }


@app.get("/db-check")
def check_database():
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT current_database(), current_user"
            ).fetchone()

        return {
            "status": "connected",
            "database": row[0],
            "user": row[1]
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed. Check your settings and backend terminal."
        )

@app.get("/beaches")
def get_beaches():
    try:
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT *
                FROM beaches
                ORDER BY beach_id
            """).fetchall()

            columns = [
                column.name
                for column in conn.execute("""
                    SELECT *
                    FROM beaches
                    LIMIT 0
                """).description
            ]

        return {
            "count": len(rows),
            "beaches": [
                dict(zip(columns, row))
                for row in rows
            ]
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve beaches from the database."
        )

@app.get("/places")
def get_places():
    try:
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    place_id,
                    name,
                    place_type,
                    beach_id,
                    city,
                    state,
                    estimated_price,
                    rating,
                    distance_from_beach_km
                FROM places
                WHERE is_active = TRUE
                ORDER BY place_id
            """).fetchall()

            columns = [
                column.name
                for column in conn.execute("""
                    SELECT
                        place_id,
                        name,
                        place_type,
                        beach_id,
                        city,
                        state,
                        estimated_price,
                        rating,
                        distance_from_beach_km
                    FROM places
                    LIMIT 0
                """).description
            ]

        return {
            "count": len(rows),
            "places": [
                dict(zip(columns, row))
                for row in rows
            ]
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve places from the database."
        )

@app.get("/beaches/{beach_id}/places")
def get_places_by_beach(beach_id: int):
    try:
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    place_id,
                    name,
                    place_type,
                    city,
                    state,
                    estimated_price,
                    rating,
                    distance_from_beach_km
                FROM places
                WHERE beach_id = %s
                  AND is_active = TRUE
                ORDER BY place_type, name
            """, (beach_id,)).fetchall()

            columns = [
                column.name
                for column in conn.execute("""
                    SELECT
                        place_id,
                        name,
                        place_type,
                        city,
                        state,
                        estimated_price,
                        rating,
                        distance_from_beach_km
                    FROM places
                    LIMIT 0
                """).description
            ]

        return {
            "beach_id": beach_id,
            "count": len(rows),
            "places": [
                dict(zip(columns, row))
                for row in rows
            ]
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve places for this beach."
        )



@app.get("/weather")
def get_weather(beach_id: int = 3):
    api_key = os.getenv("OPENWEATHER_API_KEY")

    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="OpenWeather API key is not configured."
        )

    try:
        # Get beach coordinates from PostgreSQL
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT name, latitude, longitude
                    FROM beaches
                    WHERE beach_id = %s
                    AND is_active = TRUE
                """, (beach_id,))

                beach = cur.fetchone()

        if not beach:
            raise HTTPException(
                status_code=404,
                detail="Beach not found."
            )

        beach_name, latitude, longitude = beach

        response = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "lat": float(latitude),
                "lon": float(longitude),
                "appid": api_key,
                "units": "metric"
            },
            timeout=15
        )

        response.raise_for_status()
        data = response.json()

        temperature = data["main"]["temp"]
        feels_like = data["main"]["feels_like"]
        humidity = data["main"]["humidity"]
        wind_speed = data.get("wind", {}).get("speed")
        condition = data["weather"][0]["description"]
        rainfall = data.get("rain", {}).get("1h", 0)

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO weather_observations (
                    beach_id,
                    observed_at,
                    temperature_c,
                    feels_like_c,
                    humidity_pct,
                    rainfall_mm,
                    wind_speed_mps,
                    condition_text,
                    source,
                    raw_payload,
                    fetched_at
                )
                VALUES (
                    %s,
                    to_timestamp(%s),
                    %s, %s, %s, %s, %s, %s, %s, %s, NOW()
                )
            """, (
                beach_id,
                data["dt"],
                temperature,
                feels_like,
                humidity,
                rainfall,
                wind_speed,
                condition,
                "OpenWeather",
                Jsonb(data)
            ))

        return {
            "status": "success",
            "message": "Weather fetched and saved to PostgreSQL.",
            "beach_id": beach_id,
            "beach_name": beach_name,
            "location": data.get("name"),
            "temperature_c": temperature,
            "feels_like_c": feels_like,
            "humidity_percent": humidity,
            "rainfall_mm": rainfall,
            "wind_speed_mps": wind_speed,
            "weather": condition
        }

    except HTTPException:
        raise

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Could not retrieve weather from OpenWeather."
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Weather was retrieved, but saving it to the database failed. Check the backend terminal."
        )


@app.get("/marine")
def get_marine_weather(beach_id: int = 3):
    try:
        # Get selected beach coordinates from PostgreSQL
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT name, latitude, longitude
                    FROM beaches
                    WHERE beach_id = %s
                    AND is_active = TRUE
                """, (beach_id,))

                beach = cur.fetchone()

        if not beach:
            raise HTTPException(
                status_code=404,
                detail="Beach not found."
            )

        beach_name, latitude, longitude = beach

        response = requests.get(
            "https://marine-api.open-meteo.com/v1/marine",
            params={
                "latitude": float(latitude),
                "longitude": float(longitude),
                "hourly": (
                    "wave_height,wave_period,"
                    "ocean_current_velocity"
                ),
                "forecast_days": 1,
                "timezone": "GMT"
            },
            timeout=20
        )

        response.raise_for_status()

        data = response.json()
        hourly = data.get("hourly", {})

        times = hourly.get("time", [])
        wave_heights = hourly.get("wave_height", [])
        wave_periods = hourly.get("wave_period", [])
        current_velocities = hourly.get(
            "ocean_current_velocity", []
        )

        saved_records = 0

        with get_connection() as conn:
            with conn.cursor() as cur:
                for i, forecast_time in enumerate(times):
                    wave_height = (
                        wave_heights[i]
                        if i < len(wave_heights)
                        else None
                    )

                    wave_period = (
                        wave_periods[i]
                        if i < len(wave_periods)
                        else None
                    )

                    current_kmh = (
                        current_velocities[i]
                        if i < len(current_velocities)
                        else None
                    )

                    current_mps = (
                        current_kmh / 3.6
                        if current_kmh is not None
                        else None
                    )

                    cur.execute("""
                        INSERT INTO ocean_observations (
                            beach_id,
                            observed_at,
                            wave_height_m,
                            current_speed_mps,
                            sea_condition,
                            source,
                            raw_payload,
                            fetched_at
                        )
                        VALUES (
                            %s,
                            %s::timestamp AT TIME ZONE 'GMT',
                            %s, %s, %s, %s, %s, NOW()
                        )
                        ON CONFLICT (beach_id, observed_at, source)
                        DO UPDATE SET
                            wave_height_m = EXCLUDED.wave_height_m,
                            current_speed_mps = EXCLUDED.current_speed_mps,
                            sea_condition = EXCLUDED.sea_condition,
                            raw_payload = EXCLUDED.raw_payload,
                            fetched_at = NOW()
                    """, (
                        beach_id,
                        forecast_time,
                        wave_height,
                        current_mps,
                        (
                            f"Wave period: {wave_period} seconds"
                            if wave_period is not None
                            else None
                        ),
                        "Open-Meteo Marine",
                        Jsonb({
                            "time": forecast_time,
                            "wave_height_m": wave_height,
                            "wave_period_s": wave_period,
                            "current_velocity_kmh": current_kmh,
                            "current_velocity_mps": current_mps
                        })
                    ))

                    saved_records += 1

        return {
            "status": "success",
            "beach_id": beach_id,
            "beach_name": beach_name,
            "records_saved": saved_records,
            "source": "Open-Meteo Marine",
            "message": "Marine forecast saved to PostgreSQL."
        }

    except HTTPException:
        raise

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to the marine API."
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not save marine data to the database."
        )


@app.get("/marine/latest")
def get_latest_marine_data(beach_id: int = 3):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        observed_at,
                        wave_height_m,
                        current_speed_mps,
                        sea_condition,
                        raw_payload
                    FROM ocean_observations
                    WHERE beach_id = %s
                    AND source = 'Open-Meteo Marine'
                    ORDER BY ABS(
                        EXTRACT(EPOCH FROM (observed_at - NOW()))
                    )
                    LIMIT 1
                """, (beach_id,))

                record = cur.fetchone()

                if not record:
                    raise HTTPException(
                        status_code=404,
                        detail="No marine data found for this beach."
                    )

                return {
                    "status": "success",
                    "beach_id": beach_id,
                    "observed_at": record[0],
                    "wave_height_m": record[1],
                    "current_speed_mps": record[2],
                    "sea_condition": record[3],
                    "wave_period_s": (
                        record[4].get("wave_period_s")
                        if record[4]
                        else None
                    )
                }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve marine data."
        )


@app.get("/places/import-osm")
def import_osm_places(beach_id: int = 3):

    with get_connection() as conn:
        beach = conn.execute("""
            SELECT name, latitude, longitude,
                   city_or_town, state
            FROM beaches
            WHERE beach_id = %s
            AND is_active = TRUE
        """, (beach_id,)).fetchone()

    if not beach:
        raise HTTPException(
            status_code=404,
            detail="Beach not found"
        )

    beach_name, latitude, longitude, city, state = beach

    if latitude is None or longitude is None:
        raise HTTPException(
            status_code=400,
            detail="Beach coordinates unavailable"
        )

    radius = 1000 if beach_id == 5 else 2000

    query = f"""
    [out:json][timeout:30];
    (
      node["tourism"="hotel"]["name"]
          (around:{radius},{latitude},{longitude});

      node["amenity"="restaurant"]["name"]
          (around:{radius},{latitude},{longitude});

      node["tourism"="attraction"]["name"]
          (around:{radius},{latitude},{longitude});
    );
    out body;
    """
  

    
    servers = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://overpass.osm.jp/api/interpreter"
    ]

    data = None
    errors = []

    for server in servers:
        try:
            response = requests.post(
                server,
                data={"data": query},
                headers={
                    "User-Agent": "ShoreCastAI/1.0",
                    "Accept": "application/json"
                },
                timeout=90
            )

            print("Server:", server)
            print("Status:", response.status_code)
            print("Response:", response.text[:300])

            response.raise_for_status()

            result = response.json()

            if "elements" not in result or result.get("remark"):
                raise ValueError("Incomplete Overpass response")

            data = result
            break

        except (requests.RequestException, ValueError) as e:
            errors.append(f"{server}: {str(e)}")
            print("Server failed:", e)

    if data is None:
        raise HTTPException(
            status_code=502,
            detail={
                "message": "Overpass servers failed",
                "errors": errors
            }
        )
  

    imported = 0
    skipped = 0

    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                for item in data.get("elements", []):
                    tags = item.get("tags", {})
                    name = tags.get("name")

                    if not name:
                        skipped += 1
                        continue

                    if item["type"] == "node":
                        lat = item.get("lat")
                        lon = item.get("lon")
                    else:
                        center = item.get("center", {})
                        lat = center.get("lat")
                        lon = center.get("lon")

                    if lat is None or lon is None:
                        skipped += 1
                        continue

                    if tags.get("tourism") == "hotel":
                        place_type = "hotel"
                    elif tags.get("amenity") == "restaurant":
                        place_type = "restaurant"
                    else:
                        place_type = "attraction"

                    address_parts = [
                        tags.get("addr:street"),
                        tags.get("addr:city"),
                    ]
                    address = ", ".join(
                        part for part in address_parts if part
                    ) or None

                    cur.execute(
                        """
                        INSERT INTO places (
                            name,
                            place_type,
                            beach_id,
                            address,
                            city,
                            state,
                            latitude,
                            longitude,
                            external_provider,
                            external_place_id,
                            is_active,
                            last_verified_at
                        )
                        VALUES (
                            %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, TRUE, NOW()
                        )
                        ON CONFLICT (beach_id, external_provider, external_place_id)
                        DO NOTHING
                        RETURNING place_id
                        """,
                        (
                            name,
                            place_type,
                            beach_id,
                            address,
                            tags.get("addr:city", city),
                            tags.get("addr:state", state),
                            lat,
                            lon,
                            "OpenStreetMap",
                            f'{item["type"]}/{item["id"]}',
                        )
                    )

                    if cur.fetchone():
                        imported += 1
                    else:
                        skipped += 1

        return {
            "status": "success",
            "source": "OpenStreetMap",
            "imported": imported,
            "skipped": skipped,
            "message": "OpenStreetMap import completed."
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not save imported places to PostgreSQL."
        )


from datetime import datetime, timezone

@app.post("/beaches/{beach_id}/suitability")
def assess_beach_suitability(beach_id: int):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:

                # Check whether the beach exists
                cur.execute(
                    "SELECT beach_id, name FROM beaches WHERE beach_id = %s",
                    (beach_id,)
                )
                beach = cur.fetchone()

                if not beach:
                    raise HTTPException(
                        status_code=404,
                        detail="Beach not found."
                    )

                # Get the latest weather record
                cur.execute(
                    """
                    SELECT
                        weather_id,
                        temperature_c,
                        rainfall_mm,
                        wind_speed_mps,
                        condition_text
                    FROM weather_observations
                    WHERE beach_id = %s
                    ORDER BY observed_at DESC, weather_id DESC
                    LIMIT 1
                    """,
                    (beach_id,)
                )
                weather = cur.fetchone()
                print("DEBUG BEACH ID:", beach_id)
                print("DEBUG WEATHER:", weather)
                # Get the latest marine record
                cur.execute(
                    """
                    SELECT ocean_id, wave_height_m, current_speed_mps
                    FROM ocean_observations
                    WHERE beach_id = %s
                    AND source = 'Open-Meteo Marine'
                    AND observed_at BETWEEN
                        NOW() - INTERVAL '1 hour'
                        AND NOW() + INTERVAL '1 hour'
                    ORDER BY ABS(
                        EXTRACT(EPOCH FROM (observed_at - NOW()))
                    )
                    LIMIT 1
                    """,
                    (beach_id,)
                )
                ocean = cur.fetchone()
                print("DEBUG OCEAN:", ocean)
                if not weather or not ocean:
                    raise HTTPException(
                        status_code=400,
                        detail="No weather or marine data available for this beach."
                    )
                if any(value is None for value in (
                    weather[1],
                    weather[2],
                    weather[3],
                    weather[4],
                    ocean[1],
                    ocean[2]
                )):
                    raise HTTPException(
                        status_code=400,
                        detail="Incomplete environmental data."
                    )
                # Start with a neutral score.
                # Missing measurements are not treated as safe.
                factors = {}
                score = 100.0
                available_factors = 0

                if weather:
                    weather_id, temperature, rainfall, wind_speed, condition = weather

                    if temperature is not None:
                        available_factors += 1
                        if temperature > 40 or temperature < 15:
                            score -= 20
                        elif temperature > 35 or temperature < 20:
                            score -= 10
                        factors["temperature_c"] = float(temperature)

                    if wind_speed is not None:
                        available_factors += 1
                        if wind_speed >= 17.2:
                            score -= 25
                        elif wind_speed >= 10.8:
                            score -= 15
                        elif wind_speed >= 6.7:
                            score -= 5
                        factors["wind_speed_mps"] = float(wind_speed)
                    if rainfall is not None:
                        available_factors += 1
                        if rainfall > 20:
                            score -= 25
                        elif rainfall > 5:
                            score -= 15
                        elif rainfall > 0:
                            score -= 5
                        factors["rainfall"] = float(rainfall)

                    if condition:
                        available_factors += 1
                        condition_text = condition.lower()
                        factors["weather_condition"] = condition

                        if any(word in condition_text for word in
                               ["thunderstorm", "tornado", "squall"]):
                            score -= 40
                        elif any(word in condition_text for word in
                                 ["heavy rain", "snow", "extreme"]):
                            score -= 25
                        elif "rain" in condition_text:
                            score -= 10

                if ocean:
                    ocean_id, wave_height, current_speed = ocean

                    if wave_height is not None:
                        available_factors += 1
                        factors["wave_height_m"] = float(wave_height)
                        if wave_height >= 2.5:
                            score -= 30
                        elif wave_height >= 1.5:
                            score -= 20
                        elif wave_height >= 1.0:
                            score -= 10

                    if current_speed is not None:
                        available_factors += 1
                        factors["current_speed_mps"] = float(current_speed)
                        if current_speed >= 1.0:
                            score -= 25
                        elif current_speed >= 0.7:
                            score -= 15
                        elif current_speed >= 0.4:
                            score -= 5

                score = max(0.0, min(100.0, score))

                if available_factors == 0:
                    category = "unknown"
                    explanation = "Weather and marine measurements are unavailable."
                else:
                    if score >= 80:
                        category = "excellent"
                    elif score >= 65:
                        category = "good"
                    elif score >= 45:
                        category = "moderate"
                    elif score >= 25:
                        category = "poor"
                    else:
                        category = "unsafe"

                    explanation = (
                        f"Preliminary suitability score: {score:.1f}/100. "
                        "This estimate uses available weather and marine measurements. "
                        "It is not an official beach safety assessment."
                    )

                # Mark previous assessments as not current
                cur.execute(
                    """
                    UPDATE suitability_assessments
                    SET is_current = FALSE
                    WHERE beach_id = %s AND is_current = TRUE
                    """,
                    (beach_id,)
                )

                # Save the new assessment
                cur.execute(
                    """
                    INSERT INTO suitability_assessments (
                        beach_id, weather_id, ocean_id,
                        assessed_at, score, category,
                        explanation, factors, algorithm_version,
                        is_current
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                    RETURNING assessment_id, assessed_at
                    """,
                    (
                        beach_id,
                        weather[0] if weather else None,
                        ocean[0] if ocean else None,
                        datetime.now(timezone.utc),
                        score,
                        category,
                        explanation,
                        Jsonb(factors),
                        "v1"
                    )
                )

                assessment_id, assessed_at = cur.fetchone()
                print("BEACH ID:", beach_id)
                print("BEACH NAME:", beach[1])
                print("ENVIRONMENTAL FACTORS:", factors)
                print("CALCULATED SCORE:", score)
                print("CATEGORY:", category)

        return {
            "status": "success",
            "beach_id": beach_id,
            "beach_name": beach[1],
            "assessment_id": assessment_id,
            "score": round(score, 1),
            "category": category,
            "explanation": explanation,
            "factors": factors,
            "assessed_at": assessed_at.isoformat()
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not assess beach suitability. Check the server logs."
        )

# ==============================
# COASTAL TRIP PLANNER
# ==============================

class TripRequest(BaseModel):
    starting_location: str = Field(min_length=2, max_length=100)
    budget: float = Field(gt=0)
    days: int = Field(ge=1, le=7)
    travellers: int = Field(ge=1, le=6)

def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return round(earth_radius * c, 2)

def generate_day_wise_itinerary(days, places):

    hotels = [
        place for place in places
        if place[3] == "hotel"
    ]

    restaurants = [
        place for place in places
        if place[3] == "restaurant"
    ]

    attractions = [
        place for place in places
        if place[3] == "attraction"
    ]

    morning_activities = [
        "Enjoy a peaceful beach walk",
        "Watch the sunrise by the sea",
        "Explore the beach coastline",
        "Enjoy beach photography",
        "Relax and enjoy the sea view",
        "Try morning beach activities",
        "Explore the local surroundings"
    ]

    evening_activities = [
        "Enjoy the beach sunset",
        "Relax by the seaside",
        "Enjoy the evening sea view",
        "Take a peaceful beach walk",
        "Explore the beach surroundings",
        "Enjoy beach photography at sunset",
        "Spend relaxing time near the sea"
    ]

    itinerary = []

    for day in range(1, days + 1):

        day_plan = {
            "day": day,
            "morning": None,
            "afternoon": None,
            "evening": None
        }

        if attractions:
            attraction = attractions[(day - 1) % len(attractions)]
            day_plan["morning"] = {
                "activity": "Visit nearby attraction",
                "place_name": attraction[2]
            }
        else:
            day_plan["morning"] = {
                "activity": morning_activities[(day - 1) % len(morning_activities)]
            }

        if restaurants:
            restaurant = restaurants[(day - 1) % len(restaurants)]
            day_plan["afternoon"] = {
                "activity": "Enjoy a meal",
                "place_name": restaurant[2]
            }
        else:
            day_plan["afternoon"] = {
                "activity": "Free time for lunch"
            }

        if attractions and len(attractions) > 1:
            attraction = attractions[day % len(attractions)]
            day_plan["evening"] = {
                "activity": "Explore another nearby attraction",
                "place_name": attraction[2]
            }
        else:
            day_plan["evening"] = {
                "activity": evening_activities[(day - 1) % len(evening_activities)]
            }

        itinerary.append(day_plan)

    return {
        "total_days": days,
        "recommended_hotel": hotels[0][2] if hotels else None,
        "daily_itinerary": itinerary
    }

def generate_ai_itinerary(
    days,
    places,
    selected_beach,
    budget,
    travellers,
    weather_data,
    marine_data
):
    try:
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("Gemini API key not configured.")

        client = genai.Client(api_key=api_key)

        # Prepare available places for Gemini
        available_places = []

        for place in places:
            available_places.append({
                "name": place[2],
                "type": place[3],
                "estimated_price": (
                    float(place[4])
                    if place[4] is not None else None
                ),
                "rating": (
                    float(place[5])
                    if place[5] is not None else None
                ),
                "distance_from_beach_km": (
                    float(place[6])
                    if place[6] is not None else None
                )
            })

        prompt = f"""
You are an intelligent coastal trip planning assistant.

Create a personalized {days}-day coastal trip itinerary.

TRIP DETAILS:
Beach: {selected_beach[1]}
Location: {selected_beach[2]}, {selected_beach[3]}
Travellers: {travellers}
Total Budget: INR {budget}

WEATHER INFORMATION:
{json.dumps(weather_data, default=str)}

MARINE CONDITIONS:
{json.dumps(marine_data, default=str)}

AVAILABLE HOTELS, RESTAURANTS AND ATTRACTIONS:
{json.dumps(available_places)}

INSTRUCTIONS:
1. Create a realistic day-wise itinerary.
2. Divide every day into morning, afternoon and evening.
3. Recommend only places from the AVAILABLE PLACES list.
4. Never invent hotel, restaurant or attraction names.
5. Use hotels only for accommodation and check-in/check-out.
6. Use restaurants only for meals.
7. Use attractions for sightseeing and activities.
8. Recommend beach walks only when weather permits.
9. Avoid swimming and water sports during unsafe marine conditions.
10. Consider the user's total budget and number of travellers.
11. Avoid repeating the same activity unnecessarily.
12. Include practical travel and relaxation time.
13. If no suitable place exists, describe a general activity
    and set place_name to null.
14. If weather or marine information is missing,
    mention that it is unavailable.
15. Return valid JSON only. Do not use Markdown.
REQUIRED JSON FORMAT:
{{
    "total_days": {days},
    "recommended_hotel": "Hotel name or null",
    "daily_itinerary": [
        {{
            "day": 1,
            "morning": {{
                "activity": "Activity description",
                "place_name": "Place name or null"
            }},
            "afternoon": {{
                "activity": "Activity description",
                "place_name": "Place name or null"
            }},
            "evening": {{
                "activity": "Activity description",
                "place_name": "Place name or null"
            }}
        }}
    ]
}}
"""

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        ai_text = response.text.strip()

        # Remove Markdown code fences if Gemini returns them
        if ai_text.startswith("```"):
            ai_text = ai_text.split("\n", 1)[1]
            ai_text = ai_text.rsplit("```", 1)[0].strip()

        itinerary = json.loads(ai_text)

        client.close()

        return itinerary

    except Exception as e:
        print("Gemini itinerary generation failed:", str(e))
        print("Using the existing itinerary generator.")

        return generate_day_wise_itinerary(days, places)


@app.post("/trip-planner")
def plan_coastal_trip(request: TripRequest):
    try:
        starting_locations = {
            "pune": (18.5204, 73.8567),
            "mumbai": (19.0760, 72.8777),
            "bengaluru": (12.9716, 77.5946),
            "bangalore": (12.9716, 77.5946),
            "chennai": (13.0827, 80.2707),
            "hyderabad": (17.3850, 78.4860),
            "delhi": (28.6139, 77.2090)
        }

        start_city = request.starting_location.strip().lower()

        if start_city not in starting_locations:
            raise HTTPException(
                status_code=400,
                detail="Starting city is not supported yet."
            )

        start_lat, start_lon = starting_locations[start_city]

        # Fetch database information
        with get_connection() as conn:
            with conn.cursor() as cur:

                # Fetch active beaches
                cur.execute("""
                    SELECT
                        beach_id,
                        name,
                        state,
                        district,
                        city_or_town,
                        description,
                        image_url,
                        latitude,
                        longitude
                    FROM beaches
                    WHERE is_active = TRUE
                """)

                beaches = cur.fetchall()

                if not beaches:
                    raise HTTPException(
                        status_code=404,
                        detail="No active beaches are available."
                    )

                # Fetch places
                cur.execute("""
                    SELECT
                        beach_id,
                        place_id,
                        name,
                        place_type,
                        estimated_price,
                        rating,
                        distance_from_beach_km,
                        address
                    FROM places
                    WHERE beach_id IN (
                        SELECT beach_id
                        FROM beaches
                        WHERE is_active = TRUE
                    )
                    AND is_active = TRUE
                    ORDER BY
                        CASE place_type
                            WHEN 'hotel' THEN 1
                            WHEN 'restaurant' THEN 2
                            WHEN 'attraction' THEN 3
                            ELSE 4
                        END,
                        rating DESC NULLS LAST
                """)

                places = cur.fetchall()

                # Fetch suitability assessments
                cur.execute("""
                    SELECT
                        beach_id,
                        score,
                        category,
                        explanation,
                        assessed_at
                    FROM suitability_assessments
                    WHERE is_current = TRUE
                    ORDER BY assessed_at DESC
                """)

                suitability_records = cur.fetchall()

            # Filter beaches with coordinates
            beaches_with_coordinates = [
                beach for beach in beaches
                if beach[7] is not None and beach[8] is not None
            ]

            if not beaches_with_coordinates:
                raise HTTPException(
                    status_code=404,
                    detail="No beaches with location coordinates found."
                )

            # Rank beaches using suitability score and distance
            ranked_beaches = []

            for beach in beaches_with_coordinates:

                beach_distance = calculate_distance(
                    start_lat,
                    start_lon,
                    beach[7],
                    beach[8]
                )

                beach_suitability = next(
                    (
                        record for record in suitability_records
                        if record[0] == beach[0]
                    ),
                    None
                )

                suitability_score = (
                    float(beach_suitability[1])
                    if beach_suitability
                    and beach_suitability[1] is not None
                    else -1
                )

                ranked_beaches.append({
                    "beach": beach,
                    "distance": beach_distance,
                    "suitability_score": suitability_score,
                    "suitability": beach_suitability
                })

            # Sort by suitability first, then distance
            ranked_beaches.sort(
                key=lambda item: (
                    item["distance"],
                    -item["suitability_score"]
                )
            )

            # Select top 3 beaches
            top_3_beaches = ranked_beaches[:3]

            # Select the first beach as the main destination
            selected_beach = top_3_beaches[0]["beach"]
            selected_beach_distance = top_3_beaches[0]["distance"]

            # Get selected beach suitability
            selected_suitability = top_3_beaches[0]["suitability"]
            
            # Fetch latest weather and marine data for selected beach
            with conn.cursor() as cur:

                # Latest weather observation
                cur.execute("""
                    SELECT
                        observed_at,
                        temperature_c,
                        feels_like_c,
                        humidity_pct,
                        rainfall_mm,
                        wind_speed_mps,
                        condition_text
                    FROM weather_observations
                    WHERE beach_id = %s
                    ORDER BY observed_at DESC
                    LIMIT 1
                """, (selected_beach[0],))

                weather_record = cur.fetchone()

                # Latest marine observation
                cur.execute("""
                    SELECT
                        observed_at,
                        wave_height_m,
                        current_speed_mps,
                        sea_condition,
                        raw_payload
                    FROM ocean_observations
                    WHERE beach_id = %s
                    AND source = 'Open-Meteo Marine'
                    ORDER BY ABS(
                        EXTRACT(EPOCH FROM (observed_at - NOW()))
                    )
                    LIMIT 1
                """, (selected_beach[0],))

                marine_record = cur.fetchone()

            # Prepare weather response
            weather_data = None

            if weather_record:
                weather_data = {
                    "observed_at": weather_record[0].isoformat(),
                    "temperature_c": weather_record[1],
                    "feels_like_c": weather_record[2],
                    "humidity_percent": weather_record[3],
                    "rainfall_mm": weather_record[4],
                    "wind_speed_mps": weather_record[5],
                    "condition": weather_record[6]
                }

            # Prepare marine response
            marine_data = None

            if marine_record:
                marine_data = {
                    "observed_at": marine_record[0].isoformat(),
                    "wave_height_m": marine_record[1],
                    "current_speed_mps": marine_record[2],
                    "sea_condition": marine_record[3],
                    "wave_period_s": (
                        marine_record[4].get("wave_period_s")
                        if marine_record[4]
                        else None
                    )
                }


            # Fetch places for selected beach
            selected_places = [
                place for place in places
                if place[0] == selected_beach[0]
            ]

            # Generate AI-powered itinerary using Gemini
            itinerary_data = generate_ai_itinerary(
                days=request.days,
                places=selected_places,
                selected_beach=selected_beach,
                budget=request.budget,
                travellers=request.travellers,
                weather_data=weather_data,
                marine_data=marine_data
)
            # Get top 3 hotels
            recommended_hotels = sorted(
                [
                    place for place in selected_places
                    if place[3] == "hotel"
                ],
                key=lambda place: (
                    place[5] if place[5] is not None else 0
                ),
                reverse=True
            )[:3]

            # Get top 3 restaurants
            recommended_restaurants = sorted(
                [
                    place for place in selected_places
                    if place[3] == "restaurant"
                ],
                key=lambda place: (
                    place[5] if place[5] is not None else 0
                ),
                reverse=True
            )[:3]

            # Calculate estimated budget
            estimated_minimum_budget = (
                request.travellers * request.days * 1500
            )

            budget_status = (
                "within_budget"
                if request.budget >= estimated_minimum_budget
                else "budget_too_low"
            )

            budget_shortfall = max(
                0,
                estimated_minimum_budget - request.budget
            )

            # Prepare top 3 beach response
            top_3_recommendations = []

            for item in top_3_beaches:

                beach = item["beach"]
                suitability = item["suitability"]

                top_3_recommendations.append({
                    "beach_id": beach[0],
                    "name": beach[1],
                    "state": beach[2],
                    "district": beach[3],
                    "city": beach[4],
                    "image_url": beach[6],
                    "distance_from_start_km": item["distance"],
                    "suitability_score": (
                        item["suitability_score"]
                        if item["suitability_score"] >= 0
                        else None
                    ),
                    "suitability_category": (
                        suitability[2]
                        if suitability else "not_assessed"
                    )
                })

            # Return complete trip plan
            return {
                "status": "success",
                "message": "Trip plan generated successfully.",

                "trip_preferences": {
                    "starting_location": request.starting_location,
                    "budget": request.budget,
                    "days": request.days,
                    "travellers": request.travellers
                },

                "budget_analysis": {
                    "estimated_minimum_budget": estimated_minimum_budget,
                    "user_budget": request.budget,
                    "budget_shortfall": budget_shortfall,
                    "status": budget_status,
                    "message": (
                        "Your budget meets the estimated minimum."
                        if budget_status == "within_budget"
                        else (
                            f"You need ₹{budget_shortfall:.2f} more "
                            "to meet the estimated minimum."
                        )
                    )
                },

                "top_3_recommendations": top_3_recommendations,

                "destination": {
                    "beach_id": selected_beach[0],
                    "name": selected_beach[1],
                    "state": selected_beach[2],
                    "district": selected_beach[3],
                    "city": selected_beach[4],
                    "description": selected_beach[5],
                    "image_url": selected_beach[6],
                    "latitude": float(selected_beach[7]),
                    "longitude": float(selected_beach[8]),
                    "distance_from_start_km": selected_beach_distance,
                    "weather": weather_data,
                    "marine_conditions": marine_data,
                    "suitability": (
                        {
                            "score": float(selected_suitability[1]),
                            "category": selected_suitability[2],
                            "explanation": selected_suitability[3],
                            "assessed_at": (
                                selected_suitability[4].isoformat()
                                if selected_suitability[4]
                                else None
                            )
                        }
                        if selected_suitability
                        else {
                            "score": None,
                            "category": "not_assessed",
                            "explanation": (
                                "No current suitability assessment "
                                "is available for this beach."
                            ),
                            "assessed_at": None
                        }
                    )
                },

                "places": [
                    {
                        "place_id": place[1],
                        "name": place[2],
                        "type": place[3],
                        "estimated_price": (
                            float(place[4])
                            if place[4] is not None else None
                        ),
                        "rating": (
                            float(place[5])
                            if place[5] is not None else None
                        ),
                        "distance_from_beach_km": (
                            float(place[6])
                            if place[6] is not None else None
                        ),
                        "address": place[7]
                    }
                    for place in selected_places
                ],

                "total_places": len(selected_places),

                "recommended_hotels": [
                    {
                        "place_id": place[1],
                        "name": place[2],
                        "rating": (
                            float(place[5])
                            if place[5] is not None else None
                        ),
                        "estimated_price": (
                            float(place[4])
                            if place[4] is not None else None
                        ),
                        "distance_from_beach_km": (
                            float(place[6])
                            if place[6] is not None else None
                        )
                    }
                    for place in recommended_hotels
                ],

                "recommended_restaurants": [
                    {
                        "place_id": place[1],
                        "name": place[2],
                        "rating": (
                            float(place[5])
                            if place[5] is not None else None
                        ),
                        "estimated_price": (
                            float(place[4])
                            if place[4] is not None else None
                        ),
                        "distance_from_beach_km": (
                            float(place[6])
                            if place[6] is not None else None
                        )
                    }
                    for place in recommended_restaurants
                ],

                "itinerary": itinerary_data
            }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not generate the coastal trip plan."
        )

@app.post("/beaches/refresh-all")
def refresh_all_beaches():

    with get_connection() as conn:
        beaches = conn.execute("""
            SELECT beach_id, name
            FROM beaches
            WHERE is_active = TRUE
            AND latitude IS NOT NULL
            AND longitude IS NOT NULL
            ORDER BY beach_id
        """).fetchall()

    results = []

    for beach_id, name in beaches:

        result = {
            "beach_id": beach_id,
            "beach_name": name
        }

        try:
            get_weather(beach_id)
            result["weather"] = "success"

        except Exception as e:
            result["weather"] = "failed"
            result["weather_error"] = str(e)

        try:
            get_marine_weather(beach_id)
            result["marine"] = "success"

        except Exception as e:
            result["marine"] = "failed"
            result["marine_error"] = str(e)

        results.append(result)

    return {
        "total_beaches": len(beaches),
        "results": results
    }


@app.post("/beaches/assess-all")
def assess_all_beaches():

    with get_connection() as conn:
        beaches = conn.execute("""
            SELECT beach_id, name
            FROM beaches
            WHERE is_active = TRUE
            ORDER BY beach_id
        """).fetchall()

    results = []

    for beach_id, name in beaches:

        try:
            assessment = assess_beach_suitability(
                beach_id
            )

            results.append({
                "beach_id": beach_id,
                "beach_name": name,
                "status": "success",
                "score": assessment.get("score"),
                "category": assessment.get("category")
            })

        except HTTPException as e:

            results.append({
                "beach_id": beach_id,
                "beach_name": name,
                "status": "failed",
                "error": e.detail
            })

        except Exception as e:

            results.append({
                "beach_id": beach_id,
                "beach_name": name,
                "status": "failed",
                "error": str(e)
            })

    return {
        "total_beaches": len(beaches),
        "successful": sum(
            r["status"] == "success" for r in results
        ),
        "failed": sum(
            r["status"] == "failed" for r in results
        ),
        "results": results
    }
