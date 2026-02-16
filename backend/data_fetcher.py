"""
OpenSky Data Fetcher with Fallback Handling
This script is designed to be called by n8n or run standalone.
It handles API failures gracefully and maintains local snapshots.
"""

import requests
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

# Configuration
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

SNAPSHOT_FILE = DATA_DIR / "latest_snapshot.json"
ALERTS_FILE = DATA_DIR / "alerts.json"
HISTORY_DIR = DATA_DIR / "history"
HISTORY_DIR.mkdir(exist_ok=True)

# Define monitoring regions
REGIONS = {
    "region1": {
        "name": "Türkiye Region",
        "min_lat": 35.0,
        "max_lat": 43.0,
        "min_lon": 25.0,
        "max_lon": 45.0
    },
    "region2": {
        "name": "Western Europe",
        "min_lat": 48.0,
        "max_lat": 52.0,
        "min_lon": 2.0,
        "max_lon": 9.0
    },
    "region3": {
        "name": "Middle East",
        "min_lat": 23.0,
        "max_lat": 33.0,
        "min_lon": 43.0,
        "max_lon": 56.0
    }
}

# Anomaly detection thresholds
THRESHOLDS = {
    "high_altitude": 13000,  # meters
    "low_speed_high_alt": {"altitude": 8000, "speed": 50},  # m/s
    "rapid_vertical_rate": 10,  # m/s
    "high_ground_speed": 50,  # m/s while on ground
    "stationary_time": 300  # seconds (not implemented in this version)
}


def fetch_opensky_data(min_lat: float, max_lat: float, min_lon: float, max_lon: float) -> Optional[Dict[str, Any]]:
    """
    Fetch data from OpenSky Network API with error handling.
    
    Returns:
        Dict with 'success', 'data', 'error' keys
    """
    url = "https://opensky-network.org/api/states/all"
    params = {
        "lamin": min_lat,
        "lamax": max_lat,
        "lomin": min_lon,
        "lomax": max_lon,
    }
    
    try:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching data from OpenSky...")
        response = requests.get(url, params=params, timeout=15)
        
        if response.status_code == 429:
            return {
                "success": False,
                "error": "rate_limit",
                "message": "OpenSky API rate limit reached (HTTP 429)"
            }
        
        if response.status_code != 200:
            return {
                "success": False,
                "error": f"http_{response.status_code}",
                "message": f"HTTP {response.status_code}: {response.text[:200]}"
            }
        
        data = response.json()
        
        if not data or "states" not in data or data["states"] is None:
            return {
                "success": True,
                "data": {"time": data.get("time", int(time.time())), "states": []},
                "message": "No flights in this region"
            }
        
        return {
            "success": True,
            "data": data,
            "message": f"Fetched {len(data['states'])} flights"
        }
        
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "error": "timeout",
            "message": "Request timed out"
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": "network_error",
            "message": str(e)
        }
    except json.JSONDecodeError:
        return {
            "success": False,
            "error": "json_error",
            "message": "Invalid JSON response"
        }


def parse_flight_state(state: List[Any]) -> Dict[str, Any]:
    """Parse OpenSky state array into dictionary."""
    return {
        "icao24": state[0],
        "callsign": (state[1] or "").strip(),
        "origin_country": state[2],
        "time_position": state[3],
        "last_contact": state[4],
        "longitude": state[5],
        "latitude": state[6],
        "baro_altitude": state[7],
        "on_ground": state[8],
        "velocity_mps": state[9],
        "true_track_deg": state[10],
        "vertical_rate_mps": state[11],
        "geo_altitude": state[13],
        "squawk": state[14],
        "spi": state[15],
        "position_source": state[16],
    }


