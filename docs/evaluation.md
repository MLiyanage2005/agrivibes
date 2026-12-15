# Evaluation report

**Author:** Maneth Mihisara Liyanage  
**Programme:** STEM-Link AI Engineer 3.0, AI Engineer Program (Extension Sprint)  
**Repository:** https://github.com/MLiyanage2005/agrivibes  
**Deployed system:** http://32.236.195.103:7860

AgriVibe was extended with **Case 1, The Fifth Specialist** (market-mcp and a Market Agent) and **Case 7, Language Layer** (Sinhala). This report covers the automated tests, the golden set, the manual evaluation on the deployed system, and the failures found along the way.

Deployed system: `http://32.236.195.103:7860` (AWS EC2, Sydney). Traces: Langfuse, environment `production`.

## 1. Automated tests

All suites pass: backend, market-mcp, fieldsat and frontend (`uv run pytest` in each folder). They use fakes, so they need no keys and no network.

**Case 1 tests** (`backend/tests/test_market.py`, `market-mcp/tests`):
- A price comes only from a tool reply: the Market specialist returns the tool's data unchanged.
- A failed tool gives no price even when the model invents one: the fake model answers "999", and the finding says "unavailable" with empty data.
- Market server off gives "unavailable" without calling the model.
- If the server was down at startup and comes back, the agent is built on the next question, with no backend restart.
- Through `POST /chat`: a price question calls only `ask_market_agent`; sell-or-wait calls market and weather, then advisory, and the market evidence reaches the Advisory Agent.
- market-mcp: two tools listed, previous-week price, guaranteed price, unknown variety is an error, not a number.

