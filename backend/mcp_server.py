"""
MCP Server for Airspace Copilot
Exposes flight data as tools for agentic systems.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import json
import os
from datetime import datetime
from pathlib import Path
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Airspace MCP Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Configuration
# Find the root folder relative to this script
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "n8n" / "data"

# Create directory if it doesn't exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
SNAPSHOT_FILE = DATA_DIR / "latest_snapshot.json"
ALERTS_FILE = DATA_DIR / "alerts.json"

# Models
class FlightData(BaseModel):
    icao24: str
    callsign: Optional[str]
    origin_country: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    baro_altitude: Optional[float]
    velocity_mps: Optional[float]
    true_track_deg: Optional[float]
    vertical_rate_mps: Optional[float]
    on_ground: bool
    last_contact: Optional[int]
    region: Optional[str] = None
    anomaly_score: float = 0.0
    anomaly_reasons: List[str] = []

class RegionSnapshot(BaseModel):
    region_name: str
    timestamp: int
    flights: List[FlightData]
    total_flights: int
    anomalous_flights: int

class Alert(BaseModel):
    alert_id: str
    icao24: str
    callsign: Optional[str]
    alert_type: str
    severity: str
    description: str
    timestamp: int
    latitude: Optional[float]
    longitude: Optional[float]

# Helper functions
def load_snapshot() -> Dict[str, Any]:
    """Load latest snapshot from disk."""
    if not SNAPSHOT_FILE.exists():
        return {"regions": {}, "last_updated": 0}
    
    try:
        with open(SNAPSHOT_FILE, 'r') as f:
            data = json.load(f)
            
            # 🛠️ FIX: Handle if n8n saved it as a List instead of a Dict
            if isinstance(data, list):
                if len(data) > 0:
                    return data[0]
                else:
                    return {"regions": {}, "last_updated": 0}
            
            return data
    except Exception as e:
        print(f"Error loading snapshot: {e}")
        return {"regions": {}, "last_updated": 0}

def load_alerts() -> List[Alert]:
    """Load active alerts from disk."""
    if not ALERTS_FILE.exists():
        return []
    
    try:
        with open(ALERTS_FILE, 'r') as f:
            data = json.load(f)
            
            # Handle if n8n saved it as a List instead of a Dict
            if isinstance(data, list):
                # Find the first item with non-null alerts
                for item in data:
                    if isinstance(item, dict) and item.get("alerts"):
                        return [Alert(**alert) for alert in item["alerts"]]
                return []
            
            return [Alert(**alert) for alert in data.get("alerts", [])]
    except Exception as e:
        print(f"Error loading alerts: {e}")
        return []

def detect_anomalies(flight: Dict[str, Any]) -> tuple[float, List[str]]:
    """
    Simple anomaly detection logic.
    Returns (anomaly_score, list_of_reasons)
    """
    score = 0.0
    reasons = []
    
    # 🛠️ FIX: Use 'or 0' to safely handle None/Null values from JSON
    on_ground = flight.get("on_ground") or False
    velocity = flight.get("velocity_mps") or 0.0
    altitude = flight.get("baro_altitude") or 0.0
    vertical_rate = flight.get("vertical_rate_mps") or 0.0
    
    # Check if on ground with high velocity
    if on_ground and velocity > 50:
        score += 0.3
        reasons.append("High velocity while on ground")
    
    if altitude > 0 and not on_ground:
        # Low speed at high altitude
        if altitude > 8000 and velocity < 50:
            score += 0.4
            reasons.append(f"Low speed ({velocity:.1f} m/s) at high altitude ({altitude:.1f}m)")
        
        # Very high altitude
        if altitude > 13000:
            score += 0.2
            reasons.append(f"Very high altitude: {altitude:.1f}m")
    
    # Check vertical rate (rapid descent/ascent)
    if abs(vertical_rate) > 10:
        score += 0.3
        reasons.append(f"Rapid {'descent' if vertical_rate < 0 else 'ascent'}: {vertical_rate:.1f} m/s")
    
    return min(score, 1.0), reasons

# MCP Tool Endpoints

@app.get("/tools/flights/list_region_snapshot")
def list_region_snapshot(region_name: str) -> RegionSnapshot:
    """
    MCP Tool: Get latest snapshot for a specific region.
    
    Args:
        region_name: Name of the region (e.g., "region1", "region2")
    
    Returns:
        RegionSnapshot with all flights in that region
    """
    snapshot_data = load_snapshot()
    
    if region_name not in snapshot_data.get("regions", {}):
        raise HTTPException(
            status_code=404,
            detail=f"Region '{region_name}' not found. Available: {list(snapshot_data.get('regions', {}).keys())}"
        )
    
    region_data = snapshot_data["regions"][region_name]
    flights = []
    anomalous_count = 0
    
    for flight_raw in region_data.get("flights", []):
        # Detect anomalies
        anomaly_score, anomaly_reasons = detect_anomalies(flight_raw)
        
        flight = FlightData(
            icao24=flight_raw["icao24"],
            callsign=flight_raw.get("callsign"),
            origin_country=flight_raw.get("origin_country"),
            latitude=flight_raw.get("latitude"),
            longitude=flight_raw.get("longitude"),
            baro_altitude=flight_raw.get("baro_altitude"),
            velocity_mps=flight_raw.get("velocity_mps"),
            true_track_deg=flight_raw.get("true_track_deg"),
            vertical_rate_mps=flight_raw.get("vertical_rate_mps"),
            on_ground=flight_raw.get("on_ground", False),
            last_contact=flight_raw.get("last_contact"),
            region=region_name,
            anomaly_score=anomaly_score,
            anomaly_reasons=anomaly_reasons
        )
        
        flights.append(flight)
        if anomaly_score > 0.3:
            anomalous_count += 1
    
    return RegionSnapshot(
        region_name=region_name,
        timestamp=snapshot_data.get("last_updated", 0),
        flights=flights,
        total_flights=len(flights),
        anomalous_flights=anomalous_count
    )

@app.get("/tools/flights/get_by_callsign")
def get_by_callsign(callsign: str) -> Optional[FlightData]:
    """
    MCP Tool: Find flight by callsign across all regions.
    
    Args:
        callsign: Flight callsign (e.g., "THY4KZ")
    
    Returns:
        FlightData if found, None otherwise
    """
    snapshot_data = load_snapshot()
    callsign_upper = callsign.strip().upper()
    
    for region_name, region_data in snapshot_data.get("regions", {}).items():
        for flight_raw in region_data.get("flights", []):
            flight_callsign = (flight_raw.get("callsign") or "").strip().upper()
            
            if flight_callsign == callsign_upper:
                anomaly_score, anomaly_reasons = detect_anomalies(flight_raw)
                
                return FlightData(
                    icao24=flight_raw["icao24"],
                    callsign=flight_raw.get("callsign"),
                    origin_country=flight_raw.get("origin_country"),
                    latitude=flight_raw.get("latitude"),
                    longitude=flight_raw.get("longitude"),
                    baro_altitude=flight_raw.get("baro_altitude"),
                    velocity_mps=flight_raw.get("velocity_mps"),
                    true_track_deg=flight_raw.get("true_track_deg"),
                    vertical_rate_mps=flight_raw.get("vertical_rate_mps"),
                    on_ground=flight_raw.get("on_ground", False),
                    last_contact=flight_raw.get("last_contact"),
                    region=region_name,
                    anomaly_score=anomaly_score,
                    anomaly_reasons=anomaly_reasons
                )
    
    raise HTTPException(status_code=404, detail=f"Flight '{callsign}' not found")

@app.get("/tools/flights/get_by_icao24")
def get_by_icao24(icao24: str) -> Optional[FlightData]:
    """
    MCP Tool: Find flight by ICAO24 hex code.
    
    Args:
        icao24: ICAO24 identifier (e.g., "4baa1a")
    
    Returns:
        FlightData if found
    """
    snapshot_data = load_snapshot()
    icao24_lower = icao24.strip().lower()
    
    for region_name, region_data in snapshot_data.get("regions", {}).items():
        for flight_raw in region_data.get("flights", []):
            if flight_raw["icao24"].lower() == icao24_lower:
                anomaly_score, anomaly_reasons = detect_anomalies(flight_raw)
                
                return FlightData(
                    icao24=flight_raw["icao24"],
                    callsign=flight_raw.get("callsign"),
                    origin_country=flight_raw.get("origin_country"),
                    latitude=flight_raw.get("latitude"),
                    longitude=flight_raw.get("longitude"),
                    baro_altitude=flight_raw.get("baro_altitude"),
                    velocity_mps=flight_raw.get("velocity_mps"),
                    true_track_deg=flight_raw.get("true_track_deg"),
                    vertical_rate_mps=flight_raw.get("vertical_rate_mps"),
                    on_ground=flight_raw.get("on_ground", False),
                    last_contact=flight_raw.get("last_contact"),
                    region=region_name,
                    anomaly_score=anomaly_score,
                    anomaly_reasons=anomaly_reasons
                )
    
    raise HTTPException(status_code=404, detail=f"Flight with ICAO24 '{icao24}' not found")

@app.get("/tools/alerts/list_active")
def list_active_alerts() -> List[Alert]:
    """
    MCP Tool: Get all active alerts/anomalies.
    
    Returns:
        List of current alerts
    """
    return load_alerts()

@app.get("/tools/regions/list")
def list_regions() -> Dict[str, Any]:
    """
    MCP Tool: List all available regions.
    
    Returns:
        Dictionary with region names and basic info
    """
    snapshot_data = load_snapshot()
    regions = {}
    
    for region_name, region_data in snapshot_data.get("regions", {}).items():
        regions[region_name] = {
            "name": region_name,
            "flight_count": len(region_data.get("flights", [])),
            "bounds": region_data.get("bounds", {})
        }
    
    return {
        "regions": regions,
        "last_updated": snapshot_data.get("last_updated", 0),
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/health")
def health_check():
    """Health check endpoint."""
    snapshot_data = load_snapshot()
    return {
        "status": "healthy",
        "snapshot_exists": SNAPSHOT_FILE.exists(),
        "last_updated": snapshot_data.get("last_updated", 0),
        "regions_count": len(snapshot_data.get("regions", {}))
    }

if __name__ == "__main__":
    import uvicorn
    print("Starting MCP Server on http://localhost:8000")
    print("Available tools:")
    print("  - GET /tools/flights/list_region_snapshot?region_name=region1")
    print("  - GET /tools/flights/get_by_callsign?callsign=THY4KZ")
    print("  - GET /tools/flights/get_by_icao24?icao24=4baa1a")
    print("  - GET /tools/alerts/list_active")
    print("  - GET /tools/regions/list")
    uvicorn.run(app, host="0.0.0.0", port=8000)