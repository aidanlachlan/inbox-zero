import json
import os
from pathlib import Path

from tools import TOOLS
from functions import Mailbox

SYSTEM_PROMPT = """
You are an email triage assistant. Your goal is to process this email inbox to zero.

Work through the inbox one email at a time.

When every email is handled, stop calling tools and summarize what you did.
"""

MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
MAX_STEPS = 30  # model calls per run, so a confused model can't loop forever

# Tools that count as having handled an email.
HANDLING_TOOLS = ("move_to_folder", "flag_for_review", "draft_reply")


def run_agent(client, mailbox, skip_ids=(), max_steps=MAX_STEPS):
    """Triage the mailbox, yielding an event dict for every step:

    {"type": "tool", "name", "args", "result"}   one tool call and its result
    {"type": "done", "content"}                   the model's final summary
    {"type": "error", "content"}                  the run stopped early
    """
    request = "Please triage my inbox."
    if skip_ids:
        request += f" Skip these emails with id {', '.join(sorted(skip_ids))}"
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": request},
    ]
    functions = mailbox.functions()

    for _ in range(max_steps):
        response = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
        message = response.choices[0].message
        messages.append(message)

        if not message.tool_calls:
            yield {"type": "done", "content": message.content or ""}
            return

        for tool_call in message.tool_calls:
            name = tool_call.function.name
            args = {}
            try:
                if name not in functions:
                    raise ValueError(f"unknown tool {name!r}")
                args = json.loads(tool_call.function.arguments or "{}")
                result = functions[name](**args)
            except Exception as e:  # bad name/args or unknown id: tell the model, keep going
                result = f"Error: {e}"

            yield {"type": "tool", "name": name, "args": args, "result": result}
            messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": str(result)})

    yield {"type": "error", "content": f"Stopped after {max_steps} steps without finishing."}


def main():
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()
    client = OpenAI()
    memory = Path("memory.json")
    processed = set(json.loads(memory.read_text())) if memory.exists() and memory.read_text() else set()

    mailbox = Mailbox.from_disk()
    try:
        for event in run_agent(client, mailbox, skip_ids=processed):
            if event["type"] == "tool":
                print(event["name"], event["args"])
                print(event["result"])
                if event["name"] in HANDLING_TOOLS and "email_id" in event["args"] \
                        and not str(event["result"]).startswith("Error"):
                    processed.add(event["args"]["email_id"])
            else:
                print(event["content"])
    finally:
        # Save even if the run crashes, so progress isn't lost.
        mailbox.save()
        memory.write_text(json.dumps(sorted(processed)))
        print(sorted(processed))


if __name__ == "__main__":
    main()
