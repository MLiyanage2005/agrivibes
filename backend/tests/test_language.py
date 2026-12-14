"""Case 7: Sinhala in and out around the unchanged English agents."""

import asyncio

from langchain_core.messages import AIMessage, HumanMessage

from agrivibe.dependencies import get_chat_service
from agrivibe.main import app
from agrivibe.service.language import detect_language, load_glossary, numbers_missing
from agrivibe.service.multilingual import MultilingualChatService
from tests.test_chat import FIELD_STATE, use_orchestrator

SINHALA_Q = "මගේ SL-PADDY-MINNERIYA කුඹුර අසනීපද?"  # "Is my Minneriya field stressed?"


class FakeTranslator:
    """Records what it is asked and answers from a script, so no model is called."""

    def __init__(self, to_english: str, to_sinhala: str):
        self.to_english, self.to_sinhala, self.calls = to_english, to_sinhala, []

    async def translate(self, text, source, target):
        self.calls.append((source, target, text))
        return self.to_english if target == "en" else self.to_sinhala


def use_multilingual(vector_store, translator):
    agent, models = use_orchestrator(vector_store, **FIELD_STATE)
    service = MultilingualChatService(agent, translator)
    app.dependency_overrides[get_chat_service] = lambda: service
    return models


def test_detects_sinhala_english_and_mixed():
    assert detect_language("Is my Minneriya field stressed?") == "en"
    assert detect_language(SINHALA_Q) == "si"
    assert detect_language("මගේ Minneriya field එකට rain ද?") == "si"  # mixed, mostly Sinhala
    assert detect_language("Minneriya field rain ok? ද") == "en"  # one Sinhala letter: unsure -> English
    assert detect_language("12345") == "en"  # no letters: unsure -> English


def test_number_check_finds_a_changed_number():
    english = "Expect 20 mm of rain on SL-PADDY-MINNERIYA."
    assert numbers_missing(english, "SL-PADDY-MINNERIYA කුඹුරට 20 mm වැස්ස.") == []
    assert numbers_missing(english, "SL-PADDY-MINNERIYA කුඹුරට 25 mm වැස්ස.") == ["20"]


def test_glossary_has_ten_editable_terms():
    assert len(load_glossary()) == 10


def test_sinhala_question_runs_the_same_agents_and_answers_in_sinhala(client, vector_store):
    english_answer = FIELD_STATE["orchestrator"][-1].content  # what the scripted orchestrator replies
    translator = FakeTranslator("Is my SL-PADDY-MINNERIYA field stressed?", "ඔබේ කුඹුර දෙසතියකින් අඩුවෙන් කොළ පාටයි.")
    use_multilingual(vector_store, translator)

    body = client.post("/chat", json={"message": SINHALA_Q, "user_id": "farmer-001"}).json()

    assert body["tools_called"] == ["save_requirements", "ask_farm_context_agent", "ask_weather_agent"]
    assert body["language"] == "si" and body["translation"] == "translated"
    assert body["answer"] == "ඔබේ කුඹුර දෙසතියකින් අඩුවෙන් කොළ පාටයි."
    assert body["message"] == SINHALA_Q  # the farmer's own words, not the translation
    assert translator.calls[1] == ("en", "si", english_answer)


class FixedOrchestrator:
    """Stands in for the agents: always answers with one English sentence."""

    def __init__(self, answer: str):
        self.answer = answer

    async def ainvoke(self, state, config=None, **kwargs):
        return {"messages": [HumanMessage(state["messages"][0]["content"]), AIMessage(self.answer)]}


def test_a_translation_that_changes_a_number_falls_back_to_english():
    # The spec's case: a fake translator turns "20 mm" into "25 mm".
    translator = FakeTranslator("Will it rain on my field?", "ඔබේ කුඹුරට 25 mm වැස්සක් එයි.")
    service = MultilingualChatService(FixedOrchestrator("Expect 20 mm of rain."), translator)

    reply = asyncio.run(service.chat("මගේ කුඹුරට වැස්ස එයිද?", "farmer-001"))

    assert reply.language == "si" and reply.translation == "english_fallback"
    assert reply.answer.startswith("Expect 20 mm of rain.") and "English" in reply.answer


def test_a_failed_translator_falls_back_to_english():
    class BrokenTranslator:
        async def translate(self, text, source, target):
            raise RuntimeError("translator down")

    service = MultilingualChatService(FixedOrchestrator("Expect 20 mm of rain."), BrokenTranslator())

    reply = asyncio.run(service.chat("මගේ කුඹුරට වැස්ස එයිද?", "farmer-001"))

    assert reply.translation == "english_fallback" and reply.answer.startswith("Expect 20 mm")


def test_english_question_is_not_translated(client, vector_store):
    translator = FakeTranslator("unused", "unused")
    use_multilingual(vector_store, translator)

    body = client.post("/chat", json={"message": "Is my Minneriya field stressed?", "user_id": "farmer-001"}).json()

    assert body["language"] == "en" and body["translation"] == "none"
    assert translator.calls == []