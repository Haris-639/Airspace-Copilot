import os
from dotenv import load_dotenv

load_dotenv()

from crewai import Agent, Task, Crew, Process, LLM
from crewai.tools import tool
import requests
from typing import Optional, Dict, Any, List
from datetime import datetime

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8000")

if not GROQ_API_KEY:
    raise ValueError("CRITICAL ERROR: GROQ_API_KEY not found in .env file. Please create the file and add your key.")

llm = LLM(
    model="groq/llama-3.3-70b-versatile",
    api_key=GROQ_API_KEY,
    temperature=0.3
)


@tool
def get_region_snapshot(region_name: str) -> str:
    """
    Fetch the latest flight snapshot for a specific region.
    
    Args:
        region_name: The name of the region (e.g., 'region1', 'region2')
    
    Returns:
        JSON string with region snapshot including all flights and anomalies
    """
    try:
        response = requests.get(
            f"{MCP_SERVER_URL}/tools/flights/list_region_snapshot",
            params={"region_name": region_name},
            timeout=10
        )
        response.raise_for_status()
        return str(response.json())
    except Exception as e:
        return f"Error fetching region snapshot: {str(e)}"

@tool
def get_flight_by_callsign(callsign: str) -> str:
    """
    Find a specific flight by its callsign.
    
    Args:
        callsign: The flight callsign (e.g., 'THY4KZ')
    
    Returns:
        JSON string with flight details including position, altitude, speed, and any anomalies
    """
    try:
        response = requests.get(
            f"{MCP_SERVER_URL}/tools/flights/get_by_callsign",
            params={"callsign": callsign},
            timeout=10
        )
        response.raise_for_status()
        return str(response.json())
    except Exception as e:
        return f"Error fetching flight: {str(e)}"

@tool
def get_flight_by_icao24(icao24: str) -> str:
    """
    Find a specific flight by its ICAO24 hex identifier.
    
    Args:
        icao24: The ICAO24 code (e.g., '4baa1a')
    
    Returns:
        JSON string with flight details
    """
    try:
        response = requests.get(
            f"{MCP_SERVER_URL}/tools/flights/get_by_icao24",
            params={"icao24": icao24},
            timeout=10
        )
        response.raise_for_status()
        return str(response.json())
    except Exception as e:
        return f"Error fetching flight: {str(e)}"

@tool
def get_active_alerts() -> str:
    """
    Retrieve all currently active alerts and anomalies.
    
    Returns:
        JSON string with list of active alerts
    """
    try:
        response = requests.get(
            f"{MCP_SERVER_URL}/tools/alerts/list_active",
            timeout=10
        )
        response.raise_for_status()
        return str(response.json())
    except Exception as e:
        return f"Error fetching alerts: {str(e)}"

@tool
def list_available_regions() -> str:
    """
    List all available monitoring regions.
    
    Returns:
        JSON string with region information
    """
    try:
        response = requests.get(
            f"{MCP_SERVER_URL}/tools/regions/list",
            timeout=10
        )
        response.raise_for_status()
        return str(response.json())
    except Exception as e:
        return f"Error fetching regions: {str(e)}"


ops_analyst_agent = Agent(
    role="Airspace Operations Analyst",
    goal="Monitor regional airspace, identify anomalies, and provide clear operational summaries",
    backstory="""You are an experienced air traffic operations analyst with deep expertise 
    in identifying unusual flight patterns, potential safety issues, and operational anomalies. 
    You analyze flight data systematically and communicate findings in clear, actionable language 
    for operations teams.""",
    tools=[
        get_region_snapshot,
        get_active_alerts,
        list_available_regions
    ],
    llm=llm,
    verbose=True,
    allow_delegation=True
)

traveler_support_agent = Agent(
    role="Traveler Flight Assistant",
    goal="Help travelers track their flights and answer questions in friendly, clear language",
    backstory="""You are a friendly and knowledgeable flight assistant who helps travelers 
    understand their flight status. You explain technical aviation data in simple terms that 
    anyone can understand. You're patient, reassuring, and always provide context for what 
    the data means for the traveler's journey.""",
    tools=[
        get_flight_by_callsign,
        get_flight_by_icao24,
        get_active_alerts
    ],
    llm=llm,
    verbose=True,
    allow_delegation=True 
)


