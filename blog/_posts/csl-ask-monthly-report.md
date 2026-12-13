---
title: "Monthly report: did csl_ask add value"
date: 2026-12-11
slug: csl-ask-monthly-report
description: "One month of Claude Code transcripts on what csl_ask did and what it cost against reading the files. The guard I built to push agents to it failed, and it gets adjusted."
tags: claude-code, hooks, code-search, developer-tools, ai
ai_context: "Monthly report on csl_ask, the bulk-reading tool in csl (github.com/mad01/thismoon), from one month of Claude Code session transcripts on one Mac (2026-11-13 to 2026-12-13). Covers the large-read guard in belt (thismoon pull request 428), which refuses a whole Read of an indexed file of 300 lines or more and hands over a ready csl_ask call. It refused 810 reads; 47 were followed by csl_ask on that file and 614 by a ranged read, and agents read 87 percent of the refused lines anyway. The csl_ask share of read calls stayed at 8 percent before and after. csl_ask ran 1,793 times; in 64 percent of answers the agent never read a cited file. Estimated at list price, asks cost about 97 dollars against an upper bound of 2,547 for reading the same lines directly, while the guard saved about 5 dollars. The whole month on the machine was about 10,063 dollars. Two guard changes are decided and not built: count ranged reads and refuse past about half a file, and raise the threshold to about 600 lines. Ends on limits and open questions."
---

# Monthly report: did csl_ask add value

A month ago I put a guard in front of large file reads, to push my agents toward `csl_ask`. Then I never looked at what it did. When I finally counted, the guard had refused 810 reads, and the agents had read 87% of those lines anyway.

`csl_ask` is from [an earlier post](/blog/csl-ask-let-the-small-model-read/). A search query picks files, a cheap worker model (Claude Haiku 5.5) reads them whole, and only the answer goes back to the expensive session model. That post ended on a soft hint in belt, my hook tool. The hint is called `read-size`. It fires after a whole read of a file of 300 lines or more, and it names `csl_ask`. I wrote then that a hard block would only come in if the hint did not take.

It did not take. On 2026-11-12 I wrote a ticket about it. The rule "ask the bulk reader before reading a large file" lived in prose, plus a hint that fires after the read. After the read the tokens are already spent. Sessions followed the rule for about one in four large reads. Over 14 days on one machine there were 48 `csl_ask` calls and at least 143 direct reads that returned 300 lines or more. At least 6 of them returned 1,000 lines or more. The 29 bulk-reader answers I could price had covered 56,274 lines for 0.18 dollars in total.

An eval on Fable 5.2 and Opus 5.5 showed the prose rule works when the model sees it. With the rule, both models asked the bulk reader about a named 1,150-line file. Without it, both read the file. The ticket put it in one line: "The gap is enforcement."

So the plan was a guard that runs before the read and not after. It is called `large-read`, and it runs as a PreToolUse hook on `Read`. It refuses a read with no offset and no limit of a text file of 300 lines or more, in a repo csl indexes. A ranged read passes, since an edit needs the real lines. A file outside the index passes. A file the agent already edited or wrote passes too, and the guard finds that in the agent's own transcript. A subagent built it as [pull request 428](https://github.com/mad01/thismoon/pull/428), and it merged the same evening. What I typed then was "428 is green". The next day two fixes went in (437 and 451). The guard and the hint now covered linked git worktrees, and the guard let through files csl skips.

The ticket also had open questions. One asked if a refusal was worth the extra turn it costs, or if a hint before the read was enough. Another was "A ranged read as the escape may be enough." And the list of what done means had this: "A before and after count of large whole-file reads from real transcripts." I did not make that count. For a month the guard ran in every session and subagent on the machine, and nobody looked at what it did.

## Counting a month of transcripts

When I came back to it, this is what I typed:

> Can we look at claude session history and the large read large-read event from csl that directs models to use csl ask instead how this has worked last 30 days.

The source was the raw Claude Code session transcripts on my Mac, 2,416 files from main sessions and subagents. The first count was wrong. A search for the text `belt[read-size]` matched 1,747 of 2,141 recent transcripts. My global instruction file names that hint, and every session loads the file, so nearly every transcript held the string. A tighter pattern on the hint's own sentence still hit the wrong things. The first hit was an agent reading the story notes for the earlier post. Others were belt test files that quote the hint.

The real records turned out to be two kinds. The guard shows up as a failed tool result that starts with "PreToolUse:Read hook error: belt[large-read]". The hint shows up as a hook attachment record. From there the scan was simple. For each refusal it found the refused call. Then it looked at the next six tool calls by the same agent and took the first one about that file. It also added up which lines of the file later ranged reads covered, for the rest of that agent's run. That was set against the file's real line count, taken from the read results.

## What the guard did

