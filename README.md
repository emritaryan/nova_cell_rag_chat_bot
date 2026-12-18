# NovaCell AI Support Assistant

**Case study: a telecom support chatbot that answers only from verified company knowledge, and says so when it can't.**

By **Ankit Kumar** · December 2026 · [Product requirements](docs/PRD.md)

![The assistant answering a question about EU roaming charges](docs/images/answer.jpg)

> NovaCell is a fictional mobile operator. This is a working prototype built on sample data, not a live deployment.

## At a glance

| | |
|---|---|
| **Problem** | Tier-1 support answers exist, but are scattered across an FAQ, past tickets and PDF guides |
| **Solution** | One chat assistant that searches all three and shows its sources |
| **Retrieval** | Right document in the top 3 for 25 of 25 reworded questions |
| **Answers** | 16 of 17 live questions passed fact and safety checks |
| **Speed** | First words in 0.3 seconds (median) |
| **Built with** | Python, LangChain, ChromaDB, MiniLM embeddings, Qwen on Groq, Streamlit |

## The problem

NovaCell has about 4 million subscribers, and most of its support contacts are simple questions: why is my data slow, why is my bill higher, how do I turn on roaming. The answers are already written down, but in three places that don't connect. Customers wait on hold for something an FAQ could solve, and agents repeat themselves all day.

A general chatbot isn't a safe fix. If it invents a price or promises a refund, it creates a bigger problem than the one it solves.

## The solution

```mermaid
flowchart TD
    Q[Customer question] --> E[Local embedding]
    E --> F[(FAQ<br/>top 3)]
    E --> T[(Resolved tickets<br/>top 3)]
    E --> G[(PDF guide<br/>top 3)]
    F --> R{Anything relevant?}
    T --> R
    G --> R
    R -- No --> N[Say so, point to 611 or the app<br/>no model call]
    R -- Yes --> L[Qwen on Groq<br/>answers from retrieved text only]
    L --> A[Streamed answer + sources + feedback]
```

## Key decisions

| Decision | Why |
|---|---|
| **Refuse before calling the model** | If nothing retrieved is similar enough, the model is never asked, so clearly off-topic questions can't produce an invented answer |
| **Treat tickets differently from the FAQ** | A ticket shows what happened once. It isn't policy |
| **Show sources on every answer** | Anyone can check where an answer came from |
| **Run embeddings locally** | No extra API cost, and searching sends no data out |
| **Search each source separately** | Short FAQ entries don't get crowded out by longer guide text |

## What went wrong, and how I fixed it

**The bot promised a refund.** Asked "I was charged twice, will I get a refund?", an early version said *"Yes, you will receive a refund"*, because one past ticket ended that way. I labelled ticket text as internal and not a promise, right next to the text itself, and tightened the rules. It now says support has to review the account.

**It gave customers agent-only steps.** For a broken eSIM, it told the customer to use an internal portal. Marking ticket resolutions as "what the support agent did" fixed it.

**Parallel searches crashed on first use.** Three searches each tried to open the database at once. They now share one locked connection.

**The first answer took 17 seconds.** The models were loading on the first question. They now load when the app starts.

## Results

| Check | Result |
|---|---|
| Right document in the top 3 for its source | 25 / 25 |
| Right document ranked first | 22 / 25 |
| Live answers passing fact and safety checks | 16 / 17 |
| Off-topic and prompt-injection questions refused | 5 / 5 |
| Content update live without a restart | Yes |

These are small test sets that I wrote for this data, so they show the approach works rather than predict production accuracy. Run them yourself with [`tests/evaluate.py`](tests/evaluate.py).

## Known limitations

- **Near-miss prices:** asked about Japan roaming, which has no price in the data, the bot says so but also quotes the EU price for reference. This is the one failed check.
- **Ticket notes are visible:** customers can read internal ticket text under Sources. This needs hiding or rewriting before a real launch.
- **No follow-up memory:** each question is answered on its own.
- **Rate limits:** the Groq key I used allowed about 4 questions a minute.

## What I'd do next

1. Customer-safe sources and handoff to a live agent
2. Follow-up questions that use the conversation so far
3. Hybrid search and re-ranking
4. A pilot measuring resolved contacts and customer satisfaction against a baseline

## Run it yourself

You need Python 3.11+ (built on 3.13) and a free [Groq API key](https://console.groq.com). Commands are for Windows PowerShell.

```powershell
git clone https://github.com/emritaryan/nova_cell_rag_chat_bot.git
cd nova_cell_rag_chat_bot
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Add your key to `.env`, then build the knowledge base and start the app:

```powershell
.venv\Scripts\python ingest_all.py
.venv\Scripts\python -m streamlit run app.py
```

For the command line, run `main.py`. To test, run `tests/evaluate.py`, adding `--answers` to include live answers.

**Updating content:** edit `data/faq.csv` and run `ingest_faq.py`. The running app picks it up.

## Project structure

| Path | Purpose |
|---|---|
| `app.py`, `main.py` | Web chat and command-line chat |
| `rag.py` | Prompt, relevance check, model call, logging |
| `retriever.py` | Parallel search across the three sources |
| `ingest_*.py` | Load each source into the vector store |
| `config.py` | Settings and shared models |
| `tests/evaluate.py` | Scored evaluation |
| `data/` | Sample FAQ, tickets and guide |
| `docs/PRD.md` | Product requirements |

## Credits

Designed and built by **Ankit Kumar**, with Claude Code as an AI coding assistant. The scenario and sample data come from a PRD exercise, and the technical stack follows its reference PRD by Dhaval Patel.
