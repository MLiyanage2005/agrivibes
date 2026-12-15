# Extension design note

**Author:** Maneth Mihisara Liyanage  
**Programme:** STEM-Link AI Engineer 3.0, AI Engineer Program (Extension Sprint)  
**Repository:** https://github.com/MLiyanage2005/agrivibes  
**Deployed system:** http://32.236.195.103:7860

AgriVibe was extended with two cases: **Case 1, The Fifth Specialist** (a Market Agent on its own MCP server) and **Case 7, Language Layer** (Sinhala questions and answers around the English agents).

---

## Case 1: The Fifth Specialist

### Problem
Farmers ask "Should I sell my rice now or wait?", and no agent could see market prices. Any number the model gave would have been invented.

### Design
```
farmer → orchestrator ──ask_market_agent──► MarketSpecialist ──► Market Agent (LLM) ──MCP──► market-mcp
                                                │                                             (2 tools, made-up data)
                                                └─ no successful tool reply → "Price information is unavailable"
```
- **`market-mcp/`**: its own FastMCP server and compose service (port 8002, internal only). Two read-only tools: `get_market_price(variety, week)` and `get_guaranteed_price(variety)`. The data is a 12-row file (2 varieties × 6 weeks, LKR per kg) labelled **MADE-UP DATA**; the label is sent with every reply. `PriceBook` (plain Python) holds the lookups; `server.py` is a thin MCP layer, so the data source can be swapped without changing the tools.
- **Loading (`core/mcp.py`)**: `read_server()` is shared by FieldSat and the market, so both load the same way. The policies differ: FieldSat is required (the app refuses to start), the market is optional (`load_market` logs a warning and returns `None`).
- **`MarketSpecialist`** (`agents/market/agent.py`): wraps the Market Agent and always returns a `Finding`. It retries the server if it was down at startup, and it discards the model's text whenever no market tool call succeeded, so **a price can only come from a tool reply**.
- **Routing (orchestrator prompt + tool docstring)**: a price question → `ask_market_agent` only, no field needed; selling → market and weather, then advisory; every other question routes as before. The market finding lands in central memory under `market`, so the Advisory Agent cites it as `(market)`.

### Where it plugs in
`compose.yaml` (new `market` service, `MARKET_URL` for the backend), `config.py` (`market_url`), `core/mcp.py`, `main.py` (lifespan), `dependencies.py`, `agents/market/`, `agents/orchestrator/{tools,agent,prompts}.py`, `agents/advisory/prompts.py`, `evals/harness.py`, `tests/fakes.py`.

### Alternatives considered
| Alternative | Why rejected |
|---|---|
| A live price source (CBSL daily report, HARTI bulletin, World Bank RTFP) | PDFs or monthly modelled data, no API; would make tests and the eval gate non-deterministic. The spec asks for a made-up file. |
| Backend `depends_on: market` | Stopping the market would stop the whole app. The market is optional evidence. |
| Rely on the prompt alone ("never invent a price") | Not a guarantee. The code check in `MarketSpecialist` is. |
| Drop `ask_market_agent` when the server is down | The model would answer price questions with nothing to call and might invent a number. |

### Trade-offs
- Routing is in prompt wording, so it is flexible but not guaranteed; golden items check the trajectory on every PR.
- The market agent costs one extra LLM run per price question.
- The fake market in `tests/fakes.py` duplicates the 12 rows, because the backend may not import another service's code.

### Known limitation
"latest" and "previous" mean the newest weeks **in the file**, not the calendar. A question asked in January still gets the 2026-W50 price; the answer names the week, so it stays honest, but it is stale.

---

## Case 7: Language Layer (Sinhala)

### Problem
Many farmers write in Sinhala, often mixed with English, while the agents and documents are in English.

### Design
```
message → detect_language ──"en"──► ChatService.chat (unchanged)
                          └─"si"──► translate si→en → ChatService.chat → translate en→si
                                     → numbers_missing(english, sinhala)?
                                         none  → Sinhala answer      (translation="translated")
                                         some  → English + a note    (translation="english_fallback")
```
- **Detection** (`service/language.py`): by Unicode script, no model call. Sinhala if at least 20% of the letters are in the Sinhala block (U+0D80–U+0DFF), otherwise English, the safe default when unsure.
- **Translation**: `LlmTranslator` uses the chat model with a prompt that keeps numbers, units, weeks, field IDs and citation ids unchanged, plus the **editable 10-term glossary** in `service/glossary.json`.
- **Number check**: every number and field ID in the English answer must appear in the translation; otherwise the farmer gets the English answer with a short note. A translator error falls back the same way.
- **Wiring**: `MultilingualChatService` subclasses `ChatService` and overrides `chat()`. The agents, the routing and Case 1 are unchanged. `/chat` returns `language` (`en`/`si`) and `translation` (`none`/`translated`/`english_fallback`).

### Where it plugs in
`service/language.py`, `service/multilingual.py`, `service/glossary.json`, `models/chat.py` (two new response fields), `dependencies.py` and `evals/harness.py` (build `MultilingualChatService`).

### Alternatives considered
| Alternative | Why rejected |
|---|---|
| An LLM to detect the language | Costs a call per message and can be wrong; script detection is free and deterministic. |
| Let the agents answer in Sinhala directly | Every prompt and the eval rubrics would change; the citation and number guarantees would be harder to check. Kept as stretch. |
| Translate the documents | Large and out of scope; the agents and corpus stay English. |

### Trade-offs
Two extra model calls per Sinhala turn (in and out), so Sinhala answers are slower and cost more. Translator calls are not inside the Langfuse turn trace.

### Known limitation
Detection is by script only, so **Singlish** (Sinhala typed in English letters, "mage kumbura") is treated as English. The number check catches changed numbers and field IDs, not changed meaning: a translation that turned "spray" into "do not spray" would pass.
