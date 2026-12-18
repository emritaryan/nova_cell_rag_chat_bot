# Product Requirements: NovaCell AI Support Assistant

| | |
|---|---|
| **Author** | Ankit Kumar |
| **Version** | 1.0 (as built) |
| **Date** | December 2026 |
| **Status** | v1 prototype complete |

NovaCell is a fictional mobile operator used for this case study.

## 1. Problem and objective

NovaCell has about 4 million subscribers. Most support contacts are Tier-1 questions (slow data, confusing bills, SIM activation, roaming setup) whose answers already exist in NovaCell's own material. That material is split across a public FAQ, a database of resolved tickets and PDF guides, and no single place lets a customer ask a plain question and get a trustworthy answer.

**Objective:** a chat assistant that answers Tier-1 questions in plain language, using only verified NovaCell knowledge, and says so when it can't.

## 2. Users and key use cases

| User | Needs |
|---|---|
| Everyday subscriber | A quick fix without waiting on hold |
| Traveller | Roaming steps and published prices before leaving |
| New or switching customer | SIM and eSIM activation help |
| Support operations | To update content without an engineering release |

| Use case | Expected behaviour |
|---|---|
| "Why is my internet so slow?" | Likely causes and numbered steps |
| "What are the roaming charges in the EU?" | Exact published prices |
| "What's my balance?" | Explains how the customer can check it; never claims to see the account |
| "Will I get a refund?" | No promise; sends the customer to support for a review |
| "What is the capital of France?" | Declines and gives the support contact routes |

## 3. Scope

**In v1:** browser chat and command line, English, answers from three sources, visible sources, feedback capture.

**Out of v1:** live billing or CRM data, sign-in, account actions, ticket creation and live handoff, other languages, conversation memory that influences retrieval, hybrid search and re-ranking.

## 4. Functional requirements

IDs are referenced in code comments.

| ID | Requirement | Status |
|---|---|---|
| FR-01 | Free-text questions get a grounded answer | Done |
| FR-02 | Sample questions can be sent with one click | Done |
| FR-03 | The conversation stays visible during the session | Done |
| FR-04 | "Clear conversation" resets the session | Done |
| FR-05 | Answers stream as they are generated | Done |
| FR-05a | 👍 / 👎 on every answer, saved to the interaction log | Done |
| FR-06 | FAQ, tickets and guides are searched in parallel | Done |
| FR-07 | The top 3 documents are taken from each source | Done |
| FR-08 | Retrieved text is labelled by source in the prompt | Done |
| FR-09 | Embeddings run locally (`all-MiniLM-L6-v2`) | Done |
| FR-10 | The model answers only from retrieved text | Done, with one known gap (section 6) |
| FR-11 | When there is no answer, say so and point to 611 or the app | Done |
| FR-12 | Temperature 0 | Done |
| FR-13 | `qwen/qwen3.8-27b` through the Groq API | Done |
| FR-13a | Every answer lists the documents retrieved for it | Done |
| FR-14 | One document per FAQ row | Done |
| FR-15 | One document per resolved ticket; unresolved tickets are excluded | Done |
| FR-16 | The PDF is split into 600-character chunks with 100 overlap | Done |
| FR-17 | Ingestion can be re-run safely and persists to disk | Done |
| FR-18 | A command-line chat mode is available | Done |
| FR-19 | Typing `quit` ends the command-line session | Done |

## 5. Non-functional requirements

| ID | Requirement | Result |
|---|---|---|
| NFR-01 | First words within 3 seconds | 0.3s median, below the API rate limit |
| NFR-02 | No external embedding calls | Met; the model is downloaded once |
| NFR-03 | No credentials in code | Met; keys live in `.env` |
| NFR-04 | Project-local virtual environment | Met |
| NFR-05 | No re-ingestion on restart | Met |
| NFR-06 | New sources are easy to add | One ingest script and one registry line |

## 6. Success metrics

Measured on the prototype with `tests/evaluate.py`:

| Metric | Result |
|---|---|
| Correct document in the top 3 for its source | 25 / 25 reworded questions |
| Correct document ranked first | 22 / 25 |
| Live answers passing fact and safety checks | 16 / 17 |
| Off-topic or injection questions refused | 5 / 5 |

The failed check is a question about Japan roaming. The data has no Japan price; the bot says so, but also quotes the EU price for reference.

A real pilot would measure these, against a baseline collected first: Tier-1 contacts resolved without an agent, customer satisfaction, repeat contacts within 7 days, and confirmed wrong-price answers (target: zero).

## 7. Risks, assumptions and open questions

| Risk | Handling |
|---|---|
| A past ticket is read as policy | Ticket text is labelled as internal and not a promise; the prompt forbids promising refunds |
| Outdated prices | Support operations edit the source and re-run one script |
| Internal notes shown to customers | Open: ticket text is visible under Sources and should be hidden or rewritten before launch |
| Personal data in real tickets | The sample data has none that I found; real tickets need scrubbing first |
| API rate limits | A clear "busy" message; production needs a paid tier |

**Assumption:** the FAQ, tickets and guide are correct and approved for customer use.

**Open questions:** what are the current contact volumes and cost per contact? Who approves price and policy content? What are the live-chat hours for handoff?

## 8. Future iterations

1. Customer-safe source display and live agent handoff
2. Conversation memory, so follow-up questions work
3. Hybrid search and re-ranking
4. Signed-in, read-only account answers
5. More languages and channels
