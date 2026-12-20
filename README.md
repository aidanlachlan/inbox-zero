---
title: Inbox Zero
emoji: 📥
colorFrom: indigo
colorTo: blue
sdk: gradio
sdk_version: 6.34.0
python_version: "3.12"
app_file: app.py
pinned: false
short_description: An LLM agent that triages an inbox with tool calling
---

# 📥 Inbox Zero: an email triage agent

An LLM agent that takes a cluttered inbox and works through it one email at a time. It **files** each email into a folder, **drafts replies** for people waiting on an answer, and **flags** anything a human should look at. It never sends anything: replies are saved as drafts for you to review.

Built from scratch on OpenAI tool calling (`gpt-4o-mini`), with no agent framework, so the whole loop is about 50 lines of Python you can read top to bottom.

### [▶ Try the live demo](https://huggingface.co/spaces/aidan-lach/inbox-zero)

[![The agent triaging the sample inbox, with each tool call streaming in](docs/demo.gif)](https://huggingface.co/spaces/aidan-lach/inbox-zero)

Press **Run triage** and watch every tool call stream in as the agent decides what to do with each email. Each run gets its own fresh copy of the sample inbox.

> The demo runs on a free Hugging Face Space, which sleeps when idle. If it's asleep, give it about 30 seconds to wake up.

---

## How it works

An agent is a loop: the model looks at the conversation so far, asks for a tool, gets the result, and repeats until it decides the job is done.

```mermaid
flowchart LR
    A[System prompt +<br/>'triage my inbox'] --> B{Model}
    B -- tool calls --> C[Run each tool<br/>on the Mailbox]
    C -- results --> B
    B -- no tool calls --> D[Final summary]
```

The model can call six tools:

| Tool | What it does |
| --- | --- |
| `list_emails` | Lists every email's id, sender, subject and folder, without bodies |
| `read_email` | Returns one email in full |
| `get_folders` | Lists the folders currently in use, so the agent reuses them |
| `move_to_folder` | Files an email into a folder |
| `draft_reply` | Saves a reply for a human to review. Nothing is sent |
| `flag_for_review` | Flags an email for a human, with a reason |

The sample inbox is built so that subject lines can't be trusted, and the agent has to read the emails to get them right:

- **Looks like spam, isn't:** "CONGRATULATIONS! You have been selected" is a genuine supplier approval that needs a reply.
- **Looks routine, isn't:** "Your monthly account update" hides a declined payment on your web hosting.
- **Looks urgent, isn't:** "URGENT: Action required on your account" is a SaaS upsell.
- **Everything else:** crypto spam, an obvious scam, an angry client whose website is down, a meeting reschedule, a casual BBQ invite and an order confirmation.

## Design decisions

- **No framework.** The loop in [`agent.py`](agent.py) calls the Chat Completions API directly, which keeps every step of the agent visible and easy to debug.
- **Streaming events.** `run_agent()` is a generator that yields each tool call and its result as it happens. The CLI prints them and the web UI renders them live, both from the same loop.
- **State is in memory.** A `Mailbox` object holds emails, drafts and flags. The CLI loads it from disk and saves it back. The web demo gives every run a fresh copy, so visitors never see each other's results.
- **Model output is untrusted input.** Email ids from the model are checked against the real inbox before use. A bad tool name, bad arguments or an unknown id goes back to the model as an error message instead of crashing the run.
- **Guardrails on cost.** Each run is capped at 30 model calls. The public demo limits runs per visitor and per day, and its API key belongs to an OpenAI project with a hard monthly budget.
- **Human in the loop.** The agent can draft and flag, but it can't send. Anything consequential ends with a person.

## Run it locally

Requires Python 3.10+ and an OpenAI API key.

```bash
git clone https://github.com/aidanlachlan/inbox-zero.git
cd inbox-zero
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
echo "OPENAI_API_KEY=sk-..." > .env
```

**Web demo** (in memory, writes nothing to disk):

```bash
python app.py
```

**CLI** (triages the files in `inbox/` in place):

```bash
python agent.py
```

The CLI writes drafts to `drafts/`, flags to `flagged.md`, and updates each email's `folder` field. It remembers processed emails in `memory.json` and skips them next time. Delete that file to start over.

## Project structure

```
agent.py          the agent loop (run_agent) and the CLI
functions.py      Mailbox: the tools, implemented over in-memory state
tools.py          JSON schemas describing the tools to the model
app.py            Gradio web UI, with rate limiting
inbox/            the sample inbox, one JSON file per email
```

`./deploy.sh` publishes the latest commit to the Hugging Face Space.

Adding a tool takes three changes: a schema in `tools.py`, a method on `Mailbox`, and an entry in `Mailbox.functions()`.

## Ideas for next steps

- Connect a real mailbox (Gmail API or IMAP) behind the same `Mailbox` interface
- Let visitors paste in their own email to see how the agent handles it
- An eval set of labelled emails to measure triage accuracy across prompts and models

---

Built with [OpenAI](https://platform.openai.com/) tool calling and [Gradio](https://gradio.app/), hosted on [Hugging Face Spaces](https://huggingface.co/spaces).
