---
title: "Monthly report: did csl_ask add value"
date: 2026-12-11
slug: csl-ask-monthly-report
description: "One month of Claude Code session transcripts on what csl_ask did and what it cost, set against the session model reading the same files itself."
tags: claude-code, code-search, developer-tools, ai
ai_context: "Monthly report on csl_ask, the bulk-reading tool in csl (github.com/mad01/code-search-local), from one Mac's Claude Code session transcripts over one month. About 1,800 calls, most of them in subagents. The Haiku 5.5 worker read close to 4 million lines over about 11,000 files for about 11 dollars. After an answer, 64% of the time the agent never read a cited file, 29% it read ranges, 7% it read a cited file whole. Estimated with prompt cache pricing at list prices: about 100 dollars for csl_ask against an upper bound of about 2,500 dollars for the session model reading the same lines, roughly 25 times less, and about 1% of the month's estimated 10,000 dollar spend. Limits: one machine, mostly Opus 5.5 subagents, estimates not billed amounts, answer correctness not checked."
---

# Monthly report: did csl_ask add value

A month ago I built `csl_ask`, where a search query picks the files and a cheap worker model (Claude Haiku 5.5) reads them whole. Only the answer goes back to the expensive session model. How it was built is in [the earlier post](/blog/csl-ask-let-the-small-model-read/).

A script read the Claude Code session transcripts on my Mac for the last month, main sessions and subagents. It counted the `csl_ask` calls and what each answer cost. It also looked at what the same agent read after the answer.

There were about 1,800 calls in the month, and nine in ten came from subagents. The Haiku worker read close to 4 million lines over about 11,000 files, for about 11 dollars. A typical call read 5 files and about 2,000 lines, and sent back about 3,600 characters. Most asks covered two or more files.

This is what the agent did after an answer:

| After the answer | Share |
|---|---|
| Never read a file the answer cited | 64% |
| Read a cited file in ranges only | 29% |
| Read a cited file whole | 7% |

Most of the time the agent took the answer and moved on. When it did open a cited file, it mostly read a range. That shows the agent trusted the answer. It does not show the answer was right, and I have not checked that.

## What it cost

A tool result is not paid for once. It is written to the prompt cache once, and then read back on every later request the same agent makes. So its cost is its tokens times the cache write price, plus its tokens times the later requests times the cache read price. Everything here is at list prices. A typical ask answer had more than 50 later requests after it.

![An answer is written to the cache once, and then paid for again on every later request](/blog/images/csl-ask-monthly-report-read-back.png)

Prices are per token, so the lines also had to become tokens. Before pricing, the session doing this report guessed about 10 tokens a line. Calibrated on real usage records it came out at about 19 tokens a line, which is almost double.

| What | Est. cost |
|---|---|
| Haiku worker | about 11 dollars |
| Holding the answers in the session model's context | about 86 dollars |
| `csl_ask` in total | about 100 dollars |
| The same lines read directly by the session model | about 2,500 dollars |

That is roughly 25 times less. But the 2,500 dollars sounded like money saved, and the figure looked very high. So I asked for the month's whole spend to set it against.

At the same list prices the machine did about 110,000 requests in the month. That was about 20 billion cache read tokens and 100 million output tokens, about 10,000 dollars. The 2,500 would be a quarter of that. It is an upper bound and not a saving, as an agent without `csl_ask` would not have read all those files whole. `csl_ask` itself came to about 1% of the month.

![The whole month, reading the same lines directly, and csl_ask, with each square's area drawn to its cost](/blog/images/csl-ask-monthly-report-share.png)

The numbers have limits. This is one machine and one person's sessions, mostly Opus 5.5 subagents. Every dollar figure is an estimate from the transcripts, not a billed amount. The 19 tokens a line may run high, and that moves the totals more than it moves the 25 times.

Whether the answers were right is still open, as I have not checked it. `csl_ask` lives in [code-search-local](https://github.com/mad01/code-search-local).
