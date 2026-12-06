---
title: "My CLAUDE.md is a living system, not a config file"
date: 2026-06-03
slug: claude-md-living-system
description: "My CLAUDE.md drifted: rules got ignored, went stale, or were never right. Now a skill reads my recent Claude Code sessions, grades each rule and proposes the diff."
tags: claude-code, ai, developer-tools, workflow
ai_context: "Blog post about keeping a global CLAUDE.md honest with a Claude Code skill called claude-md-eval. The skill runs a script that mines the last 31 days of session transcripts into aggregates, sorts rules into five buckets (fired and helped, ignored, wrong, missing, redundant), and proposes edits to CLAUDE.md and settings.json permissions without applying them. Covers the first run, which wrongly flagged a rule as ignored because it mixed interactive sessions with background agents, and the scope-split step added to fix that. Links the skill and miner as a gist."
---

# My CLAUDE.md is a living system, not a config file

My global `CLAUDE.md` had crept past two hundred lines, and I no longer knew which rules still mattered. Some I added after a bad session months back. Some I copied from a thread. A few I'm fairly sure the model never obeyed at all.

That matters because a rule isn't free. Every line costs tokens in every session, and every rule competes with every other rule for the model's attention. So I've started treating a rule's default state as deleted. It stays only if a session shows it changed behavior for the better.

The trouble is that I can't tell that from memory. Take "always use conventional commits". Weeks later, did that rule do the work, or would the model have written `feat:` anyway? I don't know. I needed evidence from real sessions, read by something other than my own optimism.

I cut the file down by hand in late May, but that was still editing by feel.

For a long time my answer to "the model didn't do what I wanted" was to make the rule louder. ALL CAPS. Bold. An extra ALWAYS in front.

That treats two different problems as one. Some rules are ignored: the rule is right, the model just didn't follow it. Others are wrong: the model followed it and the result was bad. Making a rule louder helps an ignored rule a little. It makes a wrong rule fail more confidently. I couldn't tell the two apart without looking at what actually happened in sessions.

## The skill

So I wrote a skill, `claude-md-eval`. It lives in `~/.claude/skills/claude-md-eval/` and has two files: `SKILL.md` and a Python script that mines my Claude Code transcripts.

The script goes through every transcript modified in a window. The window defaults to 31 days, set as a constant called `CUTOFF` that I edit by hand. It doesn't hand transcript content to the model, only counts. What it counts:

- Bash permission denials, split between top-level sessions and subagents, each one checked against the live allowlist and marked ALLOW, ASK, DENY or NOT-CONFIGURED
- tool-use denials, by tool
- parallel calls that got cancelled
- the same Bash command failing with the same error at least twice
- the most frequent Bash commands
- how often each tool gets used overall

The skill reads those aggregates, then goes through my rules and sorts each relevant one into five buckets: fired and helped, ignored, wrong, missing, redundant. For each one it proposes a concrete edit. That can be a change to `CLAUDE.md`, or a change to the permissions in `settings.json`, because sometimes a rule in prose is really a permission that belongs in config.

It proposes and never applies. The frontmatter looks like this:

```yaml
name: claude-md-eval
allowed-tools: [Read, Grep, Glob, Bash, AskUserQuestion]
```

No Edit and no Write. Bash is there only so it can run the miner. I read every proposed diff and apply the ones I agree with myself.

A report has this shape. This is an example to show the format, not a pasted run:

```text
RULE: "use conventional commits"          → fired + helped
  Model wrote `feat:` / `fix:` prefixes unprompted across 3 commits. Keep as-is.

RULE: "never add a co-author line"         → ignored
  Model appended a co-author trailer on the first commit; I removed it by hand.

RULE: 28-line block on how to use my CLI   → redundant
  Model never consulted it; it called the tool directly via its description.
  Proposed: delete the block.
```
## The first run graded itself wrong

The first time I ran it, it flagged a rule as ignored. The evidence looked strong: a safe command had been denied over and over across the logs. The proposed fix was to move the rule into config so it would be enforced instead of asked for.

That sounded right, and it was wrong. When I split interactive sessions from background agents, the interactive sessions had almost no denials. Then I checked the allowlist, and the command was already on it. Every one of those denials came from background agents running in a stricter permission context, which never picked up the allowlist.

So the eval had made up a finding. It mixed two kinds of session into one pile, and it proposed a change without reading what the config already allowed.

I wrote the fix into the skill as step 2 of its procedure: split the scope and cross-reference the allowlist before proposing anything. The skill calls it "the step that stops the eval from inventing work". That's also why the miner splits denials into top-level and subagent, and checks each one against the live allowlist.

Step 2 is an instruction in `SKILL.md`, not code. The model follows it the way it follows any other instruction, which is the exact thing this skill exists to check.

Some findings it can only pass on. If a subagent gets denied a command that's already allowlisted, that's a permission-inheritance issue in the framework. Nothing in my `CLAUDE.md` or my top-level config fixes it, so the skill just reports it as that.

A missing rule is hard too. The skill only turns a missing finding into a new rule if the correction looks likely to happen again, and it can't really know that.

The skill and the transcript miner are in a gist, [`SKILL.md` and the transcript miner](https://gist.github.com/mad01/24c7834d949d18217b88c20747bb12a5), and you drop both into `~/.claude/skills/claude-md-eval/`.
