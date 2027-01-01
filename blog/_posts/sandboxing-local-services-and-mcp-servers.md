---
title: "A local MCP server runs as you"
date: 2026-11-11
slug: sandboxing-local-services-and-mcp-servers
description: "Claude Code's sandbox covers shell commands, so a local MCP server or web service runs with your full access. I moved mine onto Anthropic's sandbox runtime, with one access manifest per process."
tags: claude-code, mcp, sandboxing, security, macos, developer-tools
ai_context: "Blog post on confining local MCP servers and local web services on macOS with Anthropic's open source sandbox runtime (srt, version 0.0.81, a beta research preview). It tells how the author replaced hand-written seatbelt profiles and a home-made denial watcher with srt across both of their Macs in October 2026, and the problems hit on the way: a watcher bug under bash 3.2, a temp directory srt never creates, settings files a sandboxed process could rewrite, rejected wildcard hosts, git and symlink reads, and proxy refusals that look different from kernel refusals. It describes the setup now in github.com/mad01/thismoon: one access manifest per process (spec.access in service-info.yaml or a standalone access.yaml), the srtspec tool that renders manifests to srt settings, fails CI on drift, launches processes (installed as srt-run) and explains the effective policy, a machine-local layer that may only widen access, and a watcher that records denials in a ledger. A worked example shows real output: a denied file read, a denied request, a drift check, widening, and the guard messages. It states the limits: srt is a 0.0.x preview, denial reporting is lossy, two features stopped working under the sandbox, and one service keeps Apple Events on."
---

# A local MCP server runs as you

A local MCP server is a process on your machine, and it runs as you. Claude Code's [sandbox](https://code.claude.com/docs/en/sandboxing.md) wraps the shell commands the agent runs. It does not wrap the MCP servers the agent talks to, or the small web services running next to it, so each of those can read your home directory and call any host unless something else stops it.

![The sandbox wraps the shell commands, while MCP servers and local services can reach your home directory and any host](/blog/images/sandboxing-local-services-and-mcp-servers-outside.png)

I already had something else. It was a set of hand-written macOS seatbelt profiles, launched through `sandbox-exec`, plus a home-made watcher called sandbox-watch that read kernel denials and told me about them. In October I decided to drop both for Anthropic's open source [sandbox runtime](https://github.com/anthropics/sandbox-runtime), srt. My reason, as I typed it when I started: we want better watch feedback than we have in our own tooling, and I think leaning on this is better as this is maintained more and I spend less on this myself. It had to work on both my Macs, the personal one and the one with my work profile.

## Moving the processes onto srt

The first day went to the MCP servers and the tools around them. Each process got one JSON settings file. A new launcher, `srt-run`, starts the process under srt and tags every denial with the process label. The watcher uses that label to say which process was refused. I also wanted denials to keep going to my local event log service, the way they did before.

The smoke tests turned up a bug in the watcher, and it was an old one. I had believed it worked. Under the bash 3.2 that ships with macOS, `read -t` reports a timeout the same way it reports end of stream. So the loop thought `log stream` had ended, restarted it on every tick, and missed most of the denials it was there to catch. Running `log stream` behind a FIFO (a named pipe) fixed it. Small bug.

srt 0.0.81 had its own surprises. It sets the child's `TMPDIR` to `/tmp/claude` but never creates that directory. The first sandboxed tool to write a temp file died:

```
create temp file: open /tmp/claude/humanizer-....md: no such file or directory
```

The launcher now sets `CLAUDE_CODE_TMPDIR` and creates it before the child starts.

The settings files were worse. A settings file inside the sandbox's own write area can be rewritten by the process it confines, which widens the next launch. Putting srt's `denyWrite` rule on a symlink didn't help either. That protects the target only, and the link itself could still be swapped: `mv` over it, `ln -sf`, and `unlink` all succeeded. So every settings file moved into one directory that sits outside every write allow list.

