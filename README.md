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

# 📥 Inbox Zero

An email triage agent built on OpenAI tool calling (`gpt-4o-mini`). It works through an inbox one email at a time: it **files** each email into a folder, **drafts replies** for people waiting on an answer, and **flags** anything that needs a human. Nothing is ever sent.

**[▶ Try the live demo](https://huggingface.co/spaces/YOUR_HF_USERNAME/inbox-zero)**

## How it works

The agent loop (`agent.py`) sends the conversation and tool schemas to the model, runs each tool call it asks for, feeds the result back, and repeats until the model stops calling tools and writes a summary.

| Tool | What it does |
| --- | --- |
| `list_emails` | id, sender, subject and folder of every email |
| `read_email` | the full email, including its body |
| `get_folders` | folders currently in use |
| `move_to_folder` | file an email into a folder |
| `draft_reply` | save a reply for a human to review |
| `flag_for_review` | flag an email for a human, with a reason |

- `tools.py`: the JSON schemas shown to the model
- `functions.py`: a `Mailbox` class that implements the tools over in-memory state
- `agent.py`: the agent loop, a generator that yields every tool call as it happens
- `app.py`: the Gradio web demo

## Run it locally

```bash
pip install -r requirements.txt
echo "OPENAI_API_KEY=sk-..." > .env

python agent.py   # CLI: triages inbox/ in place, writes drafts/ and flagged.md
python app.py     # web demo at http://127.0.0.1:7860
```

The CLI remembers processed emails in `memory.json`. Delete it to start over. The web demo never writes to disk: each run gets its own fresh copy of the sample inbox.
