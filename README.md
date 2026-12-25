# Paper cuts

[![CI](https://github.com/dataandbytes/paper-cuts/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dataandbytes/paper-cuts/actions/workflows/ci.yml)

Say ten people on a team each lose half an hour a week to something dumb. Rebuilding the same report. Chasing the same approval. Fixing the same config file after every release. Over a 46-week working year that comes to 230 hours, or close to six weeks of one person's time.

Nobody approves that spend, because nobody sees it. Half an hour is too small to raise in a meeting and too annoying to forget. When someone does fix it, they rarely go back to see if the fix worked. I think that second part is the bigger problem. It's how you end up with a folder of scripts nobody runs.

Paper Cuts is an agent skill for that half hour. You complain when something wastes your time, and it keeps count. When you ask, it picks one problem and helps you build the fix. A few weeks later it checks whether the problem really went away.

## What it's like to use

You grumble at your agent:

> ugh, rebuilding the weekly report by hand again. 40 minutes.

It logs that and gets out of the way. A few weeks later you ask what to fix. It tells you the report has cost you two hours in the last 28 days, and offers to build a saved query and a template with you. You start using them.

A month after that, you ask if it was worth it:

```
rebuild-weekly-report: holding
  fix: Saved query and template (template, 2026-02-02)
  before: 4x in 28 days (1.0/week)
  after: 0x in 28 days (0.0/week), went fine 3x
  estimated time saved so far: 160 min, minus 30 min to build = 130 min net
```

That's real output from the script, run on made-up data.

## If this sounds like you

| What's bugging you | What the skill does |
|---|---|
| "I was busy all week and can't say with what." | Keeps a dated count of the things that got in your way. |
| "I know I should automate something. No idea what." | Ranks problems by the minutes you reported and works out how long a fix takes to pay for itself. |
| "We do retros and nothing changes." | Picks one fix, builds it with you if it can, and won't start a second without being told to. |
| "I made a template for that. I think it helped?" | Compares the weeks before with the weeks after. |
| "I can't remember what I improved this year." | Exports a table of problems, time lost and fixes tried. |

## It won't take silence as good news

If you stop logging a problem, maybe it's fixed. Or maybe you got bored of logging. A simple tracker can't tell these apart and will happily congratulate you.

This one says `unproven` and asks whether the situation has come up since. It needs two occasions where things went fine before it will say the fix is holding. That's a bit stubborn, but I'd rather have a tool that admits it doesn't know.

It also doesn't assume automation is the answer. The [list of fixes](references/fixes.md) starts with "stop doing it".

## Install

You need Python 3.9 or newer. There's nothing else to install. Copy the `paper-cuts` folder into your agent's skills directory. For Claude Code on Windows:

```powershell
Copy-Item -Recurse paper-cuts "$HOME\.claude\skills\paper-cuts"
```

On macOS or Linux:

```sh
mkdir -p ~/.claude/skills && cp -r paper-cuts ~/.claude/skills/
```

Then start a new session and complain about something. The first time, your agent will probably ask permission to run `papercuts.py`. Nothing gets logged until you say yes. If you'd rather not start from nothing, try one of these:

- "What do I keep redoing? Look at my commits in this repo."
- "Do my weekly review."
- "Did that report template actually save me any time?"

## Where your data goes

The ledger is a plain text file at `~/.papercuts/ledger.jsonl`. You can open it, edit it or delete it. Set `PAPERCUTS_LEDGER` if you want it somewhere else.

The script never touches the network. Your agent does read what the script prints, though, so whatever you log goes to the model provider you use. Leave out anything you wouldn't put in a chat.

The commit scan only looks at your own commits, going by your git email. The skill is told to log situations and leave names out, and to turn down requests to score a coworker. Those are instructions to a model, so they aren't guarantees.

## What it can't do

It only knows what you tell it. The minutes are your own guesses, which makes the savings guesses too. A before-and-after comparison also can't rule out a quiet month. Use it to decide what to fix next. Don't put the numbers in a business case without checking them.

## Tests

```sh
python -m unittest discover tests
```

The unit tests cover the script and check that the docs match it. GitHub runs them on Linux and Windows for every pull request. The [eval cases](evals) cover how an agent should behave, including the one where silence looks like success. Those need real Claude runs, so CI leaves them out.

## Where the idea came from

I started by looking at [last-1-year](https://github.com/Neeeophytee/last-1-year), a set of skills for reviewing your year from your own records. It's careful about evidence, and it's a good choice if you want to look back. I wanted something for the other 51 weeks, while there's still time to change things. No code or text is copied from it. The two get along: a year of `export` output is decent raw material for an annual review.

## License

[MIT](LICENSE)
