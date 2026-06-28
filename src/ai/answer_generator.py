"""
answer_generator.py
===================

Turns a question (from Reddit or Quora) into a helpful, human-sounding DRAFT
answer using Claude (Anthropic's AI), via the official `anthropic` Python SDK.

Two modes, chosen automatically:

  1. If you have set ANTHROPIC_API_KEY in your .env, we ask Claude to write a
     genuinely helpful answer. The model used is `claude-opus-4-8` (Anthropic's
     most capable Opus model at the time of writing).

  2. If no API key is set, we fall back to a clearly-labelled TEMPLATE so the
     project still works end-to-end. You then write the answer yourself before
     approving the draft.

IMPORTANT: This only DRAFTS text. It never posts anything.
"""

from __future__ import annotations

from src.config import Config
from src.logger import get_logger

log = get_logger(__name__)

# The "system prompt" sets the rules Claude follows for every answer. We push
# hard for genuinely useful, honest, non-spammy contributions.
SYSTEM_PROMPT = """\
You are an expert assistant helping a {topic} professional draft helpful answers
to real questions asked on Reddit and Quora.

Write answers that a knowledgeable, generous human expert would write:
- Directly and specifically answer the question that was asked.
- Be genuinely useful and accurate. If you are unsure, say so plainly.
- Use a warm, plain, conversational tone. No corporate buzzwords or hype.
- Keep it focused: a few short paragraphs or a short list, not an essay.
- Do NOT include spam, link drops, or salesy self-promotion. No "DM me",
  no contact details, no marketing call-to-action.
- Do NOT pretend to have used a product or visited a place you haven't.
- Write only the answer text itself, ready to post. No preamble, no sign-off,
  no "Here is the answer".

This is a DRAFT for a human to review and edit before anything is posted.
"""


def _user_prompt(title: str, body: str) -> str:
    """Build the message describing the specific question to answer."""
    question = title
    if body and body.strip():
        question += "\n\n" + body.strip()
    return (
        "Please draft a helpful answer to this question:\n\n"
        f"---\n{question}\n---"
    )


def _template_answer(title: str, body: str) -> str:
    """A safe fallback when no AI key is configured. The user fills this in."""
    return (
        "[DRAFT TEMPLATE — no AI key set, so please write the answer yourself.]\n\n"
        f"Question: {title}\n\n"
        "Your helpful answer here. Aim for a few clear, genuinely useful "
        "paragraphs that directly address the question. Avoid anything salesy.\n\n"
        "(To enable automatic AI drafting, add ANTHROPIC_API_KEY to your .env file.)"
    )


class AnswerGenerator:
    def __init__(self, config: Config) -> None:
        self._config = config

    def generate(self, title: str, body: str = "") -> str:
        """
        Return a draft answer for the given question.

        Falls back to a template (and logs a note) if no API key is configured
        or if the API call fails for any reason — so a single bad request never
        crashes a whole research run.
        """
        if not self._config.anthropic_api_key:
            log.info("No ANTHROPIC_API_KEY set; using a template draft instead of AI.")
            return _template_answer(title, body)

        try:
            return self._generate_with_claude(title, body)
        except Exception as error:  # noqa: BLE001 - never let one answer kill the run
            log.error("AI answer generation failed (%s); using a template instead.", error)
            return _template_answer(title, body)

    def _generate_with_claude(self, title: str, body: str) -> str:
        """Call Claude to write the answer. Imported lazily so the project
        still imports when `anthropic` isn't installed yet."""
        import anthropic  # noqa: WPS433

        client = anthropic.Anthropic(api_key=self._config.anthropic_api_key)

        system = SYSTEM_PROMPT.format(topic=self._config.topic)

        log.info("Asking Claude (%s) to draft an answer...", self._config.ai_model)
        # Streaming protects against timeouts on longer answers; we then pull
        # the complete message back out with get_final_message().
        with client.messages.stream(
            model=self._config.ai_model,
            max_tokens=2000,
            thinking={"type": "adaptive"},
            output_config={"effort": self._config.ai_effort},
            system=system,
            messages=[{"role": "user", "content": _user_prompt(title, body)}],
        ) as stream:
            message = stream.get_final_message()

        # The response is a list of content blocks; we want the text block(s).
        answer = "".join(
            block.text for block in message.content if block.type == "text"
        ).strip()

        return answer or _template_answer(title, body)
