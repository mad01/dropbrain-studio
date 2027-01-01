---
title: "Find the note by what it means"
date: 2026-12-02
slug: csl-docs-search-notes-by-meaning
description: "I stopped building a hosted knowledge service and gave csl a local meaning search over a chosen list of markdown notes and decision records, plus a word search over the same files. How it was tested, built and pinned."
tags: mcp, claude-code, code-search, semantic-search, ollama, privacy, developer-tools
ai_context: "Blog post on the docs search in code-search-local (csl, github.com/mad01/code-search-local). The author halted a hosted knowledge service after about 11 of about 1,500 agent sessions used it and csl scored 12 of 12 against its 9 of 12 on a 12-question test. csl then got an opt-in semantic index over a configured list of markdown sources (repo plus path), cut into sections by heading and embedded with qwen3-embedding:0.6b through a local Ollama, and a lexical --docs search kept to the same sources. Covers a model test against a code embedding model over 420 files (8 and 10 of 12 against 9 and 11 of 12), a failed whole-file run at a 32k window that returned all-zero vectors, build numbers on the author's Mac (448 files, 4,383 sections, 3 min 46 s, 0.15 s no-change rebuild), releases v0.41.0 to v0.43.0, publishing the model file as a GitHub release and pinning it by SHA-256, two rounds of fresh-agent checks on the instruction wording, and the limits that remain."
---

# Find the note by what it means

I had a knowledge service half built, and I did not know if agents got anything out of it. It had its own server and its own database. We had worked a lot on the UI and on what a human needs from it. So one night I asked it straight: "how useful is it actually from an agent's perspective? I'm trying to understand if we should actually continue to build it."

The answer was not kind. About 11 of about 1,500 agent sessions had used it. I had a subagent check whether csl, my local code search, plus a skill could do almost as well, assuming csl had an index over the same notes. On a 12-question test csl answered 12 of 12. The service answered 9. Its three misses came from a stale copy of the notes, which is the kind of bug a second store of the same files invites. I halted the service that night and started a light knowledge path on csl instead.

The first step was small. csl indexed the notes repo like any other checkout, the agent instructions told agents to use `csl_ask` over the notes, and that was the whole change, with no new server and no second copy of the files to go stale. Two fresh agents later reached for it first and cited file and line.

That works when the agent has the right words. Agents search with the words they have, though, and the note that answers often uses other ones.

## Meaning search, markdown only

So the next thing I asked for was a meaning search. "What model would be good to use here if we scope this to ONLY md files never code?" I wanted it kept apart from the word search, and run only over a set of docs I chose. In my own words at the time: "this is a stab at getting a knowledge base search over a collection of markdown files that we vet kind of".

csl already had a semantic index for code, built on a code embedding model, and I wanted to try qwen3-embedding against it with a larger context window than we had, to see if whole notes could go in as one piece. The test was 12 questions over 420 markdown files. A hit counts when the file that answers comes back in first place, or in the top five.

| Model | First place | Top five |
|---|---|---|
| Code model, cut into sections | 8 of 12 | 10 of 12 |
| qwen3-embedding 0.6B, cut into sections | 9 of 12 | 11 of 12 |
| qwen3-embedding 0.6B, whole file, 32k window | no valid score | no valid score |

The third row cost the most time. The first run crashed. My guess was that the batch size had to match the window, and with both set to 32k a 100,000-character text embedded in 22 seconds, so that looked fixed. Then the rerun scored 0 of 12. The next guess was that one call returned fewer vectors, the numbers the search compares, than files sent. Wrong. No call returned too few. The server returned vectors that were all zeros, 23 of 23 files in one check, for a file that had embedded fine minutes before, while it held 24 GB at that window. I never found the cause. After three tries I dropped it. That ran on version 0.31.1 of Ollama, the local server that runs the model.

The plan that came out of the test was qwen3 with the files cut into sections by heading, the window left at 8k, and an indexer that refuses a zero vector instead of storing it.

## Building it

I wanted the feature off by default: "for the csl docs feature we want this optional and a config option as we might not be able to enable it in all cases". I also wanted to say exactly what goes in, an explicit repo plus path. Some of my sources are a whole repo of notes. Others are a decision record folder inside a repo that is mostly code. A source can be either.

That shipped as an opt-in docs index in csl v0.41.0. It lives under `semantic.docs` in the config. `csl index --docs` builds it. `csl semantic docs` asks it a question from the shell, and agents get the same thing through the `csl_docs_search` MCP tool.

The first live check ran on 410 files and 4,285 sections, and the build took 211 seconds while a rebuild with nothing changed took 0.11 seconds, and not one zero vector came out of it. It scored 8 of 12 in first place and 11 of 12 in the top five. The one miss was "how do we stop two background jobs running at the same time", which came back at place 11. Narrowed to its repo, it came back first. A big pile of notes can crowd out a decision record that way, and `--repo` is the fix for now.

