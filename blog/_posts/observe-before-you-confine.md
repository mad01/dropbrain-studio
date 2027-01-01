---
title: "Watch what a tool does before you sandbox it"
date: 2027-01-01
slug: observe-before-you-confine
description: "Some tools I do not trust, and for others I am not sure what access they need. srtspec observe runs a process on macOS without blocking it, logs what the sandbox would have denied, and suggests the config."
tags: claude-code, mcp, sandboxing, security, macos, developer-tools
image: "/blog/images/observe-then-block.png"
ai_context: "Blog post about srtspec observe and srtspec audit --suggest, two additions to srtspec (github.com/mad01/srtspec), a Go tool that renders access manifests to settings for Anthropic's sandbox runtime (srt) on macOS and launches processes under it. Observe shipped in srtspec 0.6.0 and the suggest mode in 0.7.0. Observe rewrites the seatbelt profile so that everything is allowed and what the real policy would have denied is reported to the kernel log, with no root needed; the srt proxy lets every host through and logs the ones off the allow list. There are two uses: seeing what an untrusted tool sends before blocking it, and finding the access a trusted tool needs. The post tells the build in order, including report lines that are never stored and need a live log stream, a filter that was too loose and gave a false finding, and a shell path that was dropped because observe takes about 3.7 seconds for a no-op against 0.15 for run. Two real runs: the humanizer MCP server, whose manifest turned out to be complete, and the csl MCP server, started from a near-empty manifest, which gave 13,823 grouped rows and one request to a Datadog log intake host. A second pair of runs showed it comes from the claude command line program that one csl tool starts: it is Claude Code's documented default metrics, and it stops when CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 is set. It also gives the steps for a launchd service. Limits: nothing is blocked during an observe run, proxy rows carry no process name, only exercised code paths show up, csl has not yet been run confined with a finished manifest, and it is macOS only, checked on macOS 26."
---

# Watch what a tool does before you sandbox it

Sometimes I don't trust a tool, and sometimes I trust it but I'm not 100 on all the files and folders and hosts it needs. In both cases I now run it once with nothing blocked and a log of what it does, and write the sandbox config from that log.

I run my local MCP servers and small web services inside Anthropic's sandbox runtime, [srt](https://github.com/anthropics/sandbox-runtime). Each process has an access manifest, and a Go tool called [srtspec](https://github.com/mad01/srtspec) renders it to srt settings and launches the process with `srtspec run`, installed as `srt-run`. I wrote about that part in [an earlier post](/blog/sandboxing-local-services-and-mcp-servers/). What it did not solve is where the manifest comes from. I would confine the process, watch it break, read the denial, widen the manifest and try again, one denial at a time.

So I asked for this:

> can we assess how to enable sandboxing with srtspec run, it might be that we can add a srtspec run in monitoring mode where we can run something passive but log. this is intended to be used to first understand and also to audit what is used.

![Under observe the gate is open and a log writes down what passes. Under run the gate is shut, and only what I kept gets through.](/blog/images/observe-then-block.png)

## Allow everything, report what would be denied

srt has no log-only switch. I had the source read to be sure, version 0.0.83. On macOS it builds a seatbelt profile that starts with `(deny default ...)` and hands it to `/usr/bin/sandbox-exec`. And its own log monitor only keeps lines that contain "deny".

Other tools that record what a process touches on macOS use `eslogger` or `fs_usage`, and both need root. The workflow I wanted exists on Linux, where AppArmor has a complain mode that logs and does not block, and `aa-logprof` turns that log into profile lines.

There is a way to get the same on macOS without root, and I found nobody using it. A seatbelt rule can carry `(with report)`. If you rewrite the profile so the default is `(allow default (with report))`, and turn every `(deny ...)` rule into an `(allow ... (with report))`, the kernel lets everything through and logs it. The normal allow rules stay as they are, so they log nothing. What ends up in the log is only what the real policy would have denied.

The first probes found no log lines at all. We had looked with `log show`, and these lines are never stored, so it finds none. Only a live `log stream` sees them, and it has to be running before the process starts.

