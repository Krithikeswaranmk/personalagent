from typing import Optional, List
"""
Notion Agent — creates meeting notes, tasks, finance entries, briefings.
"""
from datetime import datetime
from notion_client import Client


class NotionAgent:
    def __init__(self, token: str, tasks_db_id: str, finance_db_id: str,
                 meetings_parent_id: str, briefing_parent_id: str):
        self.client = Client(auth=token)
        self.tasks_db_id = tasks_db_id
        self.finance_db_id = finance_db_id
        self.meetings_parent_id = meetings_parent_id
        self.briefing_parent_id = briefing_parent_id

    # ── MEETING NOTES ────────────────────────────────────────────────────

    def create_meeting_note(self, title: str, date: str, attendees,
                             agenda: str, calendar_link: str = "", email_thread_link: str = "") -> str:
        """Create a meeting notes page. Returns page URL."""
        # Safely handle attendees — could be list of strings or list of dicts
        if not attendees:
            attendees_text = "TBD"
        else:
            clean = []
            for a in attendees:
                if isinstance(a, dict):
                    clean.append(a.get("email", str(a)))
                else:
                    clean.append(str(a))
            attendees_text = ", ".join(clean) if clean else "TBD"

        blocks = [
            self._heading(2, "📋 Meeting Details"),
            self._paragraph(f"📅 Date: {date}"),
            self._paragraph(f"👥 Attendees: {attendees_text}"),
        ]
        if calendar_link:
            blocks.append(self._paragraph(f"🗓️ Calendar Event: {calendar_link}"))
        if email_thread_link:
            blocks.append(self._paragraph(f"📧 Source Email: {email_thread_link}"))

        blocks += [
            self._divider(),
            self._heading(2, "📌 Meeting Prep Notes"),
        ]

        # Split long agenda/notes into multiple paragraph blocks (Notion has 2000 char limit per block)
        agenda_text = agenda or "To be filled in."
        chunk_size = 1800
        for i in range(0, len(agenda_text), chunk_size):
            blocks.append(self._paragraph(agenda_text[i:i + chunk_size]))

        blocks += [
            self._divider(),
            self._heading(2, "📝 Notes during meeting"),
            self._paragraph(""),
            self._divider(),
            self._heading(2, "✅ Action Items"),
            self._todo(""),
        ]

        page = self.client.pages.create(
            parent={"page_id": self.meetings_parent_id},
            properties={"title": {"title": [{"text": {"content": f"📅 {title} — {date}"}}]}},
            children=blocks,
        )
        return page.get("url", "")

    # ── TASKS ─────────────────────────────────────────────────────────────

    def _db_schema(self, database_id: str) -> dict:
        """Return the property schema dict for a Notion database."""
        try:
            return self.client.databases.retrieve(database_id=database_id).get("properties", {})
        except Exception:
            return {}

    def create_task(self, name: str, due_date: Optional[str], assigned_by: str,
                    source_email_snippet: str = "") -> str:
        """Add a row to the Tasks database. Only sets properties that exist in the schema."""
        schema = self._db_schema(self.tasks_db_id)

        def has(k):
            return k in schema

        # Title is always required
        props = {"Name": {"title": [{"text": {"content": name}}]}}

        # Set optional props only if they exist in the database
        for key in ("Assigned By", "Requested By", "From"):
            if has(key) and assigned_by:
                props[key] = {"rich_text": [{"text": {"content": assigned_by}}]}
                break

        for key in ("Source", "Notes", "Description"):
            if has(key) and source_email_snippet:
                props[key] = {"rich_text": [{"text": {"content": source_email_snippet[:200]}}]}
                break

        if has("Status"):
            ptype = schema["Status"].get("type", "select")
            if ptype == "status":
                props["Status"] = {"status": {"name": "To Do"}}
            else:
                props["Status"] = {"select": {"name": "To Do"}}

        for key in ("Due Date", "Due", "Deadline"):
            if has(key) and due_date:
                try:
                    dt = datetime.strptime(due_date, "%Y-%m-%d")
                    props[key] = {"date": {"start": dt.strftime("%Y-%m-%d")}}
                    break
                except Exception:
                    pass

        page = self.client.pages.create(
            parent={"database_id": self.tasks_db_id},
            properties=props,
        )
        return page.get("url", "")

    # ── FINANCE TRACKER ───────────────────────────────────────────────────

    def log_invoice(self, vendor: str, amount: Optional[float], due_date: Optional[str],
                    source_snippet: str = "") -> str:
        """Add a row to the Finance Tracker database. Only sets properties that exist."""
        schema = self._db_schema(self.finance_db_id)

        def has(k):
            return k in schema

        def ptype(k):
            return schema.get(k, {}).get("type", "")

        # Find the title field
        title_key = "Name"
        for k in ("Name", "Vendor", "Title", "Invoice", "Description"):
            if has(k) and ptype(k) == "title":
                title_key = k
                break

        props = {title_key: {"title": [{"text": {"content": vendor}}]}}

        if has("Status"):
            t = ptype("Status")
            if t == "status":
                props["Status"] = {"status": {"name": "Unpaid"}}
            else:
                props["Status"] = {"select": {"name": "Unpaid"}}

        for key in ("Source", "Notes", "Description", "Details"):
            if has(key) and ptype(key) == "rich_text" and source_snippet:
                props[key] = {"rich_text": [{"text": {"content": source_snippet[:200]}}]}
                break

        if amount is not None:
            for key in ("Amount", "Total", "Value", "Cost"):
                if has(key) and ptype(key) == "number":
                    props[key] = {"number": amount}
                    break

        if due_date:
            for key in ("Due Date", "Due", "Payment Date", "Deadline", "Date"):
                if has(key) and ptype(key) == "date":
                    try:
                        dt = datetime.strptime(due_date, "%Y-%m-%d")
                        props[key] = {"date": {"start": dt.strftime("%Y-%m-%d")}}
                        break
                    except Exception:
                        pass

        page = self.client.pages.create(
            parent={"database_id": self.finance_db_id},
            properties=props,
        )
        return page.get("url", "")

    # ── HELPERS ───────────────────────────────────────────────────────────

    def _heading(self, level: int, text: str) -> dict:
        key = f"heading_{level}"
        return {"object": "block", "type": key, key: {"rich_text": [{"text": {"content": text}}]}}

    def _paragraph(self, text: str) -> dict:
        return {"object": "block", "type": "paragraph",
                "paragraph": {"rich_text": [{"text": {"content": text}}]}}

    def _todo(self, text: str) -> dict:
        return {"object": "block", "type": "to_do",
                "to_do": {"rich_text": [{"text": {"content": text}}], "checked": False}}

    def _divider(self) -> dict:
        return {"object": "block", "type": "divider", "divider": {}}