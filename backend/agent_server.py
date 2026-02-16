from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os

load_dotenv()

try:
    from agents import run_traveler_query, run_ops_analysis, run_cross_agent_query
except ImportError:
    print("Error: Could not import agents.py. Make sure it is in the same folder.")

app = FastAPI(title="Airspace Agent Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TravelerQuery(BaseModel):
    query: str
    flight_id: str
    flight_id_type: str = "callsign"

class OpsQuery(BaseModel):
    region_name: str


@app.get("/health")
def health_check():
    return {"status": "agents_active"}

@app.post("/api/chat/traveler")
async def chat_traveler(request: TravelerQuery):
    print(f"Received traveler query: {request.query} for {request.flight_id}")
    try:
        if "nearby" in request.query.lower() or "other flights" in request.query.lower():
            response = run_cross_agent_query(request.flight_id)
        else:
            response = run_traveler_query(
                query=request.query, 
                flight_id=request.flight_id, 
                flight_id_type=request.flight_id_type
            )
        return {"response": response}
    except Exception as e:
        print(f"Agent Error: {str(e)}")
        return {"response": f"I encountered an issue processing that: {str(e)}"}

@app.post("/api/ops/analysis")
async def trigger_ops_analysis(request: OpsQuery):

    print(f"Starting ops analysis for {request.region_name}")
    try:
        response = run_ops_analysis(request.region_name)
        return {"analysis": response}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    print("Starting Agent Server on http://localhost:8001")
    uvicorn.run(app, host="0.0.0.0", port=8001)