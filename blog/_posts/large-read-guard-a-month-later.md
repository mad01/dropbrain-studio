---
title: "The agents read the file anyway"
date: 2026-12-11
slug: large-read-guard-a-month-later
description: "A guard refused 810 whole reads of large files in a month and handed over a ready call to the cheap reader. Agents took it 47 times. Most of the rest read the file in ranges. The guard saved about 5 dollars in its first month."
tags: claude-code, hooks, code-search, developer-tools, ai
ai_context: "Follow-up to the csl_ask post. In November 2026 the author added large-read, a PreToolUse guard in belt (the hook tool in github.com/mad01/thismoon) that refuses a whole-file Read of a text file of 300 lines or more in a csl-indexed repo and hands over a ready csl_ask call; ranged reads, files outside the index and files the agent already edited pass. A month later a scan of the Claude Code session transcripts on one machine found 810 refusals, nearly all in Opus 5.5 subagents. The first call about the file after a refusal was a ranged read in 614 cases, a shell command in 97 and csl_ask in 47. Agents ended with a median 99.7 percent of the refused file in context, and 59 percent of refusals were of files the agent later edited. The csl_ask share of read-type calls stayed at 8 percent before and after. Estimated costs from cache prices: csl_ask about 97 dollars against an upper bound of 2,547 for the same lines read directly, and the guard saved about 5 dollars in a month. A fourth scan summed the token usage of every request that month at list prices: about 10,063 dollars in all, of which csl_ask was about 1 percent and the ranged reads plus refused turns about 2 percent. Covers wrong first counts, the cost method and its limits, and two decided changes to the guard with a ticket open and not built yet: counting ranged reads and refusing past about half of an unedited file, and raising the threshold to about 600 lines. The paging check will also stop an agent that reads a large file before its first edit, at an unknown cost."
---

# The agents read the file anyway

A month ago I put a guard in front of large file reads. It refused 810 whole reads and handed the agent a ready call to the cheap reader every time. The agents took that call 47 times. Most of the rest read the file anyway, in ranges.

The cheap reader is `csl_ask`, from [an earlier post](/blog/csl-ask-let-the-small-model-read/). A search query picks the files, Claude Haiku 5.5 reads them whole, and only the answer comes back to the expensive session model. That post ended on a soft hint in belt, my hook tool. The hint is called `read-size`. It fires after a whole read of a file of 300 lines or more and names `csl_ask`. I wrote then that a hard block would only come in if the hint did not take. I also noted that in one eval run the model answered the hint by paging the rest of the file with a ranged read.

Eleven days later I wrote a ticket for the hard block. The rule "ask the bulk reader before reading a large file" lived in prose, plus a hint that fires after the read. After the read the tokens are already spent. Over 14 days on one machine, sessions followed the rule for about one in four large reads. There were 48 `csl_ask` calls against at least 143 direct reads that returned 300 lines or more. At least 6 of those reads returned 1,000 lines or more. Meanwhile 29 of the asks had read 56,274 lines between them, for 0.18 dollars in total.

An eval on Fable 5.2 and Opus 5.5 said the prose rule works when the model sees it. With the rule, both models asked the bulk reader about a named 1,150-line file. Without it, both read the file. The ticket put it in four words: "The gap is enforcement."

So the guard would run before the read. A whole read of a file over a line threshold gets refused, and the refusal carries the ready `csl_ask` call for that file. A ranged read always passes, since an edit needs the real lines. A file the session already edited passes, and so does a file outside the csl index. The ticket also had three open questions, and here they are as I wrote them:

> Guard or hint: a refusal costs one extra turn. Is a pre-read hint enough, or does it need to deny?
>
> Should it apply to subagents as well?
>
> How does it tell "I will edit this" from "I have a question"? A ranged read as the escape may be enough.

A subagent built it the same day, as thismoon pull request 428. "428 is green," I typed that evening, and it merged. The guard is called `large-read`. It runs as a PreToolUse hook on `Read`. It refuses a read with no offset and no limit of a text file of 300 lines or more, in a repo csl indexes. To see if the agent already edited or wrote the file, it reads the agent's own transcript. The next day two fixes went in (pull requests 437 and 451). The guard and the hint now cover linked git worktrees, and the guard passes files csl skips.

This is what an agent sees when it is refused. The file is in a public repo, and I shortened the path to the repo-relative one:

```
PreToolUse:Read hook error: belt[large-read]: blog/build.py has 300 lines or more, and a Read without offset and limit puts all of them in context.
When you need an answer from it, ask instead: csl_ask(question: "<what you need from it>", queries: ["f:^blog/build\\.py$"], repo: "^mad01/dropbrain-studio$") returns the answer, not the file.
When you will edit it, Read the region with offset and limit: a ranged read passes this guard.
```

The ticket's done-when list had one more line: "A before and after count of large whole-file reads from real transcripts." Then the guard ran in every session and subagent on the machine for a month, and nobody looked at what it did.

