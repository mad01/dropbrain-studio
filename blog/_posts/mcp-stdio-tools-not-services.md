---
title: "MCP stdio is just a subprocess"
date: 2026-04-10
slug: mcp-stdio-tools-not-services
description: "I exposed a local code-search CLI to Claude Code as MCP tools over stdio. The MCP part is a subprocess the client spawns, not a service. The search daemon behind it still runs."
tags: mcp, claude-code, developer-tools, cli, go
ai_context: "Blog post about adding an `ks mcp` subcommand to ks, a Go session manager for kitty and Claude Code, so its local zoekt code search shows up in Claude Code as five native tools. Explains that the MCP stdio transport is a subprocess the client spawns and talks JSON-RPC to over stdin and stdout, so the MCP side needs no extra background process; the existing gRPC search daemon still serves the searches. Covers the options weighed, the Go SDK pieces used, the registration command, the 40 lines removed from the global CLAUDE.md, the limits, and that the code later moved out of ks into a separate tool, csl."
---

# MCP stdio is just a subprocess

Every time Claude used my code search, it asked me for permission first. And it didn't always think to use it at all.

The code search lived in `ks`, my session manager for kitty and Claude Code. I had added it that afternoon. It keeps a zoekt index of every repo I have checked out, and a gRPC daemon holds the index shards in memory between calls. The daemon starts on the first search and shuts itself down after ten minutes idle. On top of that sit `ks search`, `ks count`, `ks read` and the older `ks repo`.

Three things were wrong with how Claude used it. Each `ks` call went through Bash, so each one raised a permission prompt, and the very first search blocked while a full index was built. And Claude only knew `ks` existed because I had written a paragraph about it in my global `CLAUDE.md`. I wrote that paragraph the same afternoon, but it already sat under everything else in that file, so Claude did not always reach for the CLI on its own.

What I wanted was for Claude to know `ks` the way it knows `Read` and `Grep`: tools in the tool list, each with a description, and no prose for Claude to remember.

I looked at four ways to do it: a Bash allowlist, a skill, a slash command, or an MCP server. I crossed off MCP first, because "server" sounded like one more background process to keep alive and one more `launchctl` plist.

That was the wrong guess. With the stdio transport the client starts your binary as a subprocess, pipes JSON-RPC 2.0 messages to it over stdin and reads the answers from stdout. When stdin closes, the process exits. There is no port and nothing to keep running.

So the MCP side adds no daemon. To be exact about it, the search daemon from earlier in the day is still there, and the MCP process talks to it like the CLI does.

![Claude Code starts and ends the MCP process with each session, and the search daemon is the one the CLI already used](/blog/images/mcp-stdio-tools-not-services-subprocess.png)

The same evening I added one cobra subcommand, `ks mcp`. It uses the official Go SDK, `github.com/modelcontextprotocol/go-sdk/mcp`, where `mcp.NewServer` makes the server, `mcp.AddTool` registers each tool, and `StdioTransport` connects it to stdin and stdout. The input schemas come from `jsonschema` tags on the Go structs, so I didn't write any schema by hand.

There are five tools: `ks_repo_lookup`, `ks_search`, `ks_count`, `ks_read` and `ks_query_validate`. Search and count try the daemon first, because going through it keeps the zoekt shards mmap'd across MCP calls, so the subprocess of each new session doesn't load them again. If the daemon fails, the MCP process does the search itself.

The tool description is where the work is, because it is what Claude reads to decide when to call the tool. The one for repo lookup starts with "Resolve a git repo name to its local checkout path." and then says when to use it.

Registering it is one command:

```
claude mcp add --scope user ks -- ks mcp
```

The README also has a smoke test. You pipe three JSON-RPC lines into `ks mcp` (`initialize`, `notifications/initialized` and `tools/list`), and you should get back an `initialize` response and then a `tools/list` response with the five `ks_*` tools.

The new Go came to 587 lines across the server, the tool files and the subcommand.

Before, finding a repo meant Claude had to recall a `ks repo --json | jq` recipe from `CLAUDE.md`, and then it built the Bash command, asked me for permission, ran it and parsed the output.

After, it's one call:

```
ks_repo_lookup({name: "tboi"})
```

A minute after the `ks mcp` commit, I cut the code-search sections in my global `CLAUDE.md`, and that change removed 40 lines and added 5. Claude now learns about the search from the tool list.

There are limits. A tool only fires when its description matches the task in front of Claude, so if the description is off, Claude won't pick the tool. And it isn't faster than the CLI. The search does the same work either way. An MCP tool can raise a permission prompt too. What changed is that Claude finds it.

The MCP subprocess also still needs the gRPC search daemon to be fast. The daemon starts on the first search and stops after ten minutes idle, the same as it did for the CLI.

At the time, the server sat in `internal/mcpserver/` in [kitty-session](https://github.com/mad01/kitty-session). It didn't stay there. Five days later I added repo health tools. The day after that, I moved the MCP server, the search daemon and the search commands out of `ks` into their own tool, [csl](/blog/csl-local-mcp-for-code-search/). `ks repo` stayed behind in kitty-session.

The protocol itself is documented at [modelcontextprotocol.io](https://modelcontextprotocol.io).
