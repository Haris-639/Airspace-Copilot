# Airspace Copilot

A real-time airspace monitoring and flight tracking system powered by AI agents, featuring MCP (Model Context Protocol) integration and multi-agent collaboration.

![Airspace Copilot](https://img.shields.io/badge/Status-Active-brightgreen) ![Python](https://img.shields.io/badge/Python-3.10+-blue) ![React](https://img.shields.io/badge/React-18-61dafb) ![n8n](https://img.shields.io/badge/n8n-Workflow-ff6d5a)

## Features
###  Core Capabilities
- **Real-time Flight Tracking** - Monitor flights across multiple geographic regions
- **AI-Powered Assistance** - Natural language queries about flight status and airspace conditions
- **Anomaly Detection** - Automatic identification of unusual flight patterns
- **Multi-Region Support** - Track flights across Europe, North America, and Asia-Pacific

###  AI Agents
- **Traveler Support Agent** - Assists passengers with flight information and status updates
- **Operations Analyst Agent** - Provides detailed airspace analysis for operations teams
- **Agent-to-Agent Communication** - Agents can escalate complex queries between each other

###  Technology Stack
- **MCP Server** - FastAPI-based Model Context Protocol implementation
- **CrewAI** - Multi-agent orchestration framework
- **n8n** - Workflow automation for data fetching
- **React + Vite** - Modern frontend with Tailwind CSS
- **Groq LLM** - Fast inference with Llama 3.3 70B

##  Project Structure

```
airspace-copilot/
├── backend/
│   ├── mcp_server.py      # MCP server with flight data tools
│   ├── agent_server.py    # FastAPI server for AI agents
│   ├── agents.py          # CrewAI agent definitions
│   ├── config.py          # Configuration settings
│   └── data_fetcher.py    # OpenSky API data fetcher
├── frontend/
│   ├── src/
│   │   ├── app.jsx        # Main React application
│   │   └── main.jsx       # Entry point
│   ├── index.html
│   └── package.json
├── n8n/
│   ├── docker-compose.yml # n8n container setup
│   └── data/
│       ├── latest_snapshot.json  # Current flight data
│       └── alerts.json           # Active alerts
├── n8n_workflows/
│   └── OpenSky Airspace Data Fetcher.json
└── requirements.txt
```

##  Getting Started

### Prerequisites
- Python 3.10+
- Node.js 18+
- Docker & Docker Compose
- Groq API Key

### 1. Clone & Install Dependencies

```bash
# Install Python dependencies
pip install -r requirements.txt

# Install frontend dependencies
cd frontend
npm install
cd ..
```

### 2. Environment Setup

Create a `.env` file in the `backend/` directory:

```env
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Start n8n Workflow Engine

```bash
cd n8n
docker-compose up -d
```

Access n8n at `http://localhost:5678` and import the workflow from `n8n_workflows/`.

### 4. Start the Backend Servers

```bash
# Terminal 1 - MCP Server
cd backend
python mcp_server.py

# Terminal 2 - Agent Server
cd backend
python agent_server.py
```

### 5. Start the Frontend

```bash
cd frontend
npm run dev
```

Access the application at `http://localhost:5173`

## API Endpoints

### MCP Server (Port 8000)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/tools/flights/list_region_snapshot` | GET | Get all flights in a region |
| `/tools/flights/get_by_callsign` | GET | Find flight by callsign |
| `/tools/flights/get_by_icao24` | GET | Find flight by ICAO24 code |
| `/tools/alerts/list_active` | GET | Get active alerts |
| `/tools/regions/list` | GET | List available regions |

### Agent Server (Port 8001)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/chat/traveler` | POST | Chat with Traveler Support Agent |
| `/chat/ops` | POST | Chat with Operations Analyst |
| `/ops/snapshot` | GET | Get operational data snapshot |

##  Supported Regions

| Region | Coverage |
|--------|----------|
| `region1` | Europe (Mediterranean) |
| `region2` | North America (Eastern US) |
| `region3` | Asia-Pacific (Southeast Asia) |

##  User Interface

### Traveler Mode
- Track individual flights by callsign or ICAO24
- Natural language chat for flight inquiries
- Real-time flight status and position data

### Operations Mode
- Multi-region flight monitoring dashboard
- Summary statistics (total flights, anomalies)
- Detailed flight table with status indicators

##  Data Flow

```
OpenSky API → n8n Workflow → JSON Files → MCP Server → AI Agents → Frontend
     ↓              ↓              ↓           ↓            ↓
  Live Data    Scheduled     Storage     Tool APIs    Natural
  Source       Fetching      Layer       & Context    Language
```

## Development

### Running Tests

```bash
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm test
```

