"""Export every reminder (open and completed) as JSON: ``apple-reminders-dump [out.json]``.

The export holds personal data, so the file is readable only by you (mode 600). Keep it out of
git (``export/`` is ignored) and delete it when you're done with it.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from . import reminders


def write_private(path: Path, text: str) -> None:
    """Write a file only the current user can read, even if it already existed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        os.fchmod(fh.fileno(), 0o600)
        fh.write(text)


def main() -> None:
    data = {
        "exported_at": datetime.now(UTC).isoformat(),
        "lists": reminders.list_lists(),
        "reminders": reminders.get_reminders(None, include_completed=True),
    }
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if len(sys.argv) > 1:
        write_private(Path(sys.argv[1]), text)
        print(f"{len(data['reminders'])} reminders in {len(data['lists'])} lists → {sys.argv[1]}")
    else:
        print(text)


if __name__ == "__main__":
    main()