Then the spike gave me a finding that was false. It said one MCP server ran `launchctl` 20 times. Every process under srt gets a log tag that ends in the same `_SBX`, and our filter matched on that ending. So it picked up lines from every sandboxed process on the machine. The part that is unique is the random string before it.

With that fixed it went into srtspec as `srtspec observe`, which takes the same arguments as `srtspec run`. Only the command word turns it on. There is no environment variable, marker file or settings key for it. It also says what it is when it starts:

```
$ srtspec observe ~/.config/srt/humanizer.json \
    ~/code/bin/humanizer mcp
srt-run: humanizer runtime bun observe: NOT confined,
  would-be denials go to
  ~/.local/state/srtspec/observe/humanizer.jsonl
```

If the log stream is not up within 10 seconds, observe refuses to start, because then nothing would be recorded.

Hosts go another way, as srt filters those in a proxy. Under observe the proxy lets every host through and logs the ones that are not on the allow list. srt also has a second guard that refuses names pointing back at your own machine, and I asked if those could pass too. "let it through and log it". The first version opened the address for 250 ms, which broke on tunnels that are kept alive. So now that exact address and port stays open for the rest of the run.

I had asked about three kinds of process: MCP servers, services, and the commands a model runs in a shell. The last one did not work out. A command that does nothing takes 0.15 seconds under `run` and about 3.7 under `observe`, so wrapping every shell command an agent runs would add around 3.5 seconds to each. Putting the whole agent session under one observe run doesn't work either. macOS does not let a sandboxed process start another sandbox, so every MCP server that starts sandboxed would break:

```
sandbox-exec: sandbox_apply: Operation not permitted
inner exit=71
```

I dropped it. The need is to understand what config is needed, and when we know that we make the config and use `run`, so observe is temporary anyway.

## A tool I trust

`srtspec audit <label>` groups the log into a table, and with `--suggest` it prints the manifest lines that would stop the denials, each with the rows behind it. The first version of suggest was too generous. From a single row it printed `allowAppleEvents: true` as a normal line to add, and srt's own schema says that key removes code-execution isolation. Two review rounds found 17 points, all of them about suggestions that were too wide. Broad switches and whole directories now come out as comments only, and a wildcard from the log never becomes a line.

