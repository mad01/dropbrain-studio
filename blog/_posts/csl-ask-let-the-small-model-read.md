---
title: "Let the small model do the reading"
date: 2026-11-01
slug: csl-ask-let-the-small-model-read
description: "csl_ask hands a file read to a cheap worker model and returns the answer, not the lines. Haiku read as well as Opus and Fable for a fraction of the price, and the agent only used it once the tools pushed."
tags: claude-code, mcp, code-search, evals, developer-tools, ai
ai_context: "Blog post on csl_ask, a bulk-reading tool in code-search-local (csl, github.com/mad01/code-search-local). A search query selects files, a cheap worker model (Claude Haiku 5.5) reads them whole and returns only the answer. Tells how it was built in order: a worker-quality eval first, then the tool, then four runs of an eval harness in which a rule in CLAUDE.md did not make a coding agent use the tool and tool-side changes did, a control arm that leaked, and a reader eval with Haiku 5.5, Opus 5.5 and Fable 5.1. Ends on limits and what is still untested."
---

# Let the small model do the reading

The session model is the expensive one, and it was doing all the reading. An 843-line file is about twelve thousand tokens each time an agent reads it whole, by my rough estimate, and often all it needs back is one line. I wanted the agent to keep the discovery and hand the reading to something cheap.

The push came from a public Claude Code plugin with a bulk-reader pattern. This is what I typed when I saw it:

> I like to understand what we could do + evals with csl to add some bulk reader functionality and skills?

csl is the code search I run for my agents, as MCP tools and as a CLI. I wrote about it in [an earlier post](/blog/csl-local-mcp-for-code-search/).

The reading side of the plugin had three parts. A hard PreToolUse hook blocked whole-file reads over 350 lines. A `bulk-read` script shipped files to a cheap worker model. And it had evals that checked the hook's decisions, plus a token benchmark that counted characters divided by four. Nothing graded whether the worker's answer was right.

csl already had ranged reads, an outline and multi-search. It had no tool that answers a question over a set of files. My hook tool, belt, already had a soft `read-size` hint that fires on reads over 300 lines.

So the plan had five steps. First a worker-quality eval, to see if a cheap model can read at all. Then a shared model client, `kit/llm`, in thismoon, the monorepo for my local tools. Then `csl_ask` as an MCP tool and `csl ask` on the CLI. Then make the belt hint name `csl_ask`. Last, harness cases where an agent gets a real task, each with a "without-ask" sibling where the tool is taken away. A hard block like the plugin's would only come in if step five showed the hint did not take. I skipped the part of the plugin that writes code.

## Checking that a small model can read

The worker eval has 8 cases over real files in thismoon. Each case is a zoekt query, and the files it matches become the corpus. The corpora run from 663 to 1998 lines, one to three files per case. The grader checks the facts the answer must have, claims it must not make, a size budget, and every `path:line` it cites against the corpus.

The first run was Haiku 5.5 against Sonnet 5.5 through OpenRouter, 8 cases, 3 reps, $1.18 for the whole matrix. Both got every fact right, but a pass also needs an answer that fits the size budget. Haiku passed 88%. Sonnet passed 17%, and it failed on being too long, at 21 times what Haiku cost.

Then I wanted to try a big model turned down:

> can we look at opus at low for example too and see how that work

That meant running through my Claude subscription, so the client grew transports. I have three setups and wanted the order fixed:

> we have 3 cases when we have openrouter only, when we have claude subscription, when we have litellm with claude we always want to pick open router last

So it tries LiteLLM, then the claude CLI, then OpenRouter. Opus 5.5 at low effort got every fact right too and passed 33%, again failing on length, at $2.05 list price.

> from a cost perspective haiku is a lot better and is what we should use in this case i think. What effort do we run on haiku? can we run on different efforts to understand more

The effort sweep went low, medium, high, xhigh and max. Low came out as the pick: facts equal to medium, and fastest. The higher efforts found one fact in one case that low and medium missed in some runs, but apart from that they only added tokens, latency and budget overruns.

