---
title: "I Built a Session Manager for Kitty and Claude Code"
date: 2026-03-02
slug: kitty-session-manager-for-claude-code
description: "kitty-session (ks) is a small Go tool that gives kitty named sessions: one OS window per project, Claude Code on top and a shell below, closed and opened again by name. No tmux."
tags: macos, kitty, claude-code, terminal, go, tooling
image: "/blog/images/ks-session-reopens.png"
ai_context: "Blog post about kitty-session (ks), a Go terminal UI built with Bubble Tea and Lipgloss that adds named sessions to the kitty terminal. Each session opens a kitty OS window split into Claude Code on top and a shell below, using kitty remote control, and is stored as JSON under ~/.config/ks/sessions. It includes a repo picker (formerly a separate tool called dopper) that finds git repos with 32 concurrent workers. The post covers the first version, its limits (needs allow_remote_control, fixed layout, only running/stopped status), and the changes in the following days: Claude Code state detection via terminal text and hooks, a Haiku classifier agent that had to be restricted, a wrong idle-versus-waiting guess, a macOS provenance kill fixed with codesign, and session restore."
---

# I Built a Session Manager for Kitty and Claude Code

I don't like tmux. The keybindings feel foreign, copy and paste on macOS is rough, and a multiplexer running on top of a terminal that can already split itself feels backwards to me. Kitty already does splits, tabs and OS windows.

Then Claude Code became part of my day. I had four or five repos open, and each one needed a Claude pane and a shell pane. I had no way to keep track of what ran where. When I closed a tab the context was gone, and coming back meant building the layout again by hand.

What kitty lacks is a session. You can't give a group of panes a name, close it, and bring it back later. So I built kitty-session, `ks` for short.

![A closed session opens again by name, with Claude Code on top and a shell below](/blog/images/ks-session-reopens.png)

## What ks does

A session has a name and a directory. When you open it, ks opens a new kitty OS window in that directory and splits it, with Claude Code on top and a shell on the bottom. When you close it with the `c` key in ks, the session stays on disk, so you can open it again by name.

![Running session with Claude Code on top and shell on bottom](/blog/images/ks-running-session.png)

These are the commands in the first version:

```
ks new -n my-project -d ~/code/my-project
ks open my-project
ks list
ks close my-project --keep
```

`new` needs a name with `-n`. The directory with `-d` is optional, and without it ks uses the directory you are in. `list` shows every session as running or stopped. `close` is not like the `c` key: without `--keep` it removes the session file too.

Each session is a small JSON file under `~/.config/ks/sessions` with four fields: `name`, `dir`, `created_at` and `kitty_tab_id`. That last one is the id of a kitty tab. The function that opens a session is called `LaunchTab`, but it creates a new kitty OS window, and ks saves the id of the tab inside that window.

The main screen lists the sessions with their status and directory.

![Session list showing status badges and directories (a drawn example, not a screenshot)](/blog/images/ks-session-list-example.png)

ks drives kitty through its remote control. Opening a session is two launch calls. The first makes the OS window, and the second splits it and starts the shell pane:

```
kitty @ launch --type=os-window --cwd=<dir>
kitty @ launch --type=window --location=hsplit --bias=30 --cwd=<dir>
```

The shell pane is the one that gets the bias of 30, so it takes 30 percent of the height. After that, ks uses `set-tab-title` to name the tab, and `focus-tab --match=id:N` and `close-tab --match=id:N` to switch to that tab and close it. The `N` is the tab id from the session file.

The ks you install today started as two tools, a ks that managed sessions and a repo finder called dopper. On the day of the first release I merged them into one repo and one binary. Claude Opus 4.6 is a co-author on that merge commit. dopper became the `ks repo` subcommand, and its config moved into `~/.config/ks/` next to the sessions.

You list the folders to search under `dirs` in `~/.config/ks/config.yaml`:

```yaml
dirs:
  - ~/code
  - ~/src
```

The finder walks those folders with 32 worker goroutines. It's a concurrent breadth-first search: each directory is read with `ReadDir` and checked for a `.git`, and the repo name comes from reading `.git/config` directly. The fuzzy search on top is go-fuzzyfinder.

![You name the folders, and 32 workers find every git repo in them](/blog/images/ks-repo-finder.png)

The interface is Go with [Bubble Tea](https://github.com/charmbracelet/bubbletea) v1.3.10 and [Lipgloss](https://github.com/charmbracelet/lipgloss) v1.1.0. There is a help overlay with every keybinding.

![Help overlay showing all keybindings](/blog/images/ks-help.png)

To install it, ks needs remote control turned on in `kitty.conf`:

```
allow_remote_control yes
```

Then build it:

```
git clone https://github.com/mad01/kitty-session
cd kitty-session
make install
```

`make install` builds `ks` and copies it into a bin folder in your home directory.

## Limits of the first version

It only works with `allow_remote_control yes` set. The layout is fixed, Claude Code on top and a shell on the bottom, and there is no setting to change it. The status in the first version was running or stopped. It told you nothing about what Claude was doing in a session.

The whole thing was small and quick. The repo and the first version of this post came out of the same afternoon.

## The days after

The status was the first thing I changed. The next day ks got badges for working, waiting for input and idle, and the first two pulse. To get them, ks read the terminal text of each session with `kitty get-text` every 3 seconds and guessed the state from it.

Reading screen text is a guess, so later the same day I made it a hybrid. Claude Code hooks now write a state file per session. ks only falls back to parsing the terminal text when the hooks are missing or the state is older than 10 seconds. I also had to fix the hook format when it no longer matched Claude Code's new schema.

The same change added an `--agent` flag. It spawns a background Haiku session that reads the terminal text of the running sessions, over and over, and classifies the state of each one. That agent did more than I wanted. It could create macOS launch agents (plist files) and scripts, so I restricted its tool permissions to stop that, and to stop it writing anywhere outside the state directory.

I also got one guess plainly wrong. When ks saw no sign of work, I figured Claude was more likely idle than about to start, so I made idle the default. Ten minutes later I reverted it to waiting. That is a badge of its own, apart from waiting for input. In the code it stands for "unknown", while idle stands for "done". So idle said a session was done during the gaps between tool calls, while Claude was still in the middle of a task.

![In each gap between two tool calls, ks showed idle while the task was still running](/blog/images/ks-idle-gap.png)

Renaming a session came that day too, as `ks rename` and the `r` key, with a text input for the name. My first try at rename called focus on the session's tab before setting the title. That moved focus over to the session's OS window and broke the ks interface. Now ks sets the title by the window's id and doesn't touch the focus.

Then there was `make install`. On macOS the copied binary got the `com.apple.provenance` attribute, and the kernel killed it. Install now clears that attribute and codesigns the binary after copying it.

Two days after the first version, ks got session restore, with a soft-delete trash so a deleted session isn't gone for good. The code, with all of these changes, is at [github.com/mad01/kitty-session](https://github.com/mad01/kitty-session).