## Counting it a month later

This week I finally asked for it, the large-read guard and "how this has worked last 30 days". The source was the raw Claude Code session transcripts on the machine, 2,416 files across main sessions and subagents.

The first count was wrong. A search for the text `belt[read-size]` matched 1,747 of 2,141 recent transcript files. My global instruction file names that hint, and every session loads the file, so nearly every transcript held the string. A tighter pattern on the hint's own sentence still landed on the wrong thing. The first hit was an agent reading the story notes for the earlier post. Other hits were test files in belt that quote the hint. The real records turned out to be two kinds. For the guard it is a failed tool result that starts with `PreToolUse:Read hook error: belt[large-read]`. For the hint it is a hook attachment record.

With that sorted, the scan took each refusal and looked at the next six tool calls by the same agent. The first one about that file is what the agent did next. For the rest of that agent's run it also added up which lines of the file later ranged reads covered. That is set against the file's real line count, taken from the read results.

## What the agents did instead

In the month after the guard went in, over 25 days with activity, it refused 810 whole reads. 803 of them were in subagents and 7 in a main session. By model it was Opus 5.5 776 times, Fable 5.2 33 times and Haiku 5.5 once. The busiest days were 21 to 23 November, with 93, 83 and 83 refusals. The `read-size` hint, which fires after a read that got through, fired 24 times in the same window.

The first call about the file after a refusal:

| Next call | Count | Share |
|---|---|---|
| Ranged read of the same file | 614 | 76% |
| Shell command on the file (head, sed, grep, cat, tail) | 97 | 12% |
| `csl_ask` about the file | 47 | 6% |
| No further call about the file in the next six | 28 | 3% |
| Outline, search, other | 13 | 2% |
| The same whole read again | 11 | 1% |

"The gap is enforcement" meant that if the whole read is refused and the ready call is handed over, the agent takes it. 47 of 810 did. The ticket's other guess was "A ranged read as the escape may be enough". It was more than enough, as the escape was the main road: 614 of 810. Looking further, over the rest of each run, 71 refusals got a `csl_ask` about that file at some point. The shell commands over the rest of the runs were head 123, sed 87, grep 73, cat 27, tail 23 and python 12. grep is a targeted lookup and not a way round the guard, but the count does not split them further.

The ranged reads were not a peek either. For 762 refusals the file's line count is known from a later read result. The median refused file is 425 lines, and the largest is 1,737. 562 of those 762 ended with 90% or more of the file in context through ranged reads. 133 ended between 50 and 90%, 59 between 10 and 50%, and 8 under 10%. The median share of the file read is 99.7%. Of 364,440 lines in the refused files, 318,878 were read in ranges afterwards. That is 87%.

Some of that is fine. The agent later edited the refused file in 478 of 810 refusals, 59%. A ranged read of a file you then edit is what the rules ask for. The guard can't tell that case from a question before the read, which was the ticket's third open question, and it is still open. But the refusals with no edit don't look much better. Of the 289 known-size refusals with no later edit, 223 (77%) still ended with 90% or more of the file in context. Of all 332 refusals with no later edit, 31 went to `csl_ask` first.

The ask share did not move either. Among all read-type calls (Read, csl_read and csl_ask), `csl_ask` was 8% in the 10 days before the guard. In the 30 days after it was 8% again, 1,793 asks against 19,995 Reads and 462 csl_reads. The before period is only 10 days, because older transcripts are gone. There is also no control, so I can't say what the share would be without the guard at all.

So the guard did not do what it was built for. When the numbers were in I wrote:

> i do like to show that we failed and needed to adjust to improve that feels nice that we admit

## What it cost

Then I asked "can we look at the value of ask", and after that for "the cost difference of what csl ask did compared to large file reads given the data we have in old sessions".

`csl_ask` itself got used a lot in that month. There were 1,793 calls, 1,775 through the MCP tool and 18 through the CLI, and 1,606 of them in subagents. The median call read 5 files, about 2,030 lines, and sent back an answer of about 3,600 characters. After an answer, 64% of agents never read a file the answer cited for the rest of their run. 29% read a cited file in ranges only, and 7% read one whole. 207 asks were over a single file, median 575 lines, and in 176 of them the agent never read that file afterwards. That shows the agent trusted the answer. It does not show the answer was right, and I have not checked that here.

Pricing it needs a method, since the transcripts don't carry a bill per tool call. A tool result is written to the prompt cache once. After that it is read back from the cache on every later request the same agent makes. So its cost is its tokens times the cache write price, plus the later requests times the cache read price. Per million tokens, Opus 5.5 is 8 dollars to write and 0.20 to read, and Fable 5.2 is 16 to write and 0.20 to read.

Before the calibration I guessed about 10 tokens a line, which put the worker's reading at about 39 million tokens. Calibrated on 1,892 real tool results, against the cache-write tokens the next request reported, it came out at 18.9 tokens a line. So about 74 million. Every dollar figure below is an estimate from this method, not a billed amount.