Then a pile of smaller ones. srt rejects `*` and `*:443` in `allowedDomains`, so when a wrapper needs a host that only one machine has, it passes that host in `SRT_RUN_ALLOW_DOMAINS` and the launcher merges it in. git died with `fatal: unable to access ~/.gitconfig: Operation not permitted` under a read deny on home. The services that hit it got `GIT_CONFIG_GLOBAL=/dev/null`. Seatbelt checks the resolved path, so for a linked dotfile, `allowRead` has to name the symlink's target too.

A blocked host does not look like a blocked file. srt routes network traffic through a proxy, and a refused host comes back as `CONNECT tunnel failed, response 403`, never `Operation not permitted`. Denial detection has to match both. CI caught one more on the first run: the watcher used `base64 -D`, which exists on macOS and not on the Linux runner, so it became `-d`.

![The kernel refuses a file and srt's proxy refuses a host, and each gives its own error](/blog/images/sandboxing-local-services-and-mcp-servers-refusals.png)

Next came the Go services that run under a service manager. I asked what it would take to put them under srt too, because even if go packages feel less risk I would still want srt for them. Five local services moved that afternoon, all of them loopback only, each with its own read and write sets and its settings shipped beside the recipe that installs it. Two features stopped working under the sandbox: a recall judge in one service, and terminal sessions in present, which serves my briefing pages.

## One access manifest per service

By then each service had a JSON file in srt's format. Nothing more. I wondered if we could build a simpler manifest, one that defines the access each service needs and lives in that service's own directory, so the expectation of host or public access sits close to the code. We want the option to give a default spec and then have the ability as a user to expand it.

That became `spec.access`. It sits in each component's `service-info.yaml`, or in a standalone `access.yaml` for things that have no service file. A small Go tool, `srtspec`, renders it. The output is srt settings JSON. CI fails when the rendered file and the manifest drift apart. On each machine, a local layer can add access on top of the default, and the launcher refuses a layer that tries to take any away. Three more services moved onto manifests the same day, and the watcher learned to rotate its denial ledger and collapse repeated ignored lines.

I also asked whether running srt's parent process under bun instead of node would use less memory. My first answer was "leave as is for now". Later that day I changed my mind. With bun installed, the srt parent dropped from about 83 MB to about 48 MB resident.

The next morning I looked at where all this lived. Part of it was in my private machine config, and if I have it private it has less value. So the explanation moved into [thismoon](https://github.com/mad01/thismoon), the public repo that already had the launcher, with company and internal DNS names kept out. That turned into a decision record, a walkthrough with an example, a line in the README saying the fleet runs sandboxed, and `srtspec verify` as one drift gate. The shell launcher also had a lot of nested bash `if`s. `srtspec run` took over its work and `srt-run` became a thin script that calls it, so the widening rules exist once, in Go. Three days later `verify` started failing any service that registers without `spec.access`. The last piece, the `srt-run` command itself, moved in November from the speech service's recipe to the srtspec recipe, both in thismoon.

When I wrote this, `srtspec verify .` in thismoon reported seven services: brain-serve, deps, events, moondb, present-serve, speak-web and status, each rendered from its `service-info.yaml`. The two MCP servers wrapped in the public repo are humanizer and present.

## A denial, start to finish

For this post I ran a demo process with a tight manifest and its settings at `~/.config/srt/demo.json`. I asked it to read the first line of the thismoon README with `head`, then fetch a page with `curl`. Both were refused:

```
srt-run: demo runtime bun
head: /Users/me/code/src/github.com/mad01/thismoon/README.md: Operation not permitted
srt-run: demo runtime bun
curl: (56) CONNECT tunnel failed, response 403
```

Two refusals. The file read is the kernel's. The request is the proxy's 403. The watcher wrote these lines to its ledger:

```
2026-11-14 10:11:02	IGNORED	demo · head(42359) · sysctl-read · kern.iossupportversion	ignore-list
2026-11-14 10:11:02	ALERT	demo · head(42359) · file-read-data · /Users/me/code/src/github.com/mad01/thismoon/README.md
2026-11-14 10:11:02	IGNORED	demo · curl(42370) · mach-lookup · com.apple.diagnosticd	ignore-list
2026-11-14 10:11:02	ALERT	demo · curl(42370) · file-read-data · /Users/me/Library/Preferences/ByHost/.GlobalPreferences.<id>.plist
2026-11-14 10:11:02	ALERT	demo · curl(42370) · file-read-data · /Users/me/Library/Preferences/.GlobalPreferences.plist
2026-11-14 10:11:02	ALERT	demo · curl(42370) · file-read-data · /Users/me/Library/Preferences/.GlobalPreferences_m.plist
2026-11-14 10:11:02	ALERT	demo · curl(42370) · mach-lookup · com.apple.SystemConfiguration.configd
```

The README line is the one I wanted to see. The rest is what a plain `curl` touches on its way out: three preference files under `~/Library` and a configd lookup. Noise that is known goes on the ignore list and shows up as `IGNORED`. Anything new comes up as `ALERT` until I decide what it is. If you watch denials by hand, call `/usr/bin/log stream`. Bare `log` is a zsh builtin, and it fails.

Then I widened the manifest to allow the README and example.com, without rendering. The drift check caught it, and passed again after a render:

```
srtspec: demo.json drifted from access.yaml; run srtspec render
check exit 1
ok: demo.json matches access.yaml
check exit 0
```

After the widening, `head -1` printed `<p align="center">`, the README's first line. `curl` to example.com printed `200`. `curl` to example.org still got `CONNECT tunnel failed, response 403`, printed `000`, and exited 56, because only the one host was added.

`srtspec explain demo` shows the policy a launch will actually get. I ran it with a machine-local layer and `SRT_RUN_ALLOW_DOMAINS=api.example.net` set. It prints each rule with where it came from: base, local or env. So `~/notes` shows as coming from the local layer and `api.example.net` from the environment.

Then the guards. A local layer that tries to deny something, or to open the whole home directory, is refused at launch:

```
srtspec: srt-run refuses to launch demo: .../.config/srt/demo.local.json: filesystem.denyRead is not allowed; the layer may only widen; filesystem.allowRead "~" would lift the ~ deny; filesystem.allowRead "~" would remove the deny on ~
```

A manifest with a bare wildcard host, or a typo in a field name, fails before it renders:

```
srtspec: bad.yaml: access: egress "*": a bare * allows every host; name the hosts
srtspec: bad.yaml: access: access: line 3: unknown field "reed"
```

## Limits

srt is a 0.0.x "Beta Research Preview". The config format may change.

The ledger is lossy. The kernel throttles denial reports per executable and deduplicates them per operation and target, so repeats never reach the watcher. The last check after the first migration showed 33 `IGNORED` and 0 `ALERT`, and I read that with this in mind.

Of the two features that stopped working, present's terminal sessions are still off. The service with the recall judge left the repo at the end of October. present's MCP server also keeps `allowAppleEvents: true` so it can open URLs as before. The srt docs warn that this lets the sandbox launch other apps, and those apps run unsandboxed, which is a hole I chose to keep for parity with how present worked before. Handing URL opening to a separate opener tool, so present can drop that flag, is a follow-up I have not done.

A host that only one machine needs lives in the launch wrapper, outside the manifest, so the manifest is not the whole story for that service. At the time of the first migration, the speech engine's install step also bypassed `srt-run`, so its local widening layer never got merged. A hook that renders the local layer from my machine config is deferred until I have a real need for it.

The tool is in [mad01/srtspec](https://github.com/mad01/srtspec). The walkthrough is [docs/SANDBOXING.md](https://github.com/mad01/thismoon/blob/main/docs/SANDBOXING.md) in [thismoon](https://github.com/mad01/thismoon), and decision records 0027 (the access manifest as source of truth) and 0028 (the sandbox runtime replaces seatbelt) are in its `docs/adr/`. Anthropic's own [post on Claude Code sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing) covers their side of it.
