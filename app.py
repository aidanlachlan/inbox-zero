"""Web demo: run the triage agent on a fresh copy of the sample inbox and
watch each tool call stream in. Nothing is written to disk and nothing is sent.

    python app.py            # local, reads OPENAI_API_KEY from .env
"""
import os
import time
from collections import defaultdict, deque

import gradio as gr
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

from agent import run_agent
from functions import Mailbox

load_dotenv()

GITHUB_URL = "https://github.com/aidanlachlan/inbox-zero"

# Abuse limits (in-memory, reset when the app restarts). Also give the demo's
# API key its own OpenAI project with a hard monthly budget.
RUNS_PER_IP = int(os.environ.get("RUNS_PER_IP", 3))
IP_WINDOW = 60 * 60  # seconds
RUNS_PER_DAY = int(os.environ.get("RUNS_PER_DAY", 200))

_ip_runs = defaultdict(deque)
_day_runs = deque()

TOOL_ICONS = {
    "list_emails": "📋", "read_email": "📖", "move_to_folder": "📁",
    "get_folders": "🗂️", "draft_reply": "✍️", "flag_for_review": "🚩",
}


def _client_ip(request):
    forwarded = request.headers.get("x-forwarded-for", "") if request else ""
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request and request.client else "unknown"


def _check_limits(ip):
    """Return an error message if this run is over a limit, else record it."""
    now = time.time()
    while _day_runs and now - _day_runs[0] > 24 * 3600:
        _day_runs.popleft()
    runs = _ip_runs[ip]
    while runs and now - runs[0] > IP_WINDOW:
        runs.popleft()
    if len(_day_runs) >= RUNS_PER_DAY:
        return "The demo has hit its daily run limit. Please try again tomorrow."
    if len(runs) >= RUNS_PER_IP:
        wait = int((IP_WINDOW - (now - runs[0])) / 60) + 1
        return f"You've used your {RUNS_PER_IP} runs for now. Try again in about {wait} min."
    runs.append(now)
    _day_runs.append(now)
    return None


def fresh_mailbox():
    return Mailbox.from_disk("inbox", fresh=True)


def _short(text, n):
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def inbox_table(mailbox):
    """The inbox as a styled table. Long senders and subjects are shortened so
    the folder column always fits, and filed emails are highlighted."""
    df = pd.DataFrame(
        [
            [e["id"], _short(e["from"], 24), _short(e["subject"], 30), e["folder"]]
            for e in sorted(mailbox.emails.values(), key=lambda e: e["id"])
        ],
        columns=["id", "from", "subject", "folder"],
    )
    return df.style.map(
        lambda f: "" if f == "inbox" else "background-color: #dcfce7; color: #166534; font-weight: 600",
        subset=["folder"],
    )


def drafts_md(mailbox):
    if not mailbox.drafts:
        return "_No drafts yet._"
    return "\n\n".join(f"**{i}**\n```\n{t.strip()}\n```" for i, t in mailbox.drafts.items())


def flags_md(mailbox):
    if not mailbox.flags:
        return "_Nothing flagged yet._"
    return "\n".join(f"- **{i}**: {r}" for i, r in mailbox.flags.items())


def describe(name, args):
    a = dict(args)
    if name == "move_to_folder":
        return f"move_to_folder · {a.get('email_id')} → {a.get('folder')}"
    if name == "draft_reply":
        return f"draft_reply · {a.get('email_id')}"
    if name == "flag_for_review":
        return f"flag_for_review · {a.get('email_id')}"
    if "email_id" in a:
        return f"{name} · {a['email_id']}"
    return name


def run(request: gr.Request):
    mailbox = fresh_mailbox()
    chat = [gr.ChatMessage(role="user", content="Please triage my inbox.")]

    def state():
        return chat, inbox_table(mailbox), drafts_md(mailbox), flags_md(mailbox), gr.update(interactive=False)

    if not os.environ.get("OPENAI_API_KEY"):
        chat.append(gr.ChatMessage(role="assistant", content="⚠️ This demo has no OpenAI API key configured."))
        yield (*state()[:4], gr.update(interactive=True))
        return

    limit_error = _check_limits(_client_ip(request))
    if limit_error:
        chat.append(gr.ChatMessage(role="assistant", content=f"⚠️ {limit_error}"))
        yield (*state()[:4], gr.update(interactive=True))
        return

    yield state()
    try:
        for event in run_agent(OpenAI(), mailbox):
            if event["type"] == "tool":
                icon = TOOL_ICONS.get(event["name"], "🔧")
                chat.append(gr.ChatMessage(
                    role="assistant",
                    content=f"```\n{str(event['result']).strip()}\n```",
                    metadata={"title": f"{icon} {describe(event['name'], event['args'])}"},
                ))
            elif event["type"] == "done":
                chat.append(gr.ChatMessage(role="assistant", content=event["content"]))
            else:
                chat.append(gr.ChatMessage(role="assistant", content=f"⚠️ {event['content']}"))
            yield state()
    except Exception as e:
        chat.append(gr.ChatMessage(role="assistant", content=f"⚠️ The run failed: {type(e).__name__}"))
        print(f"run failed: {e!r}")
    yield (*state()[:4], gr.update(interactive=True))


INTRO = f"""
# 📥 Inbox Zero — an email triage agent

An LLM agent (`gpt-4o-mini` with OpenAI tool calling) works through a sample inbox one email at a time.
It **files** each email into a folder, **drafts replies** for people waiting on an answer, and **flags**
anything that needs a human. Press **Run triage** and watch every tool call as it happens.

Each run uses its own fresh copy of the sample inbox. Nothing is ever sent. · [Source on GitHub]({GITHUB_URL})
"""

with gr.Blocks(title="Inbox Zero: email triage agent") as demo:
    gr.Markdown(INTRO)
    with gr.Row():
        with gr.Column(scale=6):
            inbox = gr.Dataframe(
                value=inbox_table(fresh_mailbox()),
                column_widths=["11%", "33%", "38%", "18%"],
                label="Inbox",
                interactive=False,
                wrap=False,
                max_height=640,
            )
            run_btn = gr.Button("▶ Run triage", variant="primary", size="lg")
        with gr.Column(scale=6):
            log = gr.Chatbot(label="Agent activity", height=560, buttons=["copy_all"],
                             placeholder="The agent's tool calls will appear here.")
    with gr.Row():
        with gr.Column():
            gr.Markdown("### ✍️ Draft replies")
            drafts = gr.Markdown(drafts_md(fresh_mailbox()))
        with gr.Column():
            gr.Markdown("### 🚩 Flagged for review")
            flags = gr.Markdown(flags_md(fresh_mailbox()))

    run_btn.click(run, outputs=[log, inbox, drafts, flags, run_btn], concurrency_limit=4)

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=4).launch(theme=gr.themes.Soft())
