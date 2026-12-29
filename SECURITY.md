# Security

Please report problems privately: on this repository, open **Security → Report a vulnerability**. Don't open a public issue, and don't include real reminders in the report.

## What counts

- Any way to make the server create, change or delete a reminder
- Reminder content leaving the Mac by any route other than the MCP reply
- Code execution through reminder content, a list name or a search query

## What the design relies on

- macOS asks before anything may read Reminders, and you can withdraw that at any time in System Settings.
- The server speaks MCP over stdio only. It opens no port.
- The helper is started with an argument list, never through a shell.
- Prompt injection through reminder text is a known risk of connecting any personal data to a model. The README covers it.