| What | Count | Lines | Est. cost |
|---|---|---|---|
| `csl_ask`: Haiku worker, from the cost footers | 1,474 answers | 3,949,475 read by the worker | 11.49 dollars |
| `csl_ask`: holding the answers in the session model's context | same | about 2.6 million tokens | 85.77 dollars |
| The same lines read directly by the session model | same | about 74 million tokens | 2,547 dollars |
| Ranged reads of refused files | 1,370 reads | 332,224 | 167.89 dollars |
| The extra turn each refusal cost (context re-read plus the reply) | 811 | | 20.49 dollars |
| Had each refusal been one `csl_ask` instead | 811 | | about 36 dollars |
| Large whole reads the guard let through | 182 | 99,346 | 47.38 dollars |

The ask side comes to 97.26 dollars against 2,547 for the direct read, about 26 times less. The 2,547 is an upper bound, since an agent without `csl_ask` would not have read all 10,888 files whole. Most of the ask cost is not the worker either. It is the answer sitting in the session model's context. The median ask answer has 56 later requests after it, and the median ranged read of a refused file has 67. That is why a read costs more than its size, as the lines are paid for again on every later request.

I expected the paged reads to cost clearly more than the whole reads the guard stopped. Priced, they come out about even. The agents read 87% of the refused lines anyway. Had they read the files whole, the same method gives about 193 dollars (167.89 divided by 0.87). What happened was 167.89 for the ranged reads plus 20.49 for the extra turns, so 188.38 dollars. The guard saved about 5 dollars in a month. The extra turn is not small per refusal either, since the median context the agent re-read on it was 81,777 tokens.

When I read the 2,547 dollar figure I wrote:

> If it's that high we need to reference how many tokens we have spent on input and output and development in this too

Every request in the transcripts carries its token usage. So a fourth scan summed it per model and priced it at the same list prices. These are list-price estimates too, not billed amounts. This is every Claude Code request on the machine from 13 November to 13 December:

| Model | Requests | Cache write tokens | Cache read tokens | Output tokens | Est. cost |
|---|---|---|---|---|---|
| Opus 5.5 | 93,052 | 347 million | 17.4 billion | 87.5 million | 8,004 dollars |
| Fable 5.2 | 14,263 | 55 million | 3.1 billion | 12.4 million | 1,997 dollars |
| Sonnet 5.5 | 2,634 | 9.7 million | 74 million | 1.4 million | 60 dollars |
| Haiku 5.5 | 630 | 6.5 million | 45 million | 1.2 million | 2 dollars |
| All | 110,680 | 419 million | 20.6 billion | 102.5 million | 10,063 dollars |

Input that was not cached at all came to 316,744 tokens in the whole month. Nearly all input is cache writes and cache reads.

Set against that month, `csl_ask` comes to 97 dollars for the worker and the held answers together. That is about 1% of the spend. The ranged reads of refused files plus the refused turns come to 188 dollars, about 2%. The 2,547 dollar upper bound would have been about a quarter of the month's spend. That is one more reason to read it as a bound and not as money saved.

The cost numbers have soft spots. The calibration counts everything the next request wrote to the cache after a tool result, and that can include hook text, so tokens per character may be high. The ratio between ask and direct read does not depend on it much, but the dollar totals do. A cache entry that expired and got written again is not counted, and compactions are ignored.

## Not fixed yet

I asked about the wording next: "can we fix the belt hint to direct to use that ask csl instead?" But the refusal and the hint already name the ready `csl_ask` call first. Wording is not the gap.

Two changes came up instead, and I picked both. The first: the guard also counts ranged reads. Once they cover about half of a file the agent has not edited, it refuses the next range and hands over the ask call. The second: the threshold goes from 300 to about 600 lines, as the median refused file is 425. Both are decided and a ticket is open, but neither is built yet. Once they have run for a while, the same scan gives the before and after count the ticket asked for. The paging check will also stop an agent that reads a large file before its first edit, and I don't know yet how much that hurts.

Other things are open too. A subagent briefed to change a file will edit it and needs the lines, so maybe it should be exempt. The refusal tells the agent the ranged read is the way past, and I don't know what happens if it stops saying that.

The data has limits. It is one machine and one person's sessions. Nearly all refusals are in Opus 5.5 subagents doing build work, so it says little about other models or a main session. The scan sees what the agent did next, not why. A ranged read with an offset and no limit is counted as 2,000 lines, capped at the file's size, so coverage may be a little high. "Next call about the file" matches on the file's name, so two files with the same name in one run can get mixed up. And the before numbers in the ticket were counted with a different pattern than the scan, so before and after are not the same measure.

The guard lives in belt under `tools/belt` and `csl_ask` in `services/csl`, both in [thismoon](https://github.com/mad01/thismoon).
