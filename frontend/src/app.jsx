import React, { useState, useEffect } from 'react';
import { AlertCircle, Plane, MapPin, Activity, Clock, RefreshCw, MessageSquare, Send } from 'lucide-react';

const AirspaceCopilot = () => {
  const [activeTab, setActiveTab] = useState('traveler');
  const [regions, setRegions] = useState(['region1', 'region2', 'region3']);
  const [selectedRegion, setSelectedRegion] = useState('region1');
  const [flightId, setFlightId] = useState('');
  const [flightIdType, setFlightIdType] = useState('callsign');
  const [chatMessages, setChatMessages] = useState([]);
  const [currentMessage, setCurrentMessage] = useState('');
  const [opsData, setOpsData] = useState(null);
  const [flightData, setFlightData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);

  const API_BASE = '/api';

  const formatTime = (timestamp) => {
    if (!timestamp) return 'N/A';
    const date = new Date(timestamp * 1000);
    return date.toLocaleString();
  };

  const fetchOpsData = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${API_BASE}/ops/analysis`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ region_name: selectedRegion })
      });
      
      const data = await response.json();
      
      const snapshotResponse = await fetch(`http://localhost:8000/tools/flights/list_region_snapshot?region_name=${selectedRegion}`);
      const snapshotData = await snapshotResponse.json();

      setOpsData(snapshotData);
      setLastUpdated(Date.now());
    } catch (error) {
      console.error('Error fetching ops data:', error);
    } finally {
      setLoading(false);
    }
  };

  const trackFlight = async () => {
    if (!flightId.trim()) return;
    
    setLoading(true);
    try {
      const endpoint = flightIdType === 'callsign' ? 'get_by_callsign' : 'get_by_icao24';
      const param = flightIdType === 'callsign' ? 'callsign' : 'icao24';
      
      const response = await fetch(`http://localhost:8000/tools/flights/${endpoint}?${param}=${flightId}`);
      
      if (!response.ok) throw new Error('Flight not found');

      const data = await response.json();
      setFlightData(data);
      
      setChatMessages([{
        type: 'system',
        content: `Now tracking flight ${data.callsign || data.icao24}. Ask me anything about your flight!`
      }]);
    } catch (error) {
      console.error('Error tracking flight:', error);
      alert("Flight not found! Make sure n8n is running and the flight is in the current region.");
      setLoading(false);
    } finally {
      setLoading(false);
    }
  };

  const sendChatMessage = async () => {
    if (!currentMessage.trim() || !flightData) return;
    
    const userMsg = { type: 'user', content: currentMessage };
    setChatMessages(prev => [...prev, userMsg]);
    const messageToSend = currentMessage;
    setCurrentMessage('');
    setLoading(true);

    try {
      // REAL AGENT CALL: Send to Python Backend (Port 8001)
      const response = await fetch(`${API_BASE}/chat/traveler`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: messageToSend,
          flight_id: flightData.callsign || flightData.icao24,
          flight_id_type: flightData.callsign ? 'callsign' : 'icao24'
        })
      });

      const data = await response.json();
      
      setChatMessages(prev => [...prev, { 
        type: 'agent', 
        content: data.response
      }]);

    } catch (error) {
      console.error('Error sending message:', error);
      setChatMessages(prev => [...prev, { 
        type: 'agent', 
        content: 'Error: Could not connect to the Agent Server. Is python agent_server.py running?' 
      }]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'ops') {
      fetchOpsData();
    }
  }, [activeTab, selectedRegion]);

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900 p-6">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="bg-gradient-to-r from-violet-600/20 to-cyan-600/20 backdrop-blur-xl rounded-2xl p-6 mb-6 border border-violet-500/30 shadow-2xl shadow-violet-500/10">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className="p-3 bg-gradient-to-br from-cyan-400 to-violet-500 rounded-xl shadow-lg shadow-cyan-500/30">
                <Plane className="w-8 h-8 text-white" />
              </div>
              <div>
                <h1 className="text-3xl font-bold bg-gradient-to-r from-cyan-300 via-violet-300 to-fuchsia-300 bg-clip-text text-transparent">Airspace Copilot</h1>
                <p className="text-violet-300/80">Real-Time Flight Monitoring System</p>
              </div>
            </div>
            {lastUpdated && (
              <div className="flex items-center gap-2 px-4 py-2 bg-white/5 rounded-full border border-white/10">
                <Clock className="w-4 h-4 text-cyan-400" />
                <span className="text-sm text-violet-200">Last updated: {new Date(lastUpdated).toLocaleTimeString()}</span>
              </div>
            )}
          </div>
        </div>

        {/* Tabs */}
        <div className="flex gap-4 mb-6">
          <button
            onClick={() => setActiveTab('traveler')}
            className={`flex items-center gap-2 px-6 py-3 rounded-xl font-semibold transition-all duration-300 ${
              activeTab === 'traveler'
                ? 'bg-gradient-to-r from-cyan-500 to-violet-500 text-white shadow-lg shadow-violet-500/40 scale-105'
                : 'bg-white/5 text-violet-200 hover:bg-white/10 border border-white/10'
            }`}
          >
            <MessageSquare className="w-5 h-5" />
            Traveler Mode
          </button>
          <button
            onClick={() => setActiveTab('ops')}
            className={`flex items-center gap-2 px-6 py-3 rounded-xl font-semibold transition-all duration-300 ${
              activeTab === 'ops'
                ? 'bg-gradient-to-r from-cyan-500 to-violet-500 text-white shadow-lg shadow-violet-500/40 scale-105'
                : 'bg-white/5 text-violet-200 hover:bg-white/10 border border-white/10'
            }`}
          >
            <Activity className="w-5 h-5" />
            Operations Mode
          </button>
        </div>

        {/* Traveler Mode */}
        {activeTab === 'traveler' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Flight Tracker Input */}
            <div className="lg:col-span-1 bg-gradient-to-br from-slate-800/80 to-violet-900/40 backdrop-blur-xl rounded-2xl p-6 border border-violet-500/20 shadow-xl">
              <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
                <span className="p-2 bg-gradient-to-br from-cyan-500 to-violet-500 rounded-lg">
                  <Plane className="w-4 h-4 text-white" />
                </span>
                Track Your Flight
              </h2>
              
              <div className="space-y-4">
                <div>
                  <label className="text-sm text-violet-300 mb-2 block font-medium">Flight Identifier Type</label>
                  <select
                    value={flightIdType}
                    onChange={(e) => setFlightIdType(e.target.value)}
                    className="w-full px-4 py-3 bg-slate-800/50 border border-violet-500/30 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-cyan-400 focus:border-transparent transition-all [&>option]:text-black"
                  >
                    <option value="callsign">Callsign</option>
                    <option value="icao24">ICAO24</option>
                  </select>
                </div>

                <div>
                  <label className="text-sm text-violet-300 mb-2 block font-medium">
                    {flightIdType === 'callsign' ? 'Callsign (e.g., THY4KZ)' : 'ICAO24 (e.g., 4baa1a)'}
                  </label>
                  <input
                    type="text"
                    value={flightId}
                    onChange={(e) => setFlightId(e.target.value)}
                    placeholder={flightIdType === 'callsign' ? 'THY4KZ' : '4baa1a'}
                    className="w-full px-4 py-3 bg-slate-800/50 border border-violet-500/30 rounded-xl text-white placeholder-violet-400/50 focus:outline-none focus:ring-2 focus:ring-cyan-400 focus:border-transparent transition-all"
                  />
                </div>

                <button
                  onClick={trackFlight}
                  disabled={loading || !flightId.trim()}
                  className="w-full py-3 bg-gradient-to-r from-cyan-500 to-violet-500 hover:from-cyan-400 hover:to-violet-400 text-white font-semibold rounded-xl transition-all duration-300 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-lg shadow-violet-500/30 hover:shadow-violet-500/50 hover:scale-[1.02]"
                >
                  {loading ? <RefreshCw className="w-5 h-5 animate-spin" /> : <Plane className="w-5 h-5" />}
                  Track Flight
                </button>
              </div>

              {/* Flight Info */}
              {flightData && (
                <div className="mt-6 p-4 bg-gradient-to-br from-cyan-500/10 to-violet-500/10 rounded-xl border border-cyan-500/20">
                  <h3 className="font-bold text-cyan-300 mb-3 flex items-center gap-2">
                    <Activity className="w-4 h-4" />
                    Flight Information
                  </h3>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between items-center py-1 border-b border-white/5">
                      <span className="text-violet-300">Callsign:</span>
                      <span className="text-white font-semibold bg-violet-500/20 px-2 py-0.5 rounded">{flightData.callsign || 'N/A'}</span>
                    </div>
                    <div className="flex justify-between items-center py-1 border-b border-white/5">
                      <span className="text-violet-300">ICAO24:</span>
                      <span className="text-cyan-300 font-mono">{flightData.icao24}</span>
                    </div>
                    <div className="flex justify-between items-center py-1 border-b border-white/5">
                      <span className="text-violet-300">Altitude:</span>
                      <span className="text-white">{(flightData.baro_altitude || 0).toFixed(0)}m</span>
                    </div>
                    <div className="flex justify-between items-center py-1 border-b border-white/5">
                      <span className="text-violet-300">Speed:</span>
                      <span className="text-white">{(flightData.velocity_mps || 0).toFixed(1)} m/s</span>
                    </div>
                    <div className="flex justify-between items-center py-1">
                      <span className="text-violet-300">Position:</span>
                      <span className="text-white text-xs">
                        {flightData.latitude?.toFixed(2)}°, {flightData.longitude?.toFixed(2)}°
                      </span>
                    </div>
                    {flightData.anomaly_score > 0.3 && (
                      <div className="mt-3 p-3 bg-gradient-to-r from-amber-500/20 to-orange-500/20 border border-amber-500/30 rounded-lg">
                        <div className="flex items-start gap-2">
                          <AlertCircle className="w-4 h-4 text-amber-400 mt-0.5 flex-shrink-0" />
                          <div className="text-xs text-amber-200">
                            {flightData.anomaly_reasons.join(', ')}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Chat Interface */}
            <div className="lg:col-span-2 bg-gradient-to-br from-slate-800/80 to-violet-900/40 backdrop-blur-xl rounded-2xl p-6 border border-violet-500/20 shadow-xl flex flex-col h-[600px]">
              <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
                <span className="p-2 bg-gradient-to-br from-fuchsia-500 to-cyan-500 rounded-lg">
                  <MessageSquare className="w-4 h-4 text-white" />
                </span>
                Chat with Flight Assistant
              </h2>
              
              {/* Messages */}
              <div className="flex-1 overflow-y-auto space-y-3 mb-4 pr-2 scrollbar-thin scrollbar-thumb-violet-500/30 scrollbar-track-transparent">
                {chatMessages.length === 0 ? (
                  <div className="text-center text-violet-300/70 py-12">
                    <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-gradient-to-br from-violet-500/20 to-cyan-500/20 flex items-center justify-center">
                      <MessageSquare className="w-8 h-8 text-violet-400" />
                    </div>
                    <p className="text-lg font-medium text-violet-200">Track a flight to start chatting!</p>
                    <p className="text-sm mt-3 text-violet-400">Ask questions like:</p>
                    <div className="mt-3 space-y-2">
                      <p className="text-sm bg-white/5 px-4 py-2 rounded-full inline-block">"Where is my flight?"</p>
                      <p className="text-sm bg-white/5 px-4 py-2 rounded-full inline-block">"What's my current altitude?"</p>
                      <p className="text-sm bg-white/5 px-4 py-2 rounded-full inline-block">"Are there any issues nearby?"</p>
                    </div>
                  </div>
                ) : (
                  chatMessages.map((msg, idx) => (
                    <div
                      key={idx}
                      className={`p-4 rounded-2xl max-w-[85%] ${
                        msg.type === 'user'
                          ? 'bg-gradient-to-r from-cyan-500 to-violet-500 text-white ml-auto shadow-lg shadow-violet-500/20'
                          : msg.type === 'agent'
                          ? 'bg-slate-700/50 text-violet-100 mr-auto border border-violet-500/20'
                          : 'bg-gradient-to-r from-emerald-500/20 to-cyan-500/20 text-emerald-200 text-center text-sm w-full border border-emerald-500/30'
                      }`}
                    >
                      {msg.content}
                    </div>
                  ))
                )}
              </div>

              {/* Input */}
              <div className="flex gap-3">
                <input
                  type="text"
                  value={currentMessage}
                  onChange={(e) => setCurrentMessage(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && sendChatMessage()}
                  placeholder="Ask about your flight..."
                  disabled={!flightData || loading}
                  className="flex-1 px-5 py-4 bg-slate-800/50 border border-violet-500/30 rounded-xl text-white placeholder-violet-400/50 focus:outline-none focus:ring-2 focus:ring-cyan-400 focus:border-transparent disabled:opacity-50 transition-all"
                />
                <button
                  onClick={sendChatMessage}
                  disabled={!flightData || loading || !currentMessage.trim()}
                  className="px-6 py-4 bg-gradient-to-r from-cyan-500 to-violet-500 hover:from-cyan-400 hover:to-violet-400 text-white rounded-xl transition-all duration-300 disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-violet-500/30 hover:shadow-violet-500/50"
                >
                  <Send className="w-5 h-5" />
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Operations Mode */}
        {activeTab === 'ops' && (
          <div className="space-y-6">
            {/* Controls */}
            <div className="bg-gradient-to-br from-slate-800/80 to-violet-900/40 backdrop-blur-xl rounded-2xl p-6 border border-violet-500/20 shadow-xl">
              <div className="flex items-center gap-4">
                <div className="flex-1">
                  <label className="text-sm text-violet-300 mb-2 block font-medium">Select Region</label>
                  <select
                    value={selectedRegion}
                    onChange={(e) => setSelectedRegion(e.target.value)}
                    className="w-full px-4 py-3 bg-slate-800/50 border border-violet-500/30 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-cyan-400 focus:border-transparent transition-all [&>option]:text-black"
                  >
                    {regions.map(region => (
                      <option key={region} value={region}>{region.toUpperCase()}</option>
                    ))}
                  </select>
                </div>
                <button
                  onClick={fetchOpsData}
                  disabled={loading}
                  className="px-6 py-3 bg-gradient-to-r from-cyan-500 to-violet-500 hover:from-cyan-400 hover:to-violet-400 text-white font-semibold rounded-xl transition-all duration-300 disabled:opacity-50 flex items-center gap-2 mt-6 shadow-lg shadow-violet-500/30 hover:shadow-violet-500/50 hover:scale-[1.02]"
                >
                  <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
                  Refresh
                </button>
              </div>
            </div>

            {/* Summary */}
            {opsData && (
              <>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="bg-gradient-to-br from-cyan-500/20 to-blue-600/20 backdrop-blur-xl rounded-2xl p-6 border border-cyan-500/30 shadow-lg hover:shadow-cyan-500/20 transition-all hover:scale-[1.02]">
                    <div className="flex items-center gap-4">
                      <div className="p-3 bg-gradient-to-br from-cyan-500 to-blue-500 rounded-xl shadow-lg">
                        <Plane className="w-6 h-6 text-white" />
                      </div>
                      <div>
                        <p className="text-cyan-300 text-sm font-medium">Total Flights</p>
                        <p className="text-4xl font-bold text-white">{opsData.total_flights}</p>
                      </div>
                    </div>
                  </div>
                  <div className="bg-gradient-to-br from-amber-500/20 to-orange-600/20 backdrop-blur-xl rounded-2xl p-6 border border-amber-500/30 shadow-lg hover:shadow-amber-500/20 transition-all hover:scale-[1.02]">
                    <div className="flex items-center gap-4">
                      <div className="p-3 bg-gradient-to-br from-amber-500 to-orange-500 rounded-xl shadow-lg">
                        <AlertCircle className="w-6 h-6 text-white" />
                      </div>
                      <div>
                        <p className="text-amber-300 text-sm font-medium">Anomalous Flights</p>
                        <p className="text-4xl font-bold text-white">{opsData.anomalous_flights}</p>
                      </div>
                    </div>
                  </div>
                  <div className="bg-gradient-to-br from-emerald-500/20 to-teal-600/20 backdrop-blur-xl rounded-2xl p-6 border border-emerald-500/30 shadow-lg hover:shadow-emerald-500/20 transition-all hover:scale-[1.02]">
                    <div className="flex items-center gap-4">
                      <div className="p-3 bg-gradient-to-br from-emerald-500 to-teal-500 rounded-xl shadow-lg">
                        <MapPin className="w-6 h-6 text-white" />
                      </div>
                      <div>
                        <p className="text-emerald-300 text-sm font-medium">Region</p>
                        <p className="text-2xl font-bold text-white">{opsData.region_name.toUpperCase()}</p>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Flights Table */}
                <div className="bg-gradient-to-br from-slate-800/80 to-violet-900/40 backdrop-blur-xl rounded-2xl p-6 border border-violet-500/20 shadow-xl overflow-x-auto">
                  <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
                    <span className="p-2 bg-gradient-to-br from-violet-500 to-fuchsia-500 rounded-lg">
                      <Activity className="w-4 h-4 text-white" />
                    </span>
                    Active Flights
                  </h2>
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-violet-500/30">
                        <th className="text-left py-4 px-4 text-violet-300 font-semibold">Callsign</th>
                        <th className="text-left py-4 px-4 text-violet-300 font-semibold">ICAO24</th>
                        <th className="text-left py-4 px-4 text-violet-300 font-semibold">Country</th>
                        <th className="text-right py-4 px-4 text-violet-300 font-semibold">Altitude (m)</th>
                        <th className="text-right py-4 px-4 text-violet-300 font-semibold">Speed (m/s)</th>
                        <th className="text-left py-4 px-4 text-violet-300 font-semibold">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {opsData.flights.map((flight, idx) => (
                        <tr key={idx} className="border-b border-white/5 hover:bg-violet-500/10 transition-colors">
                          <td className="py-4 px-4 text-white font-semibold">{flight.callsign || 'N/A'}</td>
                          <td className="py-4 px-4 text-cyan-300 font-mono text-xs">{flight.icao24}</td>
                          <td className="py-4 px-4 text-violet-200">{flight.origin_country}</td>
                          <td className="py-4 px-4 text-right text-white">{(flight.baro_altitude || 0).toFixed(0)}</td>
                          <td className="py-4 px-4 text-right text-white">{(flight.velocity_mps || 0).toFixed(1)}</td>
                          <td className="py-4 px-4">
                            {flight.anomaly_score > 0.3 ? (
                              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gradient-to-r from-amber-500/20 to-orange-500/20 border border-amber-500/40 rounded-full text-amber-200 text-xs font-medium">
                                <AlertCircle className="w-3 h-3" />
                                Anomaly
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gradient-to-r from-emerald-500/20 to-teal-500/20 border border-emerald-500/40 rounded-full text-emerald-200 text-xs font-medium">
                                ✓ Normal
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default AirspaceCopilot;