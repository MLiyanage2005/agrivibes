# Architecture of the extended AgriVibe

**Author:** Maneth Mihisara Liyanage  
**Programme:** STEM-Link AI Engineer 3.0, AI Engineer Program (Extension Sprint)  
**Repository:** https://github.com/MLiyanage2005/agrivibes  
**Deployed system:** http://32.236.195.103:7860

```mermaid
flowchart TB
    F([Farmer]) -->|English or Sinhala| UI[Gradio frontend :7860 public]
    UI -->|HTTP /chat| LANG[MultilingualChatService<br/>Case 7: detect, translate, number check]
    LANG -->|English| ORC[Orchestrator agent]
    ORC <--> MEM[(Central memory<br/>requirements, findings, saved field)]
    ORC -->|ask_weather_agent| WX[Weather Agent]
    ORC -->|ask_farm_context_agent| FC[Farm Context Agent]
    ORC -->|ask_knowledge_agent| KN[Agri Knowledge Agent<br/>FieldOracle]
    ORC -->|ask_market_agent| MK[Market Agent<br/>Case 1, via MarketSpecialist]
    ORC -->|ask_advisory_agent| ADV[Advisory Agent]
    WX -->|MCP| FS[FieldSat MCP :8001]
    FC -->|MCP| FS
    MK -->|MCP| MS[market-mcp :8002<br/>made-up prices]
    FS --> OM[Open-Meteo]
    FS --> COP[Copernicus Sentinel-2]
    KN -->|search + rerank| PC[(Pinecone)]
    LANG -.->|trace per turn| LF[Langfuse]
```

Only the frontend port is published. The backend, FieldSat and market-mcp are reachable inside the Compose network only.