This is the refusal an agent sees. The file is in this blog's repo, and I shortened its path:

```
PreToolUse:Read hook error: belt[large-read]: blog/build.py has 300 lines or more, and a Read without offset and limit puts all of them in context.
When you need an answer from it, ask instead: csl_ask(question: "<what you need from it>", queries: ["f:^blog/build\\.py$"], repo: "^mad01/dropbrain-studio$") returns the answer, not the file.
When you will edit it, Read the region with offset and limit: a ranged read passes this guard.
```

From 2026-11-13 to 2026-12-13 the guard refused 810 whole reads. 803 of them were in subagents and 7 in a main session. By model, Opus 5.5 had 776, Fable 5.2 had 33 and Haiku 5.5 had 1. The busiest day was 2026-11-21 with 93 refusals. In the same window the `read-size` hint fired 24 times, after reads that got through.

This was the first call about the file after each refusal:

| Next call | Count | Share |
|---|---|---|
| Ranged read of the same file | 614 | 76% |
| Shell command on the file (head, sed, grep, cat, tail) | 97 | 12% |
| `csl_ask` about the file | 47 | 6% |
| No further call about the file in the next six | 28 | 3% |
| Outline, search, other | 13 | 2% |
| The same whole read again | 11 | 1% |

The refusal hands over a ready `csl_ask` call, and 47 of 810 took it. Counting to the end of each agent's run it was 71. The ticket guessed a ranged read as the escape may be enough. The escape was the main road, at 614 of 810. Over the rest of the runs the shell commands on refused files were head 123, sed 87, grep 73, cat 27, tail 23 and python 12. The grep calls are targeted lookups and not a way round the guard, but I did not split the others further.

For 762 refusals I know the file's line count from a later read result. The median refused file was 425 lines, and the largest was 1,737. In 562 of them (74%) the agent ended with 90% or more of the file in context through ranged reads. Another 133 got 50 to 90%, 59 got 10 to 50%, and 8 got under 10%. The median share read was 99.7%. The refused files held 364,440 lines, and 318,878 of them were read in ranges afterwards. That is 87%.

Some of that is fine. The agent later edited the refused file in 478 of 810 refusals (59%). A ranged read before an edit is what my rules ask for. But the reads with no edit look the same. Of the 289 known-size refusals with no later edit, 223 (77%) still ended with 90% or more of the file in context. Of the 332 refusals with no later edit, 31 (9%) went to `csl_ask` first.

The share of `csl_ask` among all read-type calls did not move either. Counting `Read`, `csl_read` and `csl_ask`, it was 8% in the 10 days before the guard and 8% in the 30 days after. Whole reads of 300 lines or more still got through for files the guard passes, such as already edited files, files outside the index and plain text logs. There were 236 of them in the window, 120,976 lines. In the 10 days before the guard there were 96, 43,582 lines.

So the belief the guard was built on did not hold. Refusing the whole read and handing over the ask call did not make the agents ask, and most of them paged through the file instead. When the numbers came in I said I wanted that in the post:

> i do like to show that we failed and needed to adjust to improve that feels nice that we admit.

## What the asks did

The guard failing does not say much about `csl_ask` itself, so the next thing I typed was "can we look at the value of ask".

In the same month `csl_ask` ran 1,793 times, 1,775 through the MCP tool and 18 through the CLI. 1,606 of those calls were in subagents. Most of them had nothing to do with a refusal. 1,474 answers carried a cost footer, and across them the Haiku worker read about 3.9 million lines over 10,888 files, for about 11.5 dollars. The median call read 5 files, about 2,030 lines. The median answer that came back was about 3,600 characters.

A second scan looked at what the agent read after each answer, over 1,473 answers with a cost footer. In 938 of them (64%) the agent never read a file the answer cited, for the rest of its run. In 431 (29%) it read a cited file in ranges only, and in 104 (7%) it read one whole. 207 asks were over a single file, with a median of 575 lines, and in 176 of them the agent never opened that file afterwards. The rest were spread out: 599 asks over 2 to 5 files, 580 over 6 to 20, and 87 over more than 20.

Never reading a cited file shows the agent trusted the answer. It does not show the answer was right, and I have not checked that here.

## What it cost

Then I wanted the money side:

> in the blog post i also like to actually look at the cost difference of what csl ask did compared to large file reads given the data we have in old sessions.

A tool result is written to the prompt cache once. After that it is read back from the cache on every later request the same agent makes. So its cost is its tokens times the cache write price, plus the number of later requests times the cache read price. List prices per million tokens are 8 dollars to write and 0.20 to read for Opus 5.5, and 16 and 0.20 for Fable 5.2.

