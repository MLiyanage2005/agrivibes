"""Case 7: the language layer around ChatService. The agents stay in English and do not change."""

import logging

from agrivibe.models.chat import ChatResponse
from agrivibe.service.chatting import ChatService
from agrivibe.service.language import Translator, detect_language, numbers_missing

logger = logging.getLogger(__name__)

NOTE = "\n\n(The Sinhala translation changed a number or field ID, so this answer is in English.)"


class MultilingualChatService(ChatService):
    """A ChatService that answers Sinhala in Sinhala: translate in, run the agents, translate out, check numbers."""

    def __init__(self, orchestrator, translator: Translator, **kwargs):
        super().__init__(orchestrator, **kwargs)
        self.translator = translator

    async def chat(self, message: str, user_id: str, thread_id: str | None = None) -> ChatResponse:
        if detect_language(message) == "en":
            return await super().chat(message, user_id, thread_id)  # unchanged path, language="en"

        try:
            english = await self.translator.translate(message, "si", "en")
        except Exception:
            logger.exception("translating the question failed")
            english = message  # the agents still get the farmer's words; the answer stays in English
        reply = await super().chat(english, user_id, thread_id)

        try:
            sinhala = await self.translator.translate(reply.answer, "en", "si")
            lost = numbers_missing(reply.answer, sinhala)
        except Exception:
            logger.exception("translating the answer failed")
            sinhala, lost = "", ["translation failed"]

        if lost:  # never show a translation that changed a number or a field ID
            logger.warning("number check failed, missing %s", lost)
            return reply.model_copy(update={
                "message": message, "answer": reply.answer + NOTE, "language": "si", "translation": "english_fallback",
            })
        return reply.model_copy(update={
            "message": message, "answer": sinhala, "language": "si", "translation": "translated",
        })