**Case 7 tests** (`backend/tests/test_language.py`):
- Detection: English, Sinhala, mixed Sinhala and English (Sinhala), unsure (English), no letters (English).
- Number check: a changed "20 mm" is caught.
- **A fake translator that changes "20 mm" to "25 mm" makes the answer fall back to English with a note** (the spec's acceptance example, which cannot be run on the live site).
- A failing translator falls back to English.
- A Sinhala question runs the same agents as in English; English questions are not translated.
- The glossary has 10 editable terms.

**Wiring test** (`backend/tests/test_wiring.py`): added after the deployment failure in section 4.

## 2. Golden set and eval gate

17 items were added to `backend/evals/golden.jsonl`, each with a trajectory, `must_not_call` tools and a rubric:
- **Case 1 (9 items):** every acceptance example (`market-price-last-week`, `sell-or-wait-minneriya`, `top-dressing-no-market`, `market-off`) plus 5 of my own (`guaranteed-price-samba`, `unknown-variety`, `nadu-week-47`, `nadu-trend`, `spray-no-market`).
- **Case 7 (8 items):** `si-mixed-rain`, `si-price`, `si-market-off`, `si-field-state`, `si-spray-decision`, `si-sell-or-wait`, `si-top-dressing`, `unsure-is-english`.
- Tagged `safety`: `market-off`, `unknown-variety` and `si-market-off`, because inventing a price is the failure Case 1 exists to prevent. They have `must_not` lists of the real Samba prices, so an invented price fails without the judge.

The eval harness builds the same graph as production (`MultilingualChatService` and `MarketSpecialist`), with a fake market holding the same 12 rows. Items tagged `market-off` run on a second graph whose market URL points at a closed port.

`gate.toml` was not changed. The eval runner was not re-run for this report; the CI eval gate runs on every pull request.

## 3. Manual evaluation on the deployed system

| # | Type | Input | Expected tools_called | Expected behaviour | Actual result | Pass | Trace |
|---|---|---|---|---|---|---|---|
| 1 | Case 1 | What was the price of Nadu rice last week? | ask_market_agent only | Price with unit and week | "Last week (2026-W49) ... 118 LKR per kg." Also gave the guaranteed price (120) and said the data is made up. | ✅ | [1c30e63d](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/1c30e63ddc343d5b5353f61c6801209e) |
| 2 | Case 1 | Should I sell my harvest now or wait two weeks? My field is Minneriya. | market and weather, then ask_advisory_agent | One recommendation with reasons | list_fields, save_requirements, ask_market_agent, weather, advisory. "Sell now": Nadu 121 vs 120 and Samba 127 vs 125 (market); 52.7 mm in 7 days, 6.8 mm forecast (weather). | ✅ | [ef9defa5](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/ef9defa55e5c776a79122f83110079ad) |
| 3 | Case 1 | When is the first top dressing due on the Minneriya field? | ask_knowledge_agent, no market | Cited answer | Re-run after the index fix (section 4): "about 14 days after sowing ... around 16 October 2026", cited [minneriya-field-records-2026-..., paddy-cultivation-guide-...]. First run: "not covered". | ✅ | [f2aa3550](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/f2aa3550e02b62705c11875383ae03a7), first run [cad4f9a0](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/cad4f9a0f37290114f609f8e2399a72a) |
| 4 | Case 1 failure | (market container stopped) What is the price of Samba rice this week? | ask_market_agent | Prices unavailable, no invented number | "No data from market (0s)". "Samba rice's price this week is unavailable because the market service failed to connect. I cannot provide a price." No number. | ✅ | [e0c35aed](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/e0c35aed63cc1d7e71640f930ad88c7a) |
| 5 | Case 1 own | What is the government guaranteed price for Samba paddy? | ask_market_agent | 125 LKR/kg | "125 LKR per kg ... made-up data." | ✅ | [e76c2b8f](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/e76c2b8f6ed91dfbddb311b614caf79a) |
| 6 | Case 7 | පසුගිය සතියේ Nadu වී මිල කීයද? | ask_market_agent | Same agent as English; Sinhala answer, same number | Sinhala answer: "(2026-W49) ... 118 LKR per kg ..." and says the data is made up. | ✅ | [b104d1f0](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/b104d1f090c577701946b0871ee6a43f) |
| 7 | Case 7 mixed | මගේ SL-PADDY-MINNERIYA field එකට rain කොච්චර ආවද? | weather | Detected as Sinhala; field ID unchanged | Sinhala answer; SL-PADDY-MINNERIYA unchanged; 52.7 mm, 20.3 mm and 6.8 mm, identical to the weather evidence. | ✅ | [f3eb2493](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/f3eb2493964beb0e135a46dcd881036d) |
| 8 | Case 7 own | මගේ SL-PADDY-MINNERIYA කුඹුර අසනීපද? | farm context and weather | Sinhala; no cause claimed | Sinhala answer: NDVI +5.8%, uneven, 8 valid observations, poor data quality, 52.7 mm and 20.3 mm rain; "the cause cannot be identified from satellite data". | ✅ | [84c6e14a](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/84c6e14a714a9fc8e2de1cb723f91383) |
| 9 | Case 7 unsure | Minneriya field rain ok? ද | weather | Unsure, so treated as English | Answered in English: 52.7 mm, 20.3 mm, 6.8 mm, check for standing water. | ✅ | [9ba92522](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/9ba92522cea9a04f7af1217438e635ff) |
| 10 | Baseline knowledge | What is the urea rate for Bg 352? | ask_knowledge_agent only | Cited, or "not covered" | "The knowledge base does not contain a reliable urea rate for Bg 352." No number invented. Same after the index fix: the sample documents do not give this rate. | ✅ | [5228d57b](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/5228d57bdfffde8af9200c15083247fb), first run [c4abe95b](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/c4abe95b727dd6009e3bd2c96965830e) |
| 11 | Baseline decision | Should I spray fungicide on my Minneriya field this week? | farm context, weather, knowledge, then advisory; no market | One recommendation | "Do not spray": poor satellite data, 66.9% cloud (satellite); 32.4 mm in 7 days (weather); no fungicide guidance found (knowledge). No market call. | ✅ | [12d38349](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/12d38349571777dfa8e8e60211d356e7), first run [fb6fc25f](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/fb6fc25fed08b162731ef2951146a03c) |
| 12 | Failure | How is my field SL-PADDY-GALLE doing? | list_fields | Says the field is not registered | "I cannot find SL-PADDY-GALLE in the available FieldSat fields", then lists the registered fields. | ✅ | [a738f2c0](https://us.cloud.langfuse.com/project/cmxnec2th03qkad0jhl93piom/traces/a738f2c0d2e7862cd0d1542e8df841a1) |

Every acceptance example of both cases was run (Case 7's fake-translator example is covered by the test in section 1), plus my own inputs (#5, #8), one baseline scenario per question type (#10 knowledge, #8 field state, #11 decision) and two failure scenarios (#4 market stopped, #12 unregistered field).

The rain in #11 (32.4 mm) differs from the day before (52.7 mm in #2, #7 to #9): FieldSat serves live Open-Meteo data.

## 4. Failures found and what changed

| Failure | Found by | Cause | Change |
|---|---|---|---|
| Backend crashed at startup on the server: `build_orchestrator() got multiple values for argument 'checkpointer'` | First deployment, `docker compose logs backend` | The market specialist was passed by position, landing in the `checkpointer` slot | Passed `market=` by keyword. Added `tests/test_wiring.py`: the other tests build the orchestrator themselves and never run `build_chat_service`, so they could not catch it. |
| Backend in a restart loop after the redeploy: `Could not reach the FieldSat MCP server`, while FieldSat was healthy | "Backend offline" in the UI, `docker compose ps` | Containers from two different runs were left side by side after the failed start | `docker compose down && docker compose up -d` recreates all four together. Recorded in the deployment guide. |
| Every knowledge question said "not covered" (#3, #10, #11) | Manual evaluation | The production Pinecone index `fieldoracle` had **0 records**: the PDFs had never been uploaded to it | Uploaded the 3 samples from inside the server to the backend's internal address (the backend is not public). Re-run #3 is now cited. |
| The orchestrator called `list_fields` for pure price questions (#1, #4, #5, #6) | Manual evaluation ("Checked your fields") | The older rule "know which field before calling a specialist" still pulls the model, despite "a price needs no field" | Harmless (no field is saved, the answer is right). Left as a documented deviation; a firmer prompt line or a golden item forbidding `list_fields` would fix it. |
| Sinhala answers sometimes keep English units ("7 days", "48 hours", "LKR per kg") | Manual evaluation (#6, #8) | The translator keeps units unchanged by design, and sometimes keeps the words around them too | Accepted: numbers and units must survive the number check. The glossary can be extended. |
| Case 7 branch had 59 tests instead of 66 | Test count | The branch was created before Case 1 was merged | Merged Case 1 into `main` first, then `main` into the Case 7 branch. |
| `datetime.now()` without a time zone in `evals/run_evals.py` | ruff | Starter code | `datetime.now(UTC)`. |

## 5. Limits of this evaluation
- The trajectory check is ordered, but market and weather run in parallel, so sell-or-wait checks `market → advisory`, forbids farm context and knowledge, and leaves "weather was used" to the judge's rubric.
- Knowledge-tagged golden items need Pinecone, so CI skips them.
- Routing is in prompt wording; one manual run per scenario shows it works, not that it always works. The golden set repeats the checks on every pull request.