def detect_anomalies(flight: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect anomalies in flight data.
    Returns dict with 'is_anomalous', 'score', 'reasons'
    """
    score = 0.0
    reasons = []
    
    # On ground with high velocity
    if flight.get("on_ground") and flight.get("velocity_mps", 0) > THRESHOLDS["high_ground_speed"]:
        score += 0.3
        reasons.append(f"High velocity ({flight['velocity_mps']:.1f} m/s) while on ground")
    
    altitude = flight.get("baro_altitude")
    velocity = flight.get("velocity_mps", 0)
    
    if altitude and not flight.get("on_ground"):
        # Low speed at high altitude
        if altitude > THRESHOLDS["low_speed_high_alt"]["altitude"] and velocity < THRESHOLDS["low_speed_high_alt"]["speed"]:
            score += 0.4
            reasons.append(f"Low speed ({velocity:.1f} m/s) at high altitude ({altitude:.1f}m)")
        
        # Very high altitude
        if altitude > THRESHOLDS["high_altitude"]:
            score += 0.2
            reasons.append(f"Very high altitude: {altitude:.1f}m")
    
    # Rapid vertical rate
    vertical_rate = flight.get("vertical_rate_mps", 0)
    if vertical_rate and abs(vertical_rate) > THRESHOLDS["rapid_vertical_rate"]:
        score += 0.3
        direction = "descent" if vertical_rate < 0 else "ascent"
        reasons.append(f"Rapid {direction}: {abs(vertical_rate):.1f} m/s")
    
    # Missing position data
    if flight.get("latitude") is None or flight.get("longitude") is None:
        score += 0.1
        reasons.append("Missing position data")
    
    return {
        "is_anomalous": score > 0.3,
        "score": min(score, 1.0),
        "reasons": reasons
    }


def load_last_snapshot() -> Dict[str, Any]:
    """Load the last successful snapshot from disk."""
    if SNAPSHOT_FILE.exists():
        try:
            with open(SNAPSHOT_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading last snapshot: {e}")
    
    return {
        "regions": {},
        "last_updated": 0,
        "status": "no_data"
    }


def save_snapshot(snapshot: Dict[str, Any]) -> None:
    """Save snapshot to disk."""
    try:
        with open(SNAPSHOT_FILE, 'w') as f:
            json.dump(snapshot, f, indent=2)
        
        # Also save to history
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        history_file = HISTORY_DIR / f"snapshot_{timestamp}.json"
        with open(history_file, 'w') as f:
            json.dump(snapshot, f, indent=2)
        
        print(f"✓ Snapshot saved successfully")
    except Exception as e:
        print(f"Error saving snapshot: {e}")


def generate_alerts(region_name: str, flights: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Generate alerts for anomalous flights."""
    alerts = []
    
    for flight in flights:
        anomaly_info = detect_anomalies(flight)
        
        if anomaly_info["is_anomalous"]:
            severity = "high" if anomaly_info["score"] > 0.6 else "medium"
            
            alert = {
                "alert_id": f"{region_name}_{flight['icao24']}_{int(time.time())}",
                "icao24": flight["icao24"],
                "callsign": flight.get("callsign") or "Unknown",
                "alert_type": "flight_anomaly",
                "severity": severity,
                "description": "; ".join(anomaly_info["reasons"]),
                "timestamp": int(time.time()),
                "latitude": flight.get("latitude"),
                "longitude": flight.get("longitude"),
                "anomaly_score": anomaly_info["score"]
            }
            alerts.append(alert)
    
    return alerts


def update_airspace_data() -> Dict[str, Any]:
    """
    Main function to update airspace data for all regions.
    Handles API failures gracefully using fallback data.
    """
    result = {
        "success": False,
        "regions_updated": [],
        "regions_failed": [],
        "using_fallback": False,
        "timestamp": int(time.time()),
        "message": ""
    }
    
    new_snapshot = {
        "regions": {},
        "last_updated": int(time.time()),
        "status": "updated"
    }
    
    all_alerts = []
    api_failed = False
    
    # Try to fetch data for each region
    for region_id, region_config in REGIONS.items():
        print(f"\n--- Processing {region_config['name']} ---")
        
        api_response = fetch_opensky_data(
            region_config["min_lat"],
            region_config["max_lat"],
            region_config["min_lon"],
            region_config["max_lon"]
        )
        
        if api_response["success"]:
            # Parse flights
            flights = []
            for state in api_response["data"].get("states", []):
                flight = parse_flight_state(state)
                flights.append(flight)
            
            # Generate alerts
            alerts = generate_alerts(region_id, flights)
            all_alerts.extend(alerts)
            
            new_snapshot["regions"][region_id] = {
                "name": region_config["name"],
                "bounds": {
                    "min_lat": region_config["min_lat"],
                    "max_lat": region_config["max_lat"],
                    "min_lon": region_config["min_lon"],
                    "max_lon": region_config["max_lon"]
                },
                "flights": flights,
                "flight_count": len(flights),
                "anomaly_count": len(alerts),
                "last_updated": int(time.time())
            }
            
            result["regions_updated"].append(region_id)
            print(f"✓ {len(flights)} flights fetched, {len(alerts)} anomalies detected")
        else:
            print(f"✗ API failed: {api_response.get('message', 'Unknown error')}")
            result["regions_failed"].append(region_id)
            api_failed = True
    
    # Handle complete API failure - use fallback
    if api_failed and len(result["regions_updated"]) == 0:
        print("\n⚠ All regions failed - using last known snapshot")
        last_snapshot = load_last_snapshot()
        result["using_fallback"] = True
        result["message"] = "OpenSky API unavailable. Displaying last known data."
        return result
    
    # Save new snapshot if we got any data
    if len(result["regions_updated"]) > 0:
        save_snapshot(new_snapshot)
        
        # Save alerts
        if all_alerts:
            with open(ALERTS_FILE, 'w') as f:
                json.dump({"alerts": all_alerts, "timestamp": int(time.time())}, f, indent=2)
        
        result["success"] = True
        result["message"] = f"Updated {len(result['regions_updated'])} regions successfully"
    
    return result


# Main execution
if __name__ == "__main__":
    print("="*60)
    print("OpenSky Airspace Data Fetcher")
    print("="*60)
    
    result = update_airspace_data()
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Status: {'✓ Success' if result['success'] else '✗ Failed'}")
    print(f"Message: {result['message']}")
    print(f"Regions updated: {len(result['regions_updated'])}")
    print(f"Regions failed: {len(result['regions_failed'])}")
    if result['using_fallback']:
        print("⚠ Using fallback data due to API unavailability")
    
    # Show sample data
    if SNAPSHOT_FILE.exists():
        with open(SNAPSHOT_FILE, 'r') as f:
            snapshot = json.load(f)
            last_updated = datetime.fromtimestamp(snapshot['last_updated'])
            print(f"\nLast updated: {last_updated.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"Total regions: {len(snapshot['regions'])}")
            for region_id, region_data in snapshot['regions'].items():
                print(f"  - {region_data['name']}: {region_data['flight_count']} flights, "
                      f"{region_data['anomaly_count']} anomalies")