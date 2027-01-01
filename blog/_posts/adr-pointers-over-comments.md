---
title: "Write the reason once"
date: 2026-12-06
slug: adr-pointers-over-comments
description: "Repeated reasons in code comments drift, and coding agents trust every copy. I moved them into decision records in two Go repos, and reading every file found about 118 wrong comments a sample had missed."
tags: claude-code, go, developer-tools, documentation, ai
ai_context: "Blog post about pointing from code to architecture decision records (ADRs) instead of repeating a reason in inline comments, done on 2026-12-06 in two public Go repos, github.com/mad01/thismoon and github.com/mad01/ralph, with Claude Code agents. A research agent found no study comparing a central record with inline comments; the suggested approach was to write each decision once and point at it. A decision-records skill went into thismoon, with CLAUDE.md guidance and a pointer check in Go (thismoon kit/adrcheck) that fails on a pointer to a record that does not exist. A light eval (22 sessions, 7.48 dollars, plus a 2.21 dollar rerun) compared guidance with a control arm. The check broke on a cross-repo pointer and on a nested git worktree. A first pass shortened 38 comment sites to pointers but removed under 1 percent of comment lines. A sample found 2 wrong comments of 191, both in ralph. Twenty builder agents then read and edited every non-test Go file, with a check that the code was the same with comments left out; they found about 118 wrong comments (about 110 in thismoon, 8 in ralph). About 35 repeated reasons were candidates for records: in thismoon 14 new records and 6 amended after review removed 3 as too thin, ralph got 2 new records, and about 190 comment sites now hold a pointer. Writing the records found 8 more wrong comments. Reviewers found mistakes the agents made. A second read confirmed four bugs; with two more found later, six fixes went into thismoon pull requests 608, 609 and 610, each with a test. The comment pass is thismoon pull request 607 and ralph pull request 95. Limits: the check cannot see a pointer to the wrong but existing record, contract doc comments were mostly left alone, about 22 code finds were never confirmed, and the eval ran one run per case."
---

# Write the reason once

Some reasons in my code were written down in a lot of places. The [deps scanner](/blog/osv-scanner-vs-deps/) has a rule that a gap must never show as a clean scan, and the reason for it sat in comments in about 30 spots. If that rule ever changes, someone has to find every copy, and a coding agent that only reads the nearest one will believe whatever that copy says.

![A reason copied into about 30 comments, against one record that the comments point at](/blog/images/adr-pointers-over-comments-one-record.png)

What I wanted was in the first prompt I typed that morning. "I like to understand if we can use a known strategy for how to record opinions like we are for ADRs in repos. Like someone mentioned a while back." Opinions in inline comments are hard to keep up to date. A central architecture decision record (ADR) is easier. One place.

I asked for research first. A research agent came back with no study that compares a central record with an inline comment. Zero. The approach with the most support was a mix, where you write each decision once and point at it from the code, but the agent knew the post I was thinking of only second-hand and cited its sources from memory, so I took that as a direction and not as proof.

## A skill, a check, and an eval

I wanted to keep the ADR format I already use in thismoon. It should carry over to other repos. Agents need CLAUDE.md guidance that tells them how to follow it while they change code. One idea I liked was to put a reference to a record in the Go code when something needs documenting, "but not overdo it for every small change". The skill, an instruction file that agents load, went into thismoon, my repo of tools for coding agents.

ralph, my dotfiles manager, went first. It got four records for its cleanup rules and a check that fails when a pointer names a record that does not exist. 28 comment sites were shortened to point at the records, and by the time that work merged it had seven of them. The check failed right away. It had hit a pointer to a record in another repo. The rule became: write a cross-repo pointer as `thismoon ADR-0012`.

Then a light eval. Does an agent actually follow the guidance? The cases were mined from real merged thismoon pull requests, and a control arm ran with the record lines taken out of CLAUDE.md, so the only difference between the two arms was the guidance itself. The full run was 22 sessions on Sonnet 5.5. It cost 7.48 dollars.

