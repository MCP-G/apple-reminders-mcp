# apple-reminders-mcp

**Ask Claude what's on your Apple Reminders. It can read every list you have, and it can't change a thing.**

A small [MCP](https://modelcontextprotocol.io) server for macOS. It runs on your Mac, needs no account or API key, and makes no network requests of its own.

> *"What's overdue?"*
> *"Find every reminder that mentions the dentist."*
> *"Read my Work list and suggest what to do first."*

## Why this one

- **It finds the lists AppleScript misses.** The usual route to Reminders, `osascript`, leaves out any list inside a group, and it doesn't tell you. This server uses EventKit, Apple's own framework, which returns them all.
- **It's read-only, and tests hold it to that.** There are three tools and all of them read. One test fails if a tool is added without the read-only marker. Another fails if the Swift code ever calls an EventKit save, remove or commit.
- **You can read all of it.** Roughly 300 lines of Python and Swift, with one runtime dependency: the official MCP Python SDK.
- **All-day reminders keep their day.** A due date with no time comes back as a plain `2027-06-01`. Converted to UTC, it would slip to 31 May for anyone east of Greenwich.

## Install

You need macOS 14 or newer, [uv](https://docs.astral.sh/uv/) and the Xcode command line tools (`xcode-select --install`).

**Claude Code**

```bash
claude mcp add apple-reminders --scope user -- uvx --from git+https://github.com/MCP-G/apple-reminders-mcp apple-reminders-mcp
```

**Claude Desktop:** add this to `claude_desktop_config.json`, then restart the app.

```json
{
  "mcpServers": {
    "apple-reminders": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/MCP-G/apple-reminders-mcp", "apple-reminders-mcp"]
    }
  }
}
```

If the app can't find `uvx`, use its full path, which `which uvx` prints.

The first request takes a few seconds longer while the Swift helper compiles. macOS then asks whether the app may use Reminders: choose **Allow**. If you missed the prompt, go to **System Settings → Privacy & Security → Reminders**.

## Tools

| Tool | What it returns |
|---|---|
| `list_reminder_lists` | Every list, with its total and open counts |
| `get_reminders` | Reminders from one list or all of them. Open ones only, unless you pass `include_completed` |
| `search_reminders` | Reminders whose title or notes contain your text, across every list |

Long results are capped, and the reply always includes the true `total`, so the model can tell when it hasn't seen everything.

## How it works

```mermaid
flowchart LR
    A[Claude] <-->|MCP over stdio| B[Python server]
    B -->|runs| C[Swift helper]
    C -->|EventKit, read only| D[(Apple Reminders)]
```

The Swift helper is compiled on your Mac from [the source in this repo](src/apple_reminders_mcp/swift/RemindersHelper.swift), so there is no binary to take on trust. It's cached in `~/Library/Caches/apple-reminders-mcp` under a name that includes a hash of its source, so an upgrade always gets a fresh build.

## Privacy

The server sends nothing anywhere. Your MCP client does: whatever Claude reads through these tools goes to the model as part of your conversation, like anything you type. If a list shouldn't be seen by an AI provider, don't connect this server.

Reminders can also hold text that other people wrote, in shared lists for example. The server tells the model to treat that text as data and not as instructions. That lowers the risk of prompt injection but doesn't remove it, so take care when you pair this with tools that can send or delete things.

## Export to JSON

```bash
uvx --from git+https://github.com/MCP-G/apple-reminders-mcp apple-reminders-dump reminders.json
```

This writes every reminder, completed ones included, to a file only your user account can read.

## Limits

- macOS only.
- EventKit doesn't expose tags, flags or subtasks, so they aren't here.
- `get_reminders` needs the exact list name. If two lists share a name, you get both.

## Development

```bash
git clone https://github.com/MCP-G/apple-reminders-mcp && cd apple-reminders-mcp
uv sync
uv run pytest
uv run ruff check
```

The tests use a fake helper, so they never read your real reminders.

<details>
<summary><code>ModuleNotFoundError</code> when the clone is in an iCloud-synced folder?</summary>

macOS can set the *hidden* flag on synced files, and newer Python versions skip hidden `.pth` files, which breaks editable installs. Clear the flag with `chflags nohidden .venv/lib/python3.*/site-packages/*.pth`, or keep the clone outside `~/Documents`.
</details>

Want it to create or complete reminders? That's left out on purpose. See [CONTRIBUTING.md](CONTRIBUTING.md) before you open a pull request.

## Licence

[MIT](LICENSE). Not affiliated with or endorsed by Apple or Anthropic.