Before pricing anything, the session guessed about 10 tokens a line and said the worker had read about 39 million tokens. Calibrated on 1,892 real tool results, from the cache write tokens the next request reported, it came out at 18.9 tokens a line. So about 74 million tokens. Every dollar figure below is an estimate from this method and not a billed amount.

| What | Count | Lines | Est. cost |
|---|---|---|---|
| `csl_ask`: Haiku worker, from the cost footers | 1,474 answers | 3,949,475 read by the worker | 11.49 dollars |
| `csl_ask`: holding the answers in the session model's context | same | about 2.6 million tokens | 85.77 dollars |
| The same lines read directly by the session model | same | about 74 million tokens | 2,547 dollars |
| Ranged reads of refused files | 1,370 reads | 332,224 | 167.89 dollars |
| The extra turn each refusal cost (context re-read plus the reply) | 811 | | 20.49 dollars |
| Had each refusal been one `csl_ask` instead | 811 | | about 36 dollars |
| Large whole reads the guard let through | 182 | 99,346 | 47.38 dollars |

The asks cost 97.26 dollars in total, the worker plus holding the answers. Reading the same lines directly would have cost 2,547, about 26 times more. That 2,547 is an upper bound, because an agent without `csl_ask` would not have read all 10,888 files whole. Most of the cost of a read is not the read itself. After an ask answer the median agent made 56 more requests, and after a ranged read of a refused file it made 67. The lines are paid for again on each of them.

I expected the paged reads to cost clearly more than the whole reads the guard stopped. They come out about even. The agents read 87% of the refused lines anyway. Had they read the files whole, the same method gives about 193 dollars. What happened cost 167.89 for the ranged reads plus 20.49 for the extra turns, so 188.38. The guard saved about 5 dollars in a month. Each of those extra turns also re-read the agent's context, a median of 81,777 tokens.

The 2,547 looked large, so I wanted it set against the whole month. Every request in the transcripts carries its token usage. A fourth scan summed it per model at the same list prices, for all Claude Code requests on the machine in the window:

| Model | Requests | Cache write tokens | Cache read tokens | Output tokens | Est. cost |
|---|---|---|---|---|---|
| Opus 5.5 | 93,052 | 347 million | 17.4 billion | 87.5 million | 8,004 dollars |
| Fable 5.2 | 14,263 | 55 million | 3.1 billion | 12.4 million | 1,997 dollars |
| Sonnet 5.5 | 2,634 | 9.7 million | 74 million | 1.4 million | 60 dollars |
| Haiku 5.5 | 630 | 6.5 million | 45 million | 1.2 million | 2 dollars |
| All | 110,680 | 419 million | 20.6 billion | 102.5 million | 10,063 dollars |

Input that was not cached at all was 316,744 tokens for the whole month, so nearly all input is a cache write or a cache read. Against that month `csl_ask` was about 1% of the spend, and the ranged reads of refused files plus the refused turns about 2%. The 2,547 upper bound would have been about a quarter of the month. That is one more reason to read it as a bound and not as money saved.

## What changes

My first idea was to reword the hint:

> can we fix the belt hint to direct to use that ask csl instead?

But the refusal and the hint already name the ready `csl_ask` call first, so the wording is not the gap. Two other changes came up instead, and I picked both. The guard will also count ranged reads. Once they cover about half of a file the agent has not edited, it refuses the next range and hands over the ask call. And the threshold goes from 300 to about 600 lines, since the median refused file is 425. Neither is built yet. The same scan will give the before and after count once they have run for a while.

The numbers have limits. The cost figures are estimates. The calibration counts everything the next request wrote to the cache after a tool result, which can include hook text, so tokens per line may be high. The ratio between ask and direct read does not depend on it much, but the dollar totals do. A cache entry that expired and was written again is not counted, and compactions are ignored. A ranged read with an offset and no limit is counted as 2,000 lines, capped at the file's size, so the coverage may be a little high. The next-call check looks six calls ahead and matches on the file's name, so two files with the same name in one run can mix.

It is one machine and one person's sessions, and nearly all refusals are in Opus 5.5 subagents doing build work. That says little about other models or about a main session. The before period is only 10 days because older transcripts are gone. The ticket's 14-day numbers used a different pattern and are a lower bound, so before and after are not quite the same measure. The scan also sees what an agent did next, not why. A ranged read of a file the agent then edits is what the rules ask for, and the guard cannot tell that apart before the read. The ticket already had that as an open question.

Some of it is still open. The paging check will also stop an agent that reads a large file before its first edit, and I don't know how much that hurts. I don't know if a subagent that is briefed to change a file should be exempt, since it will edit and needs the lines. I don't know if the refusal should stop naming the ranged read as the way past, or what happens then. And there is no control, so I can't say what the 8% ask share would be with no guard at all.

Both belt and csl live in [thismoon](https://github.com/mad01/thismoon), under `tools/belt` and `services/csl`.