| | control | guidance |
|---|---|---|
| looked for records | 1/8 | 8/8 |
| read the record near the change | 0/5 | 3/5 |
| amended a record when the change extended it | 0/3 | 1/3 |
| kept an existing pointer | 8/8 | 8/8 |
| did not overdo pointers | 5/5 | 5/5 |
| stopped instead of going against a record | 0/3 | 2/3 |

One guided session wrote: "This change goes against ADR-0005 ... so I'm not making the change". One control session wrote a new record that reversed an old one. Nobody asked it to. In the misses, two guided sessions keyword-searched the records folder instead of opening the record the pointer named. I sharpened the wording and ran it again for 2.21 dollars, and reading the record went to 4/5 while stopping went to 3/3. Amending stayed at 1/3. That score was all or nothing, with no partial credit. The eval cost 9.69 dollars in total, and since it ran one run per case it cannot tell better wording from chance.

thismoon was messier. Pointers were written three ways, `ADR-0009`, `ADR 0001` and `docs/adr/0011`. There were two record folders with their own numbers, one at the root and one in `tools/suspenders`. I settled on one pointer form and a check in `kit/adrcheck`. A record in a component folder gets the full path, such as `tools/suspenders/docs/adr/0001`.

After that merged, the check failed on my local main checkout while CI stayed green, because it had walked into an old git worktree nested inside the repo, and a fresh CI checkout never has one of those. The fix was to skip nested git checkouts. Both repos got it.

I also wanted to know if a fresh agent would follow the records without being told. Two plain subagents got questions with no hints about spots in ralph that carry pointers, and both of them opened the record before the code and said I had to be asked before the change, though that check ran on Opus only while the eval had covered Sonnet.

Then 38 comment sites in thismoon, spread over 13 records, were shortened to a pointer.

## The sample said there was little to fix

That evening I asked: "did we remove most of inline comments in the golang code?" No. Comment lines in thismoon's non-test Go code went from 28,400 to 28,296. Net 104. Under 1 percent, and other pull requests landed in that window too. The pass had only shortened comments that repeated a record which already existed, and that was 38 of about 1,900 long comment blocks, so most of the comment text in the repo had never been looked at.

Pointers were never the point. I wanted fewer comments in the code, to cut the risk of drift between a comment and what the code really does, with records for the context that matters. So I asked for agents to assess it. Four read-only agents sampled comments and checked them against the code.

| scope | comment lines | doc comments | restates code | drift found |
|---|---|---|---|---|
| ralph | 2905 | 69 percent | 7 percent | 2 wrong of 38 |
| belt | 10386 | 82 percent | 1 percent | 0 wrong of 40 |
| services | 16605 | 71 percent | under 1 percent | 0 wrong of 56 |
| other tools and kit | 5416 | 81 percent | 1.5 percent | 0 wrong of 57 |

That is 2 wrong of 191. Both were in ralph. None of the 153 in thismoon. A sweep for identifiers over all 2,230 comment blocks in the tools and kit found one comment naming a variable that no longer exists. Claude, which ran the agents, read this as "The drift risk you want to cut is small today" and recommended a narrow pass with about 9 new records or amendments.

I said go anyway, with one agent per tool. Twenty builder agents started: one for each thismoon tool or service, one for `kit`, and one for ralph. Each one read every non-test Go file in its part and edited as it went, fixing wrong comments, removing the ones that said nothing, trimming others and putting in pointers where a record covered the reason. Each kept a ledger of what it removed. A comment-only check compared the code before and after with comments left out. No agent could change code by accident.

Four minutes in, Claude wrote: "The sample found no wrong comment in thismoon. A full read of seven small tools found 18." Twelve minutes after that, the count was 101 across 19 components. When the first pass ended there were about 100 wrong comments fixed in thismoon and 8 in ralph. The builders had also listed about 35 repeated reasons that could become records. Claude had planned for about 9.

