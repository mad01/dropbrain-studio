---
title: "Your code-search MCP shouldn't leave your laptop"
date: 2026-04-16
slug: csl-local-mcp-for-code-search
description: "code-search-local (csl) is a local code search CLI built on zoekt, with an MCP stdio server so Claude Code can search your repos without a search service seeing your code."
tags: mcp, claude-code, code-search, privacy, zoekt, go, developer-tools
ai_context: "Blog post about code-search-local (csl), a Go tool that indexes local git repositories with zoekt and exposes them to Claude Code through an MCP stdio server with eight tools. It began as a fallback inside kitty-session (ks) on 2026-04-10, gained an MCP server and repo health tools, and was split into its own tool on 2026-04-16. The post argues code search for agents should run locally for privacy, latency, offline use and no lock-in, and names its limits: a heavy zoekt dependency, slow first-run indexing, duplicated repo discovery code and a slower fallback when the daemon is down. The code lives at github.com/mad01/code-search-local."
---

# Your code-search MCP shouldn't leave your laptop

A code-search MCP that runs as a remote service sends your queries, and the code they hit, through someone else's machine. I wanted Claude Code to search my repos without that, so I built code-search-local (csl): a code search CLI on top of zoekt, an open source code search engine, with an MCP stdio server built in. No cloud, no auth, no vendor. A binary and your filesystem.

Privacy is the first reason. The index and the search stay on my machine, so no search service ever sees code I haven't published. The lines Claude reads still go to its model, the same as with any file it opens. Latency is the second, because a warm daemon on the same machine answers without a round trip to a service somewhere. It also works offline, on a plane or on hotel wifi that barely works. And there is no lock-in: if I stop working on it, the binary and the index are still on disk and still work.

It didn't start as an argument, though. The first version was a fallback, and I gave its CLI flags the same shape as an existing code-search MCP so it could drop in when that one wasn't available.

The search code first lived in ks (kitty-session), my session manager for kitty tabs, which I wrote about [last month](/blog/kitty-session-manager-for-claude-code/). The first commit landed on April 10 and added `ks search`, `ks count`, `ks read`, `ks query`, `ks index` and `ks doctor`.

It indexes the working tree, not only the git objects, so uncommitted changes are searchable. Each repo gets a fingerprint made of HEAD, the branch and the dirty state, and a change in that fingerprint is what triggers a re-index. A gRPC daemon on a Unix socket keeps the zoekt shards loaded between calls, and it starts on the first search and shuts itself down after 10 minutes idle. Only one daemon runs at a time. When shards change on disk, fsnotify reloads them without a restart. There was also a `ks index --repair` command and a container test suite from the first commit, and later that day the daemon got log rotation, capped at 5 MB.

## The MCP server

The same day I added `ks mcp`, which runs ks as an MCP stdio server. Registering it with Claude Code was one line:

```
claude mcp add --scope user ks -- ks mcp
```

It had five tools at first: `ks_repo_lookup`, `ks_search`, `ks_count`, `ks_read` and `ks_query_validate`. Search and count try the daemon first. Going through the daemon is the point, because the shards stay memory-mapped across MCP calls instead of being opened again for every one. When the daemon is unreachable the MCP process searches the index itself, but it is slower since it has to reopen the shards.

I don't have to start a server for any of this. Claude Code starts `ks mcp` as a child process and talks to it over stdin and stdout, which I wrote about the same day in [MCP stdio is just a subprocess](/blog/mcp-stdio-tools-not-services/).

![The index and the search stay on the laptop, and the lines Claude reads still go to its model](/blog/images/csl-local-mcp-for-code-search-stays-local.png)

On April 15 I added three tools for repo health. `ks_repo_info` reports the branch, the dirty state, how stale the index is and a suggested action. `ks_repo_pull` runs `git pull --ff-only` and refuses on a dirty tree or a detached HEAD unless the call forces it. `ks_repo_reindex` rebuilds a repo's index. Repo lookup also started returning the remote and the host, and with those three that made eight tools.

## Splitting it out

By April 16 it was clear the search had nothing to do with kitty and was useful to anyone with a terminal. So I moved it out of ks into its own tool, csl.

The MCP server, the daemon with its proto, the search package and the `mcp`, `search`, `count`, `doctor`, `index`, `query` and `read` commands all moved. ks dropped a pile of dependencies with them: the MCP Go SDK, zoekt, gRPC, protobuf and lumberjack. The generated proto file alone was 838 lines. The search index tests were 762.

The repo discovery package stayed in ks, because `ks repo` still needs it, so csl got an identical copy and the duplication is on purpose.

The tools kept their shape and took the csl prefix: `csl_repo_lookup`, `csl_repo_info`, `csl_repo_pull`, `csl_repo_reindex`, `csl_search`, `csl_count`, `csl_read` and `csl_query_validate`. From the first search commit to the split was six days.

Some of it isn't great: zoekt is a lot of dependency for a search CLI, and first-run indexing of a big workspace takes a while before the first search can answer. The repo discovery code now lives in two places. And when the daemon is down, every search pays for reopening the shards.

The code lives in its own repo now, at [mad01/code-search-local](https://github.com/mad01/code-search-local), and ks is at [mad01/kitty-session](https://github.com/mad01/kitty-session).
