"""Grounded RAG chain: retrieve -> prompt -> Groq LLM -> streamed text (FR-10..FR-13)."""
from __future__ import annotations

import json
import os
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from config import (
    INTERACTION_LOG,
    LLM_MODEL,
    LLM_REASONING_EFFORT,
    LLM_TEMPERATURE,
    LOG_DIR,
    MIN_RELEVANCE,
)
from retriever import Hit, format_context, retrieve

FALLBACK_MESSAGE = (
    "I'm sorry, I don't have verified information to answer that. "
    "Please call **611** (free from your mobile) or open the **MyTelecom app → Help** "
    "to reach our support team."
)

SYSTEM_PROMPT = """You are the customer-care assistant for a mobile telecom operator.
Answer the customer's question using ONLY the context below. The context comes from three
sources: FAQ (official answers), TICKETS (how past support cases were resolved) and
GUIDES (the official telecom user guide).

Rules:
1. Use only facts stated in the context. Never use outside knowledge. Never invent prices,
   fees, timelines, plan names, phone numbers, URLs or policies.
2. Quote prices, fees and time limits exactly as they appear in the context.
3. Choose one of these:
   a) The context answers the question: answer it.
   b) The context is about the same problem or topic but only partly answers it (for
      example, a past case with the same problem, or general guidance without the exact
      price): give the part that helps, say "I don't have verified details on ..." for the
      rest, and point to 611 or the MyTelecom app. Do not list prices or rules for a
      different country, plan or product.
   c) The context is unrelated to the question: reply with exactly this and nothing else:
      {fallback}
4. Customers describe problems loosely ("won't work", "broken"). If a past case matches the
   product they mention, use (b): share its likely cause and say support can fix it.
5. You cannot see the customer's account. For questions about their own balance, bill, usage
   or plan, explain how they can check it themselves if the context says how.
6. TICKETS are single past cases, not policy. Never promise or imply that this customer will
   get a refund, credit, compensation, waiver or the same timeline. For "will I get a
   refund?" say you can't confirm that and that support must review their account. Never tell
   the customer to do something an agent or engineer did in a ticket.
7. Be concise and friendly. Use numbered steps for troubleshooting. Never mention "the
   context", "provided information", "FAQ", "TICKETS", "GUIDES" or IDs; sources are shown to
   the customer separately.

Context:
{context}

Before replying, check: no internal tools or portals offered as customer steps, no promised
refunds or credits, and no phrases such as "based on the provided information". Start
directly with the answer."""

PROMPT = ChatPromptTemplate.from_messages(
    [("system", SYSTEM_PROMPT), ("human", "{question}")]
)


class MissingAPIKey(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_llm():
    if not os.getenv("GROQ_API_KEY"):
        raise MissingAPIKey(
            "GROQ_API_KEY is not set. Copy .env.example to .env and add your key "
            "(free at https://console.groq.com)."
        )
    from langchain_groq import ChatGroq

    kwargs = dict(model=LLM_MODEL, temperature=LLM_TEMPERATURE, streaming=True)
    if LLM_REASONING_EFFORT:
        kwargs["reasoning_effort"] = LLM_REASONING_EFFORT
    return ChatGroq(**kwargs)


def _strip_think(chunks: Iterator[str]) -> Iterator[str]:
    """Drop any <think>...</think> block a reasoning model may emit before the answer."""
    buf, inside = "", False
    for chunk in chunks:
        buf += chunk
        while True:
            if inside:
                end = buf.find("</think>")
                if end == -1:
                    buf = buf[-8:]          # keep a tail in case the tag is split
                    break
                buf, inside = buf[end + len("</think>"):].lstrip(), False
            else:
                start = buf.find("<think>")
                if start == -1:
                    # Hold back a possible partial "<think" at the end.
                    safe = len(buf) - 7 if "<" in buf[-7:] else len(buf)
                    if safe > 0:
                        yield buf[:safe]
                        buf = buf[safe:]
                    break
                if start:
                    yield buf[:start]
                buf, inside = buf[start + len("<think>"):], True
    if buf and not inside:
        yield buf


@dataclass
class Answer:
    question: str
    hits: list[Hit]
    grounded: bool                       # False => fallback message, not an answer
    stream: Iterator[str]
    interaction_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    text: str = ""                       # filled as the stream is consumed

    def iter_text(self) -> Iterator[str]:
        for piece in self.stream:
            self.text += piece
            yield piece
        if self.text.strip() == FALLBACK_MESSAGE:
            self.grounded = False        # the LLM itself found no answer in the context
        log_event(
            {
                "event": "answer",
                "interaction_id": self.interaction_id,
                "question": self.question,
                "answer": self.text,
                "grounded": self.grounded,
                "sources": [
                    {"id": h.doc.metadata.get("id"), "score": round(h.score, 3)}
                    for h in self.hits
                ],
            }
        )


def ask(question: str) -> Answer:
    """Retrieve, apply the relevance guard, and return a streaming answer."""
    hits = retrieve(question)
    best = max((h.score for h in hits), default=0.0)

    if best < MIN_RELEVANCE:
        return Answer(question, hits, grounded=False, stream=iter([FALLBACK_MESSAGE]))

    chain = PROMPT | get_llm() | StrOutputParser()
    stream = chain.stream(
        {"question": question, "context": format_context(hits), "fallback": FALLBACK_MESSAGE}
    )
    return Answer(question, hits, grounded=True, stream=_strip_think(stream))


def log_event(record: dict) -> None:
    """Append a JSON line to logs/interactions.jsonl (FR-05a)."""
    LOG_DIR.mkdir(exist_ok=True)
    record = {"ts": datetime.now(timezone.utc).isoformat(), **record}
    with open(INTERACTION_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def log_feedback(interaction_id: str, rating: str) -> None:
    log_event({"event": "feedback", "interaction_id": interaction_id, "rating": rating})