On my Mac the index now covers three sources. The first build read 448 files into 4,383 sections in 3 minutes 46 seconds, and a rebuild with no changes takes 0.15 seconds. One search from the shell, with the model warm, takes about 0.12 seconds.

Once it ran I looked at the settings and saw the code semantic index was on too. That was not what I wanted: "I like to have only lexical + semantic docs only". So code search stays lexical, and meaning search runs over the docs alone.

Here is a sample run against the decision records in thismoon, my repo of tools for coding agents. A word search for the words in a question finds nothing:

```sh
csl search 'agents edit checkout' --docs --repo thismoon
```

No matches. The meaning search with the same question puts ADR-0014 first, at 0.54. That record is about how parallel agent sessions share one repo through git worktrees. The words "agents" and "edit" appear zero times in ADR-0014. That gap is the whole reason for the feature.

![The word search finds nothing, and the meaning search finds the record that uses other words](/blog/images/csl-docs-search-notes-by-meaning-same-question.png)

The other side of it is that a meaning search always returns its closest sections, even when no source holds an answer. A question about parental leave got an unrelated decision record back at 0.29. I don't have a threshold for "no answer" yet. Three questions don't make one.

I also asked for a word search over the same files. It shipped in v0.42.0 as `--docs` on `csl search`, and as `docs: true` on the `csl_search` tool. A search for "mise" matches 584 files across all my repos and 59 with `--docs`, all markdown: 49 notes, and 7 and 3 from two decision record folders. The word search and the docs index read different indexes, so a few files can differ between them.

## Pinning the model file

The model is a single file of 639,150,592 bytes. I wanted it hosted in thismoon as a download, and I wanted it treated as untrusted. The research found that my local copy has the same SHA-256 as Qwen's 8-bit file on Hugging Face (`Qwen/Qwen3-Embedding-0.6B-GGUF`) and as the layer Ollama's registry serves for `qwen3-embedding:0.6b`. Apache-2.0 allows hosting it again. 639 MB fits in a GitHub release. Nobody signs the file, not Qwen and not Ollama, so a hash match with the publisher is the best check there is.

My first idea was a gzip of it. Gzip saves under 5 percent and breaks the hash match with the publisher, and "i think a release file feels better". It is now a thismoon release with a checksum, the license and a note on where it came from.

The same research turned up a model-pull bug in the Ollama I had installed, 0.31.1. The fix landed in 0.35.0, so I upgraded to 0.40.19.

Then the pin itself. csl checks the model file Ollama loads against a SHA-256 in the config. The first version trusted the one weight file Ollama reports. A review showed Ollama can load extra weight files that its answer leaves out, so the check now refuses the model unless there is exactly one. That is in csl v0.43.0. The pin does not prove the weights are safe, only that they are the bytes the publisher put out, and it needs Ollama on the same machine, and it can't see a hostile Ollama, a file swapped between the check and the embed, or a forwarded port.

I did look at bigger models. A test of the Qwen3 4B embedding model got started, and then I said "stick to the one we have". It stopped with no score. I also asked about Microsoft's harrier-oss-v1, first the 27B and then the 0.6B. The 0.6B is better on multilingual and worse on English retrieval, and it ships as safetensors only, no GGUF, which is the format of the file I host. The 27B file is 16.6 GB at a low quality setting. "stick to what we have then." Whether either would rank my notes better is not measured.

The last part was getting agents to use it. My first check ran from the build session, and it did not count: a test agent quoted the old instruction line word for word, because subagents get the text loaded at session start. From a new session, both fresh agents had the tool and the new line, and both opened with a plain code search anyway. Their answers were right, but the line named the tool, and a question like "which one did I settle on" did not read to them as "find a note". The second wording names the situation. With it, both fresh agents loaded `csl_docs_search`, searched with it first, and cited file and line.

What is left is mostly small. The first query after a while idle pays for loading the model. A top section can be a title block. The index reads main checkouts only and markdown only, which is what I asked for when I said never code, but it also means a note I am still writing on a branch is not in it yet. Twelve questions is a small test, where one question moves the first-place score by about 8 points. I still don't know why Ollama returned zero vectors at 32k. And the notes change faster than code: "we might want freshness like we have on code and such same need but for docs". That one is done: since later the same day, a docs search refreshes the notes that changed.

The code is in [code-search-local](https://github.com/mad01/code-search-local). The [semantic doc](https://github.com/mad01/code-search-local/blob/main/docs/semantic.md) covers the config, with a [section on the word search](https://github.com/mad01/code-search-local/blob/main/docs/semantic.md#word-search-over-the-same-sources). The model is the [qwen3-embedding 0.6B release](https://github.com/mad01/thismoon/releases/tag/models/qwen3-embedding-0.6b-q8_0/v1). For how csl got here, see [csl as a local MCP for code search](/blog/csl-local-mcp-for-code-search/) and [csl ask](/blog/csl-ask-let-the-small-model-read/).
