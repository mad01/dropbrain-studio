---
title: "Write the reason once"
date: 2026-12-06
slug: adr-pointers-over-comments
description: "A reason repeated across code comments drifts, and coding agents believe every copy. I moved the repeated reasons in two Go repos into decision records, with a short pointer at each site and a test that keeps the pointers alive. A sample said there was little to fix. Reading every file found about 118 wrong comments."
tags: claude-code, go, developer-tools, documentation, ai
ai_context: "Blog post on linking architecture decision records (ADRs) from code instead of repeating the reason in inline comments, applied on 2026-12-06 to two public Go repos, github.com/mad01/thismoon (pull requests 607 to 610) and github.com/mad01/ralph (pull request 95). The pattern comes from the decision-records skill in thismoon: a reason two or more places repeat, or a decision that is hard to reverse, surprising without context and a real trade-off, goes into one record under docs/adr/; the code keeps a short local rule and a pointer such as docs/adr/0051; a Go test (thismoon kit/adrcheck, ralph internal/adrcheck) fails on a pointer with no record, an accepted record with no pointer, or a reused number. Rules: keep records rare, amend before adding, never invent a reason (write 'The alternatives were not recorded.'), check every claim against the code. Results: a sample found 0 wrong of 153 comments in thismoon (1 stale name) and 2 of 38 in ralph; reading every non-test Go file with 20 agents found about 118 wrong comments (about 110 and 8). thismoon: 293 Go files, 1089 lines removed, 932 added; ralph: 33 files, 243 removed, 55 added; no code token changed, checked by comparing Go token streams without comments. About 35 candidates: 14 new records in thismoon, 2 in ralph, 6 amended, about 15 declined, 3 removed after review. About 190 comment sites hold a pointer. Writing records found more wrong comments; reading comments against code found four bugs, fixed with tests. Limits: review found agent mistakes; contract doc comments were left alone."
---

# Write the reason once

My dependency scanner, the one I [tested against osv-scanner](/blog/osv-scanner-vs-deps/), has a rule: when it can't tell, it never shows a gap as a clean scan. Until today the reason for that rule sat in about 30 places. Each copy said it a little differently, in a different file, and each one could drift on its own.

That matters more now that coding agents do most of the reading in my repos. An agent takes a comment at its word. If a comment says every writer takes a lock, the agent builds on that and doesn't go looking for the writer that skips it.