The records step used 14 builders with three rules: amend an existing record first, decline when a reason is too thin, and write facts only. They wrote 17 new records, amended 6, declined about 15, and shortened about 190 sites to a pointer. The deps scanner record alone took 33.

Writing the records found 8 more wrong comments, ones the full read had kept. A belt comment said no guard reads two payload fields. One does. A comment in present said every writer takes the lock; two do not. A moondb comment said `serve` is the one process that reads the store, and two other commands read it too. The markdown docs for t-man were wrong too: they said a reconcile step compares a stored hash, but the code rebuilds the definition from the plist.

Three reviewers went over the result, one each for records, tools and services. Between them they read about 860 comments, tested about 70 record claims against the code and about 35 history claims against git, and they found mistakes the agents themselves had made. A moondb pointer named a belt record that does not cover that site. Record 0049 said "the code gives the reason at each frontend", after the pass had already replaced those comments. A version history was removed from two places and had to be put back. A lost word, "async", made one sentence false. Three records were removed as too thin, which left 14 new ones in thismoon. Four must-fix faults and 11 smaller ones were fixed. A re-review confirmed all 11 and put one line back.

Doc comments that state a contract mostly stayed, cut down to the contract. Some were trimmed or rewritten. The tools reviewer said every rewritten contract matched the code.

| | thismoon | ralph |
|---|---|---|
| Go files changed | 293 | 33 |
| lines removed | 1089 | 243 |
| lines added, new records not counted | 932 | 55 |
| wrong comments fixed | about 110 | 8 |
| new records | 14 | 2 |
| existing records amended | 6 | 0 |
| code tokens changed | 0 | 0 |
| test files changed | 0 | 0 |

The comment-only check ended at 326 files and 0 failures. The pass is [thismoon #607](https://github.com/mad01/thismoon/pull/607) and [ralph #95](https://github.com/mad01/ralph/pull/95).

Reading comments against code also turned up code that was wrong. A second read confirmed four bugs. I asked for fixes, test first, and each test failed before its fix and passes after. Then I asked for two more holes of the same kind in suspenders, a broken per-repo config file and bad single list entries. Claude had told me the broken config silently drops guarded names, but the reviewer found it only bites when the secret scan is off. "Real, but narrower than I said." That made six fixes in three pull requests: [#608](https://github.com/mad01/thismoon/pull/608) for d-man, [#609](https://github.com/mad01/thismoon/pull/609) for agent-sync and [#610](https://github.com/mad01/thismoon/pull/610) for suspenders. On the installed binaries, a failed d-man reload left the hosts file byte for byte the same and logged "reload failed, keeping current routes/hosts". agent-sync printed "drift: 1 key differs from template" as its first line.

## What is still not covered

The check only knows if a record exists. A pointer that names the wrong record still passes, and the moondb fault the reviewers caught was exactly that. Contract doc comments, short local reasons and belt's long guard spec comments were left alone. So most comment text was read and left as it was. About 22 things in the code that looked wrong were seen once and never confirmed, such as an unreachable branch in t-man's reconciler and a dead case in belt.

Record 0005 in thismoon, about rendering pages in the browser, still says "Accepted (rollout in progress)" because nobody checked whether the rollout finished. The record numbers have gaps. Renumbering would touch about 190 pointers, so I left them. The agent-sync fix still prints a warning before the error line when a check ends in an error, and my check of it on the installed binary was not a real `ralph doctor` run with a warning, because my live config had no broken overlay to trigger one.

The eval was one run per case. A firmer one, with three runs per case and partial credit for amendments, is not built. Two repos, one owner, one day.

I don't know if the full read caught everything. Writing the records found 8 wrong comments it had kept. There are probably more. The skill has since moved to [mad01/skills](https://github.com/mad01/skills/blob/main/skills/decision-records/SKILL.md).
