# functions: the tools the agent can call, implemented over an in-memory mailbox.
#
# A Mailbox holds emails, drafts and flags in memory, so each run (or each
# visitor to the web demo) works on its own copy. The CLI loads one from disk
# and saves it back when done; the web demo never touches disk.
import json
from pathlib import Path


class UnknownEmail(Exception):
    pass


class Mailbox:
    def __init__(self, emails, drafts=None, flags=None):
        self.emails = {e["id"]: dict(e) for e in emails}
        self.drafts = dict(drafts or {})  # email_id -> draft text
        self.flags = dict(flags or {})    # email_id -> reason

    # ---- loading and saving -------------------------------------------------

    @classmethod
    def from_disk(cls, inbox="inbox", drafts="drafts", flagged="flagged.md", fresh=False):
        """Load emails from inbox/*.json. With fresh=True, every email starts
        in the "inbox" folder and existing drafts and flags are ignored."""
        emails = [json.loads(p.read_text()) for p in sorted(Path(inbox).glob("*.json"))]
        if fresh:
            for e in emails:
                e["folder"] = "inbox"
            return cls(emails)

        draft_texts = {}
        for p in Path(drafts).glob("reply_to_*.txt"):
            draft_texts[p.stem.removeprefix("reply_to_")] = p.read_text()

        flags = {}
        if Path(flagged).exists():
            for line in Path(flagged).read_text().splitlines():
                if line.startswith("- ") and ":" in line:
                    email_id, reason = line[2:].split(":", 1)
                    flags.setdefault(email_id.strip(), reason.strip())
        return cls(emails, draft_texts, flags)

    def save(self, inbox="inbox", drafts="drafts", flagged="flagged.md"):
        for email_id, email in self.emails.items():
            (Path(inbox) / f"{email_id}.json").write_text(json.dumps(email, indent=2))
        if self.drafts:
            Path(drafts).mkdir(exist_ok=True)
        for email_id, text in self.drafts.items():
            (Path(drafts) / f"reply_to_{email_id}.txt").write_text(text)
        Path(flagged).write_text("".join(f"- {i}: {r}\n" for i, r in self.flags.items()))

    # ---- helpers ------------------------------------------------------------

    def _get(self, email_id):
        # The model chooses email_id, so only accept ids that really exist.
        # (They also end up in draft file names when the CLI saves.)
        if email_id not in self.emails:
            raise UnknownEmail(f"Unknown email id {email_id!r}. Use list_emails to see valid ids.")
        return self.emails[email_id]

    # ---- tools --------------------------------------------------------------

    # 1. Scan the inbox
    def list_emails(self):
        return "\n".join(
            f"{e['id']} | {e['from']} | {e['subject']} | {e['folder']}"
            for e in sorted(self.emails.values(), key=lambda e: e["id"])
        )

    # 2. Open an email
    def read_email(self, email_id):
        email = self._get(email_id)
        return (
            f"From: {email['from']}\n"
            f"Subject: {email['subject']}\n"
            f"Date: {email['date']}\n"
            f"Folder: {email['folder']}\n"
            f"\n{email['body']}\n"
        )

    # 3. Store email in a folder
    def move_to_folder(self, email_id, folder):
        folder = folder.strip().lower()[:40] or "inbox"
        self._get(email_id)["folder"] = folder
        return f"Moved {email_id} to {folder}"

    # 4. Check what folders I have
    def get_folders(self):
        return "\n".join(sorted({e["folder"] for e in self.emails.values()}))

    # 5. Write a reply
    def draft_reply(self, email_id, body):
        email = self._get(email_id)
        self.drafts[email_id] = (
            f"To: {email['from']}\n"
            f"Subject: Re: {email['subject']}\n"
            f"\n{body}\n"
        )
        return f"Draft saved for {email_id}. Nothing has been sent yet."

    # 6. Flag email for human review
    def flag_for_review(self, email_id, reason):
        self._get(email_id)
        if email_id in self.flags:
            return f"{email_id} is already flagged. Nothing to do."
        self.flags[email_id] = reason
        return f"Flagged {email_id} for human review."

    # Map tool names (as in tools.py) to the functions the agent can call.
    def functions(self):
        return {
            "list_emails": self.list_emails,
            "read_email": self.read_email,
            "move_to_folder": self.move_to_folder,
            "get_folders": self.get_folders,
            "draft_reply": self.draft_reply,
            "flag_for_review": self.flag_for_review,
        }
