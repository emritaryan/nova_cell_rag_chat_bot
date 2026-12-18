"""Streamlit chat UI.  Run:  streamlit run app.py"""
from __future__ import annotations

import streamlit as st
from groq import RateLimitError

from rag import MissingAPIKey, ask, get_llm, log_feedback
from retriever import Hit, KnowledgeBaseEmpty, retrieve

SAMPLE_QUESTIONS = [
    "Why is my mobile internet so slow?",
    "Why is my bill higher than usual?",
    "My new SIM isn't activating, what should I do?",
    "How do I activate international roaming?",
    "What are the roaming charges in the EU?",
    "My calls keep dropping. What should I do?",
    "How do I set up autopay?",
    "What's my current data balance?",
]

SOURCE_ICONS = {"FAQ": "📘", "TICKET": "🎫", "GUIDE": "📄"}

st.set_page_config(page_title="Telecom Support Assistant", page_icon="📶", layout="centered")


@st.cache_resource(show_spinner="Starting the assistant…")
def warm_up() -> bool:
    """Load models and clients at startup so the first question isn't slow (NFR-01)."""
    retrieve("warm up")          # loads the embedding model and opens the vector store
    get_llm()                    # imports the Groq client
    return True


def init_state() -> None:
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("pending", None)


def serialize_sources(hits: list[Hit]) -> list[dict]:
    return [
        {
            "source": h.doc.metadata.get("source", h.label),
            "id": h.doc.metadata.get("id", "?"),
            "title": h.doc.metadata.get("title", ""),
            "score": h.score,
            "text": h.doc.page_content,
        }
        for h in sorted(hits, key=lambda h: h.score, reverse=True)
    ]


def render_sources(sources: list[dict], grounded: bool) -> None:
    """FR-13a: expandable list of every retrieved document."""
    if not sources:
        return
    label = f"Sources ({len(sources)})" if grounded else f"Closest matches ({len(sources)}), no answer found"
    with st.expander(label):
        for s in sources:
            icon = SOURCE_ICONS.get(s["source"], "•")
            st.markdown(f"**{icon} {s['source']} · {s['id']}** — {s['title']}  \n"
                        f"<small>relevance {s['score']:.2f}</small>", unsafe_allow_html=True)
            st.caption(s["text"])


def on_feedback(interaction_id: str, key: str) -> None:
    value = st.session_state.get(key)
    if value is not None:
        log_feedback(interaction_id, "up" if value == 1 else "down")


def render_feedback(msg: dict) -> None:
    """FR-05a: thumbs up/down on every assistant answer."""
    if not msg.get("id"):
        return
    key = f"fb_{msg['id']}"
    st.feedback("thumbs", key=key, on_change=on_feedback, args=(msg["id"], key))


def answer(question: str) -> None:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching support knowledge…"):
                result = ask(question)
            text = st.write_stream(result.iter_text())            # FR-05
        except (MissingAPIKey, KnowledgeBaseEmpty) as e:
            st.error(str(e))
            st.session_state.messages.append({"role": "assistant", "content": f"⚠️ {e}"})
            return
        except RateLimitError:
            msg = "⚠️ The assistant is very busy right now. Please try again in a minute, or call 611."
            st.error(msg)
            st.session_state.messages.append({"role": "assistant", "content": msg})
            return
        except Exception as e:  # network / API errors: never show a half answer as fact
            msg = f"⚠️ Sorry, something went wrong reaching the assistant ({type(e).__name__}). Please try again or call 611."
            st.error(msg)
            st.session_state.messages.append({"role": "assistant", "content": msg})
            return

        msg = {
            "role": "assistant",
            "content": text if isinstance(text, str) else result.text,
            "sources": serialize_sources(result.hits),
            "grounded": result.grounded,
            "id": result.interaction_id,
        }
        st.session_state.messages.append(msg)
        render_sources(msg["sources"], msg["grounded"])
        render_feedback(msg)


def main() -> None:
    try:
        warm_up()
    except (MissingAPIKey, KnowledgeBaseEmpty) as e:
        st.error(f"Setup needed: {e}")
        st.stop()
    init_state()

    with st.sidebar:
        st.header("📶 Support Assistant")
        st.caption("Answers come only from our FAQ, resolved support cases and the official "
                   "user guide. I can't see your account.")
        st.subheader("Try a question")
        for q in SAMPLE_QUESTIONS:                                # FR-02
            if st.button(q, use_container_width=True):
                st.session_state.pending = q
        st.divider()
        if st.button("🗑️ Clear conversation", use_container_width=True):   # FR-04
            st.session_state.messages = []
            st.session_state.pending = None
            st.rerun()

    st.title("How can we help?")
    st.caption("You're chatting with an AI assistant. For account-specific help, call 611.")

    for msg in st.session_state.messages:          # FR-03
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                render_sources(msg.get("sources", []), msg.get("grounded", True))
                render_feedback(msg)

    typed = st.chat_input("Ask about data, billing, SIM, roaming, calls…")   # FR-01
    question = typed or st.session_state.pending
    st.session_state.pending = None
    if question and question.strip():
        answer(question.strip())


main()
