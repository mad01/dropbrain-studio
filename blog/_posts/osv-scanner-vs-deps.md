---
title: "I tested osv-scanner against my own dependency scanner"
date: 2026-11-14
slug: osv-scanner-vs-deps
description: "Agents ran Google's osv-scanner over the same repos as deps, the small scanner I maintain. Only 1 of 25 flagged packages showed up in both. Why that is, and why I'm keeping deps."
tags: security, supply-chain, go, developer-tools, mcp
ai_context: "Blog post comparing Google's osv-scanner v2.7.1 (run with go run, scan source -r, over an explicit list of 26 directories) with deps, a dependency scanner in github.com/mad01/thismoon (services/deps) that checks pinned versions against OSV. The test came from an agent review of thismoon that rated deps as light use and overlapping osv-scanner; subagents ran the scans on the author's Mac. Covers a failed --x-exclude by directory name that sent four public module names from a private repo to OSV, and which exclude patterns worked in a scratch test. Timings: osv-scanner 14 to 16 s with call analysis, 10 to 20 s without, 45.8 s on the first go run; deps check 32 to 36 s, not like for like. Findings in repos both tools scanned: 25 flagged packages, 1 shared (klauspost/compress 1.18.7, not imported or called), 18 only in deps (all in the Go module graph but not compiled in, from go list -m all: 275 modules against 108 read by osv-scanner), 6 only in osv-scanner (all from one requirements.txt with two pins, resolved to 44 packages). osv-scanner also flagged 10 packages in two repos missing from the deps registry. Counts per source, deps-only coverage (GitHub Actions refs, mise-installed tools), osv-scanner-only features tested (govulncheck call analysis, ignore entries with expiry, an experimental MCP mode with three tools), and deps weaknesses (per-module reachability that fails open, exact pins only, no .gitignore handling, last scan only, no yarn.lock or pubspec.lock parser, unregistered repos look clean). Decision: keep deps, register the missing repos, add a lockfile for the requirements.txt, run govulncheck per module. Ends with what the test does not prove: one maintainer, and more coverage is no proof of safety."
---

# I tested osv-scanner against my own dependency scanner

An agent review of my monorepo said one of my tools was redundant. The tool is deps, the dependency scanner I maintain, and the report put it like this: "Light use. Not on this repo's own fix path. Google's osv-scanner does the same scan."

