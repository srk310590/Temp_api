import openmeteo_requests
import pandas as pd
import requests_cache
from retry_requests import retry
import requests
import sys

# Setup the Open-Meteo API client with cache and retry on error
cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
openmeteo = openmeteo_requests.Client(session = retry_session)

def get_coordinates_from_city(city_name):
	"""
	Get latitude and longitude from city name using Open-Meteo Geocoding API
	"""
	geocoding_url = "https://geocoding-api.open-meteo.com/v1/search"
	params = {
		"name": city_name,
		"count": 1,
		"language": "en",
		"format": "json"
	}
	
	try:
		response = requests.get(geocoding_url, params=params)
		response.raise_for_status()
		data = response.json()
		
		if "results" in data and len(data["results"]) > 0:
			result = data["results"][0]
			latitude = result["latitude"]
			longitude = result["longitude"]
			location_name = result.get("name", city_name)
			country = result.get("country", "")
			
			print(f"Found location: {location_name}, {country}")
			return latitude, longitude
		else:
			print(f"City '{city_name}' not found. Please check the spelling.")
			return None, None
	except requests.exceptions.RequestException as e:
		print(f"Error fetching coordinates: {e}")
		return None, None

def get_temperature_by_city(city_name):
	"""
	Get temperature data for a given city name
	"""
	# Get coordinates from city name
	latitude, longitude = get_coordinates_from_city(city_name)
	
	if latitude is None or longitude is None:
		return None
	
	# Make sure all required weather variables are listed here
	# The order of variables in hourly or daily is important to assign them correctly below
	url = "https://api.open-meteo.com/v1/forecast"
	params = {
		"latitude": latitude,
		"longitude": longitude,
		"hourly": "temperature_2m",
		"models": "gem_seamless",
	}
	
	try:
		responses = openmeteo.weather_api(url, params=params)
		
		# Process first location. Add a for-loop for multiple locations or weather models
		response = responses[0]
		print(f"\nCoordinates: {response.Latitude()}°N {response.Longitude()}°E")
		print(f"Elevation: {response.Elevation()} m asl")
		print(f"Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")
		
		# Process hourly data. The order of variables needs to be the same as requested.
		hourly = response.Hourly()
		hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()
		
		hourly_data = {"date": pd.date_range(
			start = pd.to_datetime(hourly.Time(), unit = "s", utc = True),
			end =  pd.to_datetime(hourly.TimeEnd(), unit = "s", utc = True),
			freq = pd.Timedelta(seconds = hourly.Interval()),
			inclusive = "left"
		)}
		
		hourly_data["temperature_2m"] = hourly_temperature_2m
		
		hourly_dataframe = pd.DataFrame(data = hourly_data)
		print("\nHourly temperature data:\n", hourly_dataframe)
		
		# Show current temperature (first entry)
		if len(hourly_dataframe) > 0:
			current_temp = hourly_dataframe.iloc[0]["temperature_2m"]
			current_time = hourly_dataframe.iloc[0]["date"]
			print(f"\nCurrent temperature: {current_temp}°C (as of {current_time})")
		
		return hourly_dataframe
	except Exception as e:
		print(f"Error fetching weather data: {e}")
		return None

if __name__ == "__main__":
	# Get city name from command line argument or use default
	if len(sys.argv) > 1:
		city_name = " ".join(sys.argv[1:])
	else:
		# Default city if no argument provided
		city_name = "Berlin"
		print(f"No city specified, using default: {city_name}")
	
	print(f"\nFetching temperature for: {city_name}")
	get_temperature_by_city(city_name)
