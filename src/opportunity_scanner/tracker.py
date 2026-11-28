"""Local JSON-backed shortlist and application tracker with Markdown & CSV export."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from .models import TrackedOpportunity


class OpportunityTracker:
    """Persists shortlisted internships and extracurricular activities locally."""

    def __init__(self, store_path: Path | None = None) -> None:
        if store_path is None:
            env_path = os.environ.get("OPPORTUNITY_SCANNER_TRACKER_PATH")
            if env_path:
                store_path = Path(env_path).expanduser()
            else:
                store_path = Path.home() / ".opportunity-scanner" / "tracker.json"
        self.store_path = store_path

    def _load(self) -> list[TrackedOpportunity]:
        if not self.store_path.exists():
            return []
        try:
            raw = json.loads(self.store_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        return [TrackedOpportunity.model_validate(item) for item in raw]

    def _save_all(self, items: list[TrackedOpportunity]) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [item.model_dump() for item in items]
        self.store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def save(
        self,
        title: str,
        organization: str,
        kind: str,
        url: str,
        source: str = "manual",
        status: str = "saved",
        deadline: str | None = None,
        location: str | None = None,
        match_score: float | None = None,
        notes: str = "",
        tags: list[str] | None = None,
        opportunity_id: str | None = None,
    ) -> TrackedOpportunity:
        items = self._load()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        item_id = opportunity_id or _default_id(url, organization, title)

        for idx, existing in enumerate(items):
            if existing.id == item_id or existing.url.rstrip("/") == url.rstrip("/"):
                updated = existing.model_copy(
                    update={
                        "title": title or existing.title,
                        "organization": organization or existing.organization,
                        "kind": kind or existing.kind,
                        "status": status,
                        "deadline": deadline if deadline is not None else existing.deadline,
                        "location": location if location is not None else existing.location,
                        "match_score": match_score if match_score is not None else existing.match_score,
                        "notes": notes if notes else existing.notes,
                        "tags": tags if tags is not None else existing.tags,
                        "updated_at": now,
                    }
                )
                items[idx] = updated
                self._save_all(items)
                return updated

        record = TrackedOpportunity(
            id=item_id,
            title=title,
            organization=organization,
            kind=kind,
            url=url,
            source=source,
            status=status,  # type: ignore[arg-type]
            deadline=deadline,
            location=location,
            match_score=match_score,
            notes=notes,
            tags=tags or [],
            saved_at=now,
            updated_at=now,
        )
        items.append(record)
        self._save_all(items)
        return record

    def list(
        self,
        status: str | None = None,
        kind: str | None = None,
    ) -> list[TrackedOpportunity]:
        items = self._load()
        if status:
            items = [i for i in items if i.status == status]
        if kind:
            items = [i for i in items if i.kind == kind]
        items.sort(key=lambda i: (-(i.match_score or 0.0), i.deadline or "9999-99-99", i.title.lower()))
        return items

    def update(
        self,
        opportunity_id: str,
        status: str | None = None,
        notes: str | None = None,
        deadline: str | None = None,
        tags: list[str] | None = None,
    ) -> TrackedOpportunity:
        items = self._load()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for idx, item in enumerate(items):
            if item.id == opportunity_id:
                updates: dict[str, object] = {"updated_at": now}
                if status is not None:
                    updates["status"] = status
                if notes is not None:
                    updates["notes"] = notes
                if deadline is not None:
                    updates["deadline"] = deadline
                if tags is not None:
                    updates["tags"] = tags
                updated = item.model_copy(update=updates)
                items[idx] = updated
                self._save_all(items)
                return updated
        raise KeyError(f"Tracked opportunity not found: {opportunity_id}")

    def remove(self, opportunity_id: str) -> bool:
        items = self._load()
        filtered = [i for i in items if i.id != opportunity_id]
        if len(filtered) == len(items):
            return False
        self._save_all(filtered)
        return True

    def export(self, fmt: str = "markdown", status: str | None = None) -> str:
        items = self.list(status=status)
        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(
                ["ID", "Title", "Organization", "Kind", "Status", "Score", "Deadline", "Location", "URL", "Notes"]
            )
            for i in items:
                writer.writerow(
                    [
                        i.id,
                        i.title,
                        i.organization,
                        i.kind,
                        i.status,
                        "" if i.match_score is None else f"{i.match_score:.1f}",
                        i.deadline or "",
                        i.location or "",
                        i.url,
                        i.notes,
                    ]
                )
            return buf.getvalue()

        if not items:
            return "_No tracked opportunities yet._"

        lines = [
            "| Status | Kind | Opportunity | Organization | Score | Deadline | Location | Notes |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for i in items:
            score_str = f"{i.match_score:.0f}/100" if i.match_score is not None else "—"
            title_link = f"[{i.title.replace('|', '/')}]({i.url})"
            notes_clean = i.notes.replace("|", "/").replace("\n", " ")
            lines.append(
                f"| `{i.status}` | {i.kind} | {title_link} | {i.organization.replace('|', '/')} | {score_str} | {i.deadline or '—'} | {i.location or '—'} | {notes_clean or '—'} |"
            )
        return "\n".join(lines)


def _default_id(url: str, org: str, title: str) -> str:
    digest = hashlib.sha256(f"{url}|{org}|{title}".encode("utf-8")).hexdigest()[:10]
    return f"tracked:{digest}"