That was the morning of 2026-11-14. I had asked agents to go through [thismoon](https://github.com/mad01/thismoon) and find the patterns and supporting services it doesn't need. In my words: we have been building and using this repos for a while and I'm trying to understand if some things should be removed and some not and why. A tool that another tool already covers is exactly that kind of thing. So in the next batch of jobs I added one line: "can we run and test osv-scanner".

[deps](https://github.com/mad01/thismoon/tree/main/services/deps) checks the pinned versions in my repos against [OSV](https://osv.dev). [osv-scanner](https://github.com/google/osv-scanner) is Google's scanner for the same database. If it really does the same scan, deps is code I can stop carrying.

## How the test ran

I didn't type the commands. A subagent ran the scans on my Mac and reported back, and later a second subagent ran them all again while it wrote the first draft of this post, timing osv-scanner several times and checking release dates and package upload dates as it went. My part was reading the reports. I pushed on what looked off.

osv-scanner ran straight from source:

```
go run github.com/google/osv-scanner/v2/cmd/osv-scanner@v2.7.1 \
  scan source -r --format json --output-file out.json <dirs>
```

It printed this as its version:

```
osv-scanner version: 2.7.1
osv-scalibr version: 0.5.3
```

v2.7.1 came out on 2026-11-09, v2.7.0 on 2026-10-12 and v2.6.0 on 2026-09-14. That's about one release a month.

The first run went wrong before any numbers came in. The agent passed `--x-exclude <name>` to skip one private repo by its folder name. The help text promises that works: "use g:pattern for glob, r:pattern for regex, or just dirname for exact match (can be repeated)". It didn't. That repo's `go.mod` got scanned anyway, so four public module names from it went to OSV, and even though they were public modules it was still a lookup I had asked the tool not to make.

The second agent reproduced it on a scratch folder with two tiny modules. `skipme` and `g:skipme` did not exclude the folder. `g:**/skipme` did. `g:**/skipme/**` did not. Its report also says `r:skipme` and the full path worked. After that, no run used an exclude at all. Every run got an explicit list of 26 directories.

deps ran the way it always runs, with `deps check`. These are the wall clock times, where call analysis is osv-scanner's check for whether Go code calls the vulnerable function:

| Run | Time |
| --- | --- |
| osv-scanner, first `go run` with download and compile | 45.8 s |
| osv-scanner, call analysis on | 14 to 16 s |
| osv-scanner, `--no-call-analysis=go` | 10 to 20 s |
| `deps check` | 32 to 36 s |

The osv-scanner times were noisy. One run with call analysis took 18.7 s, which is outside the range in the table, and the runs without it went anywhere from 10.4 s to 20.3 s. The walk over the filesystem alone took about 2 seconds. So I wouldn't read much into the gap. It isn't like for like either, because `deps check` also asks the package registries about each version and checks the tools mise installs, and osv-scanner does neither.

## Where the findings differ

In the repos both tools scanned, they flagged 25 packages between them. One was shared. 18 showed up only in deps. 6 showed up only in osv-scanner.

![Of the 25 flagged packages, 18 were only in deps, 6 only in osv-scanner and 1 in both](/blog/images/osv-scanner-vs-deps-overlap.png)

The shared one is `github.com/klauspost/compress` at 1.18.7, advisory GO-2026-6865. Both tools agree it doesn't reach my code. deps marked it `imported: false`, and osv-scanner's call analysis said `called=false`. In thismoon's `go.mod` it is an `// indirect` line, and `go mod why -m` shows how it gets in (trimmed):

```
# github.com/klauspost/compress
github.com/mad01/thismoon/services/brain/internal/search
github.com/sourcegraph/zoekt/index
github.com/prometheus/client_golang/prometheus
github.com/prometheus/client_golang/prometheus.test
github.com/prometheus/client_golang/prometheus/promhttp
github.com/klauspost/compress/zstd
```

It comes in through zoekt, a code search library, and the Prometheus client, by way of a test package.

All 18 deps-only findings carried the same mark. Every one was `imported: false`. That comes from how deps reads Go: it takes the whole module graph from `go list -m all`, which is 275 modules for thismoon, while osv-scanner read the `go.mod` file and reported 108. So old versions that sit somewhere in the graph and never get compiled in show up in deps and nowhere else.

The loudest case is an old `golang.org/x/crypto`. deps listed it with 46 advisories, in both ralph and kitty-session, two other Go repos of mine. Here is what `go mod why -m` says about it:

```
# golang.org/x/crypto
(main module does not need module golang.org/x/crypto)
golang.org/x/crypto v0.0.0-20210921155107-089bfa567519
```

In kitty-session it comes in through an old `golang.org/x/mod` in the module graph. None of that code ends up in a binary. deps still lists it. That is noise, though at least it's labelled.

The 6 osv-scanner-only findings all came from one `requirements.txt` in a private repo. The file has two exact pins and one package with no pin at all. deps reads only exact `name==version` lines, so it checked 2 packages, while osv-scanner got 3 packages from the file and then 44 once it had resolved everything those three pull in. As far as I can tell it did that through [deps.dev](https://deps.dev), but [its docs](https://google.github.io/osv-scanner/supported-languages-and-lockfiles/) describe that lookup only for Maven.

Six of the 44 were flagged: starlette 0.27.0, setuptools 9.1.0, fastapi 0.99.1, certifi 2026.7.22, pydantic 1.9.2 and transformers 5.9.0. setuptools 9.1.0 was uploaded to PyPI on 2014-12-29. I doubt a fresh install picks that version. I can't prove it, because there is no lockfile to check against. Either way it shows a real gap on my side: deps checks only what is pinned, and the unpinned part of that file was never checked.

Then there are the repos deps never saw. Four of the scanned repos weren't in the deps registry. osv-scanner flagged 10 packages in two of them, 7 in one and 3 in the other. deps showed nothing for those repos, and in deps nothing looks the same as clean. That one is on me, not on the code.

Side by side, per source, the counts look like this:

| Source | deps | osv-scanner |
| --- | --- | --- |
| thismoon Go modules | 275 | 108 |
| npm lockfiles in thismoon | 49 and 39 | 49 and 39 |
| `requirements.txt` | 2 | 3 from the file, 44 resolved |
| Swift `Package.resolved` | 6 | 3 |
| GitHub Actions refs | 39 in 5 repos | none in this run |
| All packages | 623 checked, 21 flagged | 461 |

On npm they agreed exactly. On Swift, the three that osv-scanner skipped sit inside a gitignored `*.xcodeproj`, because osv-scanner honours `.gitignore` and deps has no `.gitignore` handling in its walk at all. With `--no-ignore --all-packages`, osv-scanner's total went from 461 to 1,382.

Two things only deps covered here. It reads the action refs in GitHub workflows, 39 of them across 5 repos. osv-scalibr may have an opt-in extractor for those behind `--x-plugins`, and I didn't check. It also checks the tools I install with [mise](https://mise.jdx.dev), which aren't in any repo. The one finding from this whole test that still needs work came from there: an npm tool installed by mise carries node-forge 1.4.1, with 4 advisories and none of them marked as resolved in deps. Its zod 3.25.76 had 1 advisory, already marked.

osv-scanner has things deps doesn't, and I tried a few. Call analysis for Go, which is govulncheck under the hood, tells you whether a vulnerable function is called and not just whether a module is imported. It has an ignore file with an expiry date per entry. The agent tested that on a scratch module with one live entry and one expired one:

```
warning: ex/keep/osv-scanner.toml has at least one ignore entry using 'ignoreUntil' which has been deprecated in favor of 'effectiveUntil'
GO-2020-0015 and 2 aliases have been filtered out because: test
Filtered 2 vulnerabilities from output
ex/keep/osv-scanner.toml has unused ignores:
 - GO-2021-0113
```

The expired entry was not applied and got listed as unused, which is what you want. The field the test used is deprecated, as the first line says. It also has an experimental MCP mode. Listed live, it offers three tools: `scan_vulnerable_dependencies`, `get_vulnerability_details` and `ignore_vulnerability`. The docs page for it returned 404, so I only know what the binary itself says.

For Go, neither scanner is the one that decides anyway. thismoon's security docs say it in four words: "For Go, govulncheck decides." It runs as a workflow on pull requests that change `go.mod` or `go.sum`, every Monday, and on demand. It has its own blind spot too. It failed on one private repo whose Go files don't compile together, with "main redeclared in this block".

The test also turned up enough about deps that I should list it plainly. Its reachability check works per module, not per function, it fails open by counting a module as imported whenever the analysis fails, and it resolves only for the GOOS and GOARCH of the machine it runs on. In Python it reads only exact pins and resolves nothing. It has no parser for `yarn.lock` or `pubspec.lock`. A repo that isn't registered is never scanned, and that looks exactly like a clean result.

It also keeps only the last scan, with no history. The test proved that by accident. The second agent ran `deps scan`, which only lists the dependencies, after `deps check`, and that replaced the stored scan with one that had no advisories in it, so the page showed 0 flagged. A second `deps check` put it back at 21 flagged of 623.

deps is 6,881 lines of Go, not counting tests. I had a small model read the code and guess what would change if osv-scanner did the scanning inside it ([how that kind of ask works](/blog/csl-ask-let-the-small-model-read/)). Its rough count was about 1,500 lines that could go, about 700 rewritten and about 4,650 that stay. Nobody checked that line by line. Even if it is off by a lot, most of deps is not the scan.

So I'm keeping deps. In my repos, what osv-scanner added over it was the resolved `requirements.txt`, and the honest fix for that is a lockfile. What deps adds is the registry, the Actions refs and the mise tools, and the one live finding came from that last part. The plan is three changes: register the repos that are missing, add a lockfile for that `requirements.txt`, and run govulncheck per module.

## What this doesn't prove

This was one test on one day, over my own repos, run by agents I pointed at it. deps found more than osv-scanner did, and 18 of the extra findings are code that never gets compiled in. More findings is not more safety.

And yes, it's just one person, and I can do mistakes too. Just because I get more coverage does not mean it should be trusted as a proof that there can't be risks and missed security fixes that need to be applied. osv-scanner ships a release about once a month. deps has me.

deps lives in [thismoon](https://github.com/mad01/thismoon) under `services/deps`.