So I tried a pattern on two of my public Go repos, [thismoon](https://github.com/mad01/thismoon) and [ralph](https://github.com/mad01/ralph). Write a repeated reason once, in a decision record, and leave a short pointer in the code. This post is the pattern and what happened when I applied it. A sample I ran first said drift was small. It was wrong.

## The pattern

An Architecture Decision Record (ADR) is a short markdown file under `docs/adr/` that holds the reason for one design decision: the context, the choice and its cost. I [search mine by meaning](/blog/csl-docs-search-notes-by-meaning/) already. This is about the other direction, from the code to the record.

The rule for where a reason goes is in the [decision-records skill](https://github.com/mad01/thismoon/blob/main/skills/decision-records/SKILL.md) in thismoon:

| a comment that gives a reason | where it goes |
|---|---|
| says what the next line already says | delete it |
| no longer matches the code | fix it or delete it |
| explains one spot in a few lines, and nothing else repeats it | it stays a comment |
| explains a decision that two or more places repeat | one record, and a pointer at each place |
| explains a decision that is hard to reverse, surprising without context, and a real trade-off | one record, and a pointer where a reader would undo it |

Short local comments aren't the problem. A note at the point of edit is what stops the next reader, or the next agent, from undoing a workaround. The pattern is for the reason that sits in five files and is right in three of them.

## What a pointer looks like

A pointer comment keeps the rule that holds at that spot and drops the story. Here's one from the thismoon pass, in my text-to-speech service. Before:

```go
// remoteTimeout bounds one attempt at a remote provider. Remote speech
// models answer with the whole clip at once: parts of up to about 700
// characters took 15 to 22 seconds, with tails near 45. A request also
// stalls now and then, at random: one 323-character part took 14.0, 15.2,
// 15.7 and 44.8 seconds in four tries, after a first that ran past two
// minutes. So an attempt gets twice the slow tail, and one that runs out is
// retried rather than waited out.
const remoteTimeout = 90 * time.Second
```

After:

```go
// remoteTimeout bounds one attempt at a remote provider: about twice a
// healthy part's slow tail. An attempt that runs out is retried rather than
// waited out (docs/adr/0051).
const remoteTimeout = 90 * time.Second
```

The measurements now live in record 0051. Before, another package carried one of the same timings next to its part size limit, and the two could have gone apart.

The pointer is the path with the number and no slug: `docs/adr/0051`. One form means one search finds every use, and renaming a record's file breaks nothing. A bare `// see docs/adr/0051` isn't enough, though. The words in front of the pointer say what must hold here, so a reader who never opens the record still knows what not to touch.

Each repo's `CLAUDE.md` also gets a short section that tells an agent what a pointer means. Open the record before you change the code near it. If the change goes against the record, stop and ask.

## A test keeps the pointers alive

Links in comments rot like any other link. So each repo has a Go test that walks the tree and fails when:

1. a `docs/adr/NNNN` pointer names a number with no record,
2. an accepted record has no pointer from outside `docs/adr/`, or
3. two records share a number.

It runs with `go test ./...`, so continuous integration (CI) runs it with everything else. In thismoon it's `kit/adrcheck`, and in ralph it's `internal/adrcheck`. The check skips test fixtures that only look like pointers. It keeps that list of paths in its own code.

The second rule earns its place. A record nobody points at is a record nobody finds when they edit the code it governs.

## The rules that kept it honest

Keep records rare. Most changes need no record and no pointer. A bug fix, a rename or a routine choice gets nothing. When in doubt, write the comment. It can become a record the day a second place needs the same reason.

Amend before you add. If a record already covers the decision, it gets an amendment section instead of a new file next to it.

Never invent a reason. When the alternatives aren't written down anywhere, the record says "The alternatives were not recorded." A likely story is worse than a gap, because the next reader can't tell it from a fact.

Check every claim against the code before it goes into a record. Of the four, this one turned out to matter most.

## The sample said there was little to fix

Before touching anything I checked a sample. How many of the comments were wrong?

| | thismoon | ralph |
|---|---|---|
| comments checked | 153 | 38 |
| wrong | 0, and 1 stale name | 2 |

Drift looked small.

Then 20 agents read every non-test Go file, one agent per tool or service. They found about 118 wrong comments, about 110 in thismoon and 8 in ralph. The sample had missed almost all of it.

My guess at why: a wrong comment sits next to code that works. Nothing fails, so nothing points at it. A sample only finds the ones it happens to land on, and it told me very little about the rest.

## What changed

| | thismoon | ralph |
|---|---|---|
| Go files changed | 293 | 33 |
| lines removed | 1,089 | 243 |
| lines added | 932 | 55 |

No code token changed. A small tool proved it by comparing the Go token streams before and after with the comments left out.

About 35 repeated reasons were candidates for a record. This is where they ended up:

| outcome | count |
|---|---|
| new records | 14 in thismoon, 2 in ralph |
| existing records amended | 6 |
| declined as local facts | about 15 |
| written, then removed after review | 3 |

The three that came out again were too thin for a reviewer. One held no reason at all, only a description of what the code does. That's a second copy of the code, and it can drift like any other.

About 190 comment sites now hold a short local rule and a pointer. The scanner's "never show a gap as a clean scan" went from about 30 copies to one record.

## Writing the record found more

I didn't see this one coming. Writing a record meant checking every claim in it against the code, and that turned up wrong comments the first pass had kept.

A comment said no guard reads two payload fields. One guard did.

The docs said a reconcile step compares a stored hash. The code never reads it.

A comment said every writer takes a lock. Two writers don't.

The first pass had read for wrong comments and let these through. They only fell over when the claim had to stand as a rule in a record, next to the code that was supposed to follow it.

## The comments led to real bugs

Reading comments against code also found four bugs. Each one is fixed now, with a test.

- A secret-scanning commit hook warned and let the commit through when its guard check errored.
- A history scan ignored a repo's own guard lists.
- A local proxy rewrote the hosts file before two steps that could still fail.
- A check printed a warning that hid its one-line summary from the tool that displays it.

I wasn't hunting bugs. Each one came from a comment and the code next to it disagreeing, and someone asking which one was right.

## What the agents got wrong

Review found faults in the agents' work. One record said "the code gives the reason", but the same pass had just removed those comments, so the code no longer gave it. One pointer named the wrong record; the check can't catch that, since the record it names exists. And a version history was cut that should have stayed. It went back in.

The pass also left most of the comment text alone. Doc comments that state a contract, what a function takes and returns and promises, stayed as they were. They are most of what's there. This was about the reasons.

And this is two repos, both mine, in one day. The record writing found wrong comments the full read had kept, so I don't think the full read caught everything either.

## Try it

Start with the reason your code repeats most. Write it down once, along with the options that lost, if anyone wrote those down. If nobody did, say so. Point at it from the places a reader would undo it, then add the check so the pointers can't rot quietly.

The full method is the [decision-records skill](https://github.com/mad01/thismoon/blob/main/skills/decision-records/SKILL.md). The pass itself is thismoon [#607](https://github.com/mad01/thismoon/pull/607) and ralph [#95](https://github.com/mad01/ralph/pull/95), and the four bug fixes are thismoon [#608](https://github.com/mad01/thismoon/pull/608), [#609](https://github.com/mad01/thismoon/pull/609) and [#610](https://github.com/mad01/thismoon/pull/610).