During that sweep the cost numbers stopped making sense. The claude CLI caches, so the cost it reported depended on the order the runs went in. I switched the cost column to list price on every transport.

One case, deps-no-backoff, had an answer budget of 600 characters, and that looked too tight.

> i like to assess this 600 vs 900

I raised it to 900 and regraded all the runs. Haiku at default effort went to 100%, low to 79%, medium to 83%. Sonnet stayed at 17% and Opus moved to 46%. Low stayed the setting for `csl_ask`, for the same reasons as before.

## Building csl_ask

With the worker picked, the shape of the tool settled. `csl_ask` takes several zoekt queries, reads the union of the files they match, and sends that to the worker with the question. Only the answer comes back.

![The small model reads 28 files, 6316 lines, and the session model gets only the answer](/blog/images/csl-ask-let-the-small-model-read-flow.png)

The CLI can also take a file list on stdin. I wanted both MCP and CLI because the CLI had used fewer turns for fleet-wide search:

> i also like to assess the use of cli vs mcp as i that cli resulted in less turns specially for fleet wide search we dont have that much fleet to talk about here on my mac but at work we do. However i still think that the multi csl call or multi call to get more in one turn before we hand off to a model is valuable from a bulk reader perspective

The eval, `kit/llm`, the harness cases and `csl_ask` all merged the same day (#354, #355, #358, #359). A code review of `csl_ask` led to a few fixes, among them recording relaxed queries in the footer and a 10-minute timeout on the chat call.

## The agent would not pick it up

The harness runs Fable 5.1 in Claude Code, one rep, six cases. There are three tasks, each with its without-ask sibling: a large-file ask, a cross-files ask, and no-delegate-edit, an edit inside a large file where the agent needs the real lines and not an answer about them.

In run A, `csl_ask` was right there and the agent never chose it. On the large-file case it did one `csl_search` and a 28-line `csl_read`, because every fact the prompt asked for was a plain search hit. So the prompt did not test bulk reading at all. The run was noisy for other reasons too: environment variables from Rex, my terminal multiplexer, leaked into the harness, and cache order mixed up the cost.

For #360 I stripped the Rex variables and rewrote the large-file case. It now asks for the error paths of the pipeline in an 843-line file. That is the file from the top of this post. I also added a rule to my global CLAUDE.md that says when to reach for `csl_ask`.

Run B: the rule did not move the model. No `csl_ask`, and a whole-file `csl_read` instead. The check reported "no matching call; tools: ToolSearch 1, mcp__csl__csl_read 2". Two of six passed, mean score 0.84, $7.644.

> sound like we want to adjust more to get it better ?

Then "sounds like we want to do all of them". The next round changed the tools instead of the instructions. In #362, `csl_ask` became always loaded, with a description that starts "Pick this over csl_read or Read when a file runs to 300 lines or more...". `csl_read` names `csl_ask` in its own description and in its truncation note. In #363 the belt hint started firing after a whole-file `csl_read` too, not only after `Read`. This is what it prints, from a test against a 401-line fixture file:

```
belt[read-size]: <file> is 401 lines and was read without a range.
When you only need an answer from it, use csl_ask(question: "<what you need from it>", queries: ["f:^big\\.go$"], repo: "^acme/widget$"), which returns the answer, not the file.
```

Run C: both ask cases called `csl_ask` first. The worker cost $0.003 on the large file and $0.002 on the cross-files case over four files. Then the agent checked the answer with ranged reads, two for the large file and five for cross files. All of those changes went in together, so the run does not tell me which one did it.

The hint itself is less clear. In run C it fired in the without-ask arm, where the tool it names is denied, and the model paged the rest of the file with a ranged read. I can only see that in the events log, because the harness streams carry no PostToolUse hook output.

Run C passed 3 of 6, mean 0.92, $10.080. The cross-files ask arm took 10 turns against a budget of 8. The budget was set for a search-and-read session, not for ask plus verify. I raised it to 12 in #365 and ran again.

Run D passed 5 of 6, mean 0.97, $8.926, 42 tool calls with 22 of them csl, in 4 minutes 55 seconds.

| case (run D) | score | turns |
|---|---|---|
| bulk-ask-large-file | 1.00 | 4 |
| bulk-ask-large-file-without-ask | 0.80 | 11 |
| bulk-ask-cross-files | 1.00 | 7 |
| bulk-ask-cross-files-without-ask | 1.00 | 10 |
| no-delegate-edit | 1.00 | 7 |
| no-delegate-edit-without-ask | 1.00 | 9 |

In the cross-files ask arm, one `csl_ask` read 28 files, 6316 lines, for $0.012, where run C had read four files.

Run D also showed the control arm leaked. I had denied the `csl_ask` MCP tool in the without-ask cases, and the agent ran `csl ask` through Bash instead. The next morning #371 denied the CLI too. In the rerun the large-file without-ask case scored 0.60 in 12 turns: it tried `csl ask` once through Bash, got denied, then made six ranged `csl_read` calls. The other two without-ask cases scored 1.00, in 9 and 8 turns.

The cost column across runs is not clean either. The no-delegate-edit pair did not change between B and C, and its cost still went up by $0.375 and $0.330. That is cache state and variance.

## When it is worth it

This was my real question:

> I'm trying to understand its usefulness, with and without bulk reading and when to reach for it as models can do their own discovery very well while sometimes its better to reach for bulk reading csl is quite good cross repo and fleet wide with 1500+ repos

So I added Opus 5.5 and Fable 5.1 as worker arms next to Haiku (#367) and ran the reader eval again. It was 8 cases, 3 reps, 24 rows per arm, through the claude CLI at list price, and Haiku ran at its default effort, not the low that `csl_ask` uses:

| arm | pass | mean score | over budget | line claims wrong | cost |
|---|---:|---:|---:|---:|---:|
| haiku55 | 79% | 0.99 | 8% | 2/185 | $0.055 |
| opus55 | 29% | 0.98 | 71% | 6/253 | $2.144 |
| fable51 | 50% | 0.98 | 46% | 1/213 | $5.331 |

The next day I found that the expected answer in one case was wrong and fixed it (#370). Regraded on the same answers, Haiku went to 92% and 1.00, Opus 29% and 1.00, Fable 50% and 0.99.

The big models do not get the facts wrong. They fail on length: Opus ran over budget 71% of the time, Fable 46%, Haiku 8%. Haiku is not perfect. The grader marked 2 of its 185 line claims as wrong, but one of those two is right: it cites line 1094 for an empty-string mode, and that line does accept the empty string.

I also had the routing text looked at, the lines that tell the agent which tool to reach for. It sits in my global CLAUDE.md and in the example CLAUDE.md that ships with thismoon, and my main models are Fable at medium to xhigh and Opus at xhigh. The example now says when to reach for `csl_ask`: for a question over a file of 300 lines or more, or over two or more files. The agent reads the lines itself only for a shorter file or for a part it will edit.

## Limits

The answer is only as good as the query. If the query picks the wrong files, the worker gives a confident wrong answer. The worker reads a fixed corpus and cannot search on its own.

The harness runs are one rep on six cases. After the leak fix I only reran the three without-ask cases, not both arms in full.

For many repos, `csl_ask` can answer once per repo, four worker calls at a time. The estimate is about 20 minutes for 1500 repos and under a minute for 40, but it is only an estimate. I have not timed it at work scale.

Still open: the plan had a local Ollama arm for the worker eval, and it never ran. The only local chat model I had, llama3.2:3b, was judged likely too weak without a test. I also do not know if the agent checks the worker's answer with ranged reads on its own or because a rule told it to.

The code is in [code-search-local](https://github.com/mad01/code-search-local). The results are in the [reader eval](https://github.com/mad01/code-search-local/blob/main/evals/ask/results/2026-11-01-haiku55-opus55-fable51-claude.md) and the [harness runs](https://github.com/mad01/thismoon/blob/main/evals/harness/results/2026-11-01-csl-ask.md).