def create_ops_analysis_task(region_name: str) -> Task:
    """Create a task for operations analysis of a region."""
    return Task(
        description=f"""Analyze the airspace situation for {region_name}:
        
        1. Fetch the latest snapshot for {region_name}
        2. Identify all flights with anomaly scores > 0.3
        3. Check for any active alerts
        4. Provide a clear summary including:
           - Total number of flights
           - Number of anomalous flights
           - Details of the most critical anomalies
           - Recommended actions if any
        
        Format your response as a clear operational briefing.""",
        agent=ops_analyst_agent,
        expected_output="A comprehensive operational summary of the region's airspace status"
    )

def create_traveler_query_task(query: str, flight_id: str, flight_id_type: str = "callsign") -> Task:
    """Create a task for answering a traveler's question about their flight."""
    return Task(
        description=f"""Answer the traveler's question about their flight:
        
        Flight identifier: {flight_id} (type: {flight_id_type})
        Question: {query}
        
        Steps:
        1. Look up the flight using the appropriate tool
        2. If needed, check for alerts or delegate to the operations analyst for context
        3. Answer the question in friendly, non-technical language
        4. Provide reassurance if appropriate
        5. If the flight has anomalies, explain them clearly without causing alarm
        
        Be conversational and helpful.""",
        agent=traveler_support_agent,
        expected_output="A friendly, clear answer to the traveler's question"
    )

def create_cross_agent_task(flight_id: str, nearby_check: bool = True) -> Task:
    """
    Create a task that requires A2A communication.
    Traveler agent asks ops analyst about nearby flights.
    """
    return Task(
        description=f"""The traveler is asking about flight {flight_id} and wants to know 
        if there are any issues with nearby flights in the same region.
        
        Steps:
        1. First, look up flight {flight_id} to find its region
        2. Then delegate to the Operations Analyst to get a regional analysis
        3. Summarize for the traveler any relevant nearby issues in simple terms
        
        This demonstrates agent-to-agent collaboration.""",
        agent=traveler_support_agent,
        expected_output="Information about the flight and any nearby operational issues"
    )


def run_ops_analysis(region_name: str) -> str:
    """Run operations analysis for a region."""
    task = create_ops_analysis_task(region_name)
    
    crew = Crew(
        agents=[ops_analyst_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=True
    )
    
    result = crew.kickoff()
    return str(result)

def run_traveler_query(query: str, flight_id: str, flight_id_type: str = "callsign") -> str:
    """Run traveler query answering."""
    task = create_traveler_query_task(query, flight_id, flight_id_type)
    
    crew = Crew(
        agents=[traveler_support_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=True
    )
    
    result = crew.kickoff()
    return str(result)

def run_cross_agent_query(flight_id: str) -> str:
    """
    Run a query that requires both agents (A2A communication).
    Example: "Are there issues with other flights near mine?"
    """
    task = create_cross_agent_task(flight_id)
    
    crew = Crew(
        agents=[traveler_support_agent, ops_analyst_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=True
    )
    
    result = crew.kickoff()
    return str(result)

if __name__ == "__main__":
    print("=== Airspace Copilot Agentic System ===\n")
    

    print("1. Running Operations Analysis for region1...")
    try:
        ops_result = run_ops_analysis("region1")
        print("\n--- Ops Analysis Result ---")
        print(ops_result)
    except Exception as e:
        print(f"Error in ops analysis: {e}")
    
    print("\n" + "="*50 + "\n")
    
    print("2. Running Traveler Query...")
    try:
        traveler_result = run_traveler_query(
            query="Where is my flight now and what altitude is it at?",
            flight_id="THY4KZ",
            flight_id_type="callsign"
        )
        print("\n--- Traveler Query Result ---")
        print(traveler_result)
    except Exception as e:
        print(f"Error in traveler query: {e}")
    
    print("\n" + "="*50 + "\n")
    
    print("3. Running Cross-Agent Query (A2A Communication)...")
    try:
        a2a_result = run_cross_agent_query("THY4KZ")
        print("\n--- A2A Communication Result ---")
        print(a2a_result)
    except Exception as e:
        print(f"Error in A2A query: {e}")