I tried it on [humanizer](https://github.com/mad01/humanizer), my MCP server that looks for AI-writing patterns in text. It already had a manifest. All 16 of its tools were called once under observe and all 16 answered. And this is what suggest had to say, without its header and a list of sysctls that srt has no setting for:

```
$ srtspec audit humanizer --suggest
reads:
  # 3x vale file-read-data, 2x humanizer file-read-data
  - ~/.CFUserTextEncoding
extra:
  network:
    allowMachLookup:
      # 3x vale mach-lookup, 2x bash mach-lookup (from the launch),
      # 2x humanizer mach-lookup
      - com.apple.diagnosticd
```

That is noise. Programs on macOS read that text encoding file and look up that diagnostics service when they start, and humanizer works with both denied. Three of its tools call a language model over the network, and those hosts are not in the output because the manifest already allows them. So the manifest was complete, and I added nothing.

## One request to Datadog

csl, my local code search, was the other kind of case. It had no sandbox config at all. I started its MCP server from a near-empty manifest that allowed reads of its own binary folder, writes to temp and no hosts. The first try was wasted, as the wrapper was started without the `mcp` argument and csl just printed its help text. On the second, 15 read-only tools were called and all 15 answered.

The log had 13,823 grouped rows. Most were reads of my code folder, by csl and by the `git` it starts, which is what a code search should be doing. The network rows were fewer:

```
COUNT  SRC     PROC    OP                TARGET
7      kernel  csl     network-outbound  ~/.config/csl/search-daemon.sock
6      proxy           network-host      api.anthropic.com:443
2      proxy           network-address   csl.this:80
                                           (resolved to a loopback address)
2      proxy           network-host      csl.this:80
1      kernel  csl     network-outbound  remote:*:11434
1      proxy           network-host      http-intake.logs.us5.datadoghq.com:443
```

`csl.this` is my local name for csl's own web page, and 11434 is the local Ollama server it uses for embeddings. The last row is a Datadog log intake host, and nobody had gone looking for that. I wrote csl, and there is no such host in its source.

One of its tools, [csl ask](/blog/csl-ask-let-the-small-model-read/), starts the `claude` command line program as a worker. That program shows up in the same log under its own name, reading its skills and plugins and writing session files. And it starts the macOS `security` tool, which read the keychain. I think the Datadog request came from `claude` too. The log has `claude` running for about 2 seconds, and the request sits inside that window, 3 milliseconds after the last of its six calls to `api.anthropic.com`. A proxy row has no process name, so that alone is not proof.

So I ran that one tool twice more under observe, once as it is and once with Claude Code's switch for non-essential traffic set. These are the hosts each run asked for:

```
# as it is
   6 api.anthropic.com:443
   1 http-intake.logs.us5.datadoghq.com:443

# CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
   2 api.anthropic.com:443
```

With the switch set the Datadog request is gone, so it was `claude`. It is also expected. Claude Code's [data usage page](https://code.claude.com/docs/en/data-usage) says it sends metrics on latency, reliability and usage to Anthropic and to "third-party logging infrastructure", and that these never include your code, prompts or file paths. The page does not name the vendor, and observe did. `DISABLE_TELEMETRY=1` turns the metrics off, and `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` turns off all non-essential traffic at once.

If I had written this manifest by guessing I would have listed the code folder, csl's config folder, the Ollama models and the two local ports. I would have missed that a whole second program comes along with one tool.

Suggest lists the Datadog host like any other host:

```
  # 1x proxy network-host
  - http-intake.logs.us5.datadoghq.com:443
```

It does not know what telemetry is. I have to decide that, and for a tool you don't trust this is the line to look for. Leave it out of the manifest and `run` refuses the request. I have not finished the csl manifest or run csl confined yet, so I haven't seen how it behaves with that host refused.

## A service that launchd keeps alive

Services under launchd need one more trick. I run mine through a small service manager, [t-man](https://github.com/mad01/t-man), and the one I tried was a small status page service. Stopping it and starting it by hand under observe failed twice, because launchd restarted the original within a second and it took the port:

```
listen tcp 127.0.0.1:7426: bind: address already in use
```

What worked was to let launchd start the observed one:

```
$ t-man add --name status -- \
    ~/code/bin/srtspec observe ~/.config/srt/status.json \
    ~/code/bin/status serve --port 7426
```

1. Register the service again with the same `t-man add` line, with `srtspec observe` in place of `srt-run`.
2. Use the service for a while.
3. Run `srtspec audit <label> --suggest`.
4. Put the lines you can explain in the manifest.
5. Register the original line again.

The service is not confined between the first step and the last. Mine ran for about 80 seconds, and the status binary itself needed nothing new. The 53 rows came from tools it starts, such as `launchctl` and `osascript`. I suspected from this that its notification banners were failing under the real policy, since `osascript` had asked for about 15 system services that are denied. A test banner was delivered fine.

## What observe does not do

It does not protect you. A tool you don't trust runs with your full access while you watch it, and whatever it sends is really sent that one time.

It also only sees what the run exercised. A tool that phones home once a week, or from a feature you never touched, won't show up. The kernel counts are minimums as the log stream can drop lines. Suggest reads only the log, so it can propose a path that the manifest denies on purpose, such as an `.env` file, and you have to read the lines before you add them.

Suggest copies a few of srt's internals, such as its list of protected paths, and if srt changes those the suggestions go wrong without a test noticing. The last round of fixes to it was checked by the session that wrote them, with no fresh review after. All of this is macOS only, and I have only checked it on macOS 26.

The commands my coding agent runs in its shell are still neither observed nor confined by any of this.

`observe` is in [srtspec](https://github.com/mad01/srtspec) from 0.6.0 and `audit --suggest` from 0.7.0. The design decision is recorded in [thismoon](https://github.com/mad01/thismoon).
