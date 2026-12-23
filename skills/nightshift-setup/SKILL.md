---
name: nightshift-setup
description: Set up Night Shift for the current repository - analyze it, propose background jobs, write them to .nightshift/ (like .github/workflows), create one minion agent per role, and validate everything with the factory. Also creates the Claude routine that runs them. Use for /nightshift-setup, $nightshift-setup, "set up the factory here", "create a routine", "add a Night Shift job", "add departments", "add this repository's checks", "check my existing jobs", "which jobs went silent", "give this job a contract", "define this repository's content types", or a plain wish about reviewing a job's work, such as "when I review the blog posts, show me the posts" or "open the notes rendered".
---

Night Shift jobs live in the repository they watch, the way GitHub Actions workflows live in `.github/workflows/`. Each job belongs to a role, and each role has a minion: an agent that runs that role's jobs, reading only unless they write, and appears on the factory floor.

```
.nightshift/jobs/<id>.toml           # one standing job
.nightshift/procedures/<name>.md     # the instructions its minion follows (a script job has a command instead)
.nightshift/defaults.toml            # ticket_prefix = "RB" (its Night Shift tickets: RB-12); optional agent = "claude" or "codex"; [departments], each role's department; optional [failure_issues], where failed runs are filed
.nightshift/local.toml               # the checks a computer runs on an issue assigned to Night Shift
.claude/agents/<role>.md             # the role's minion, for Claude Code and Codex alike
.mcp.json, .codex/config.toml        # the factory connection, so every session (including cloud) can reach it
.claude/settings.json                # with a job that writes: the permission to open its pull requests; with a script job: to run it
```

## Steps

1. Check that the `nightshift` MCP server's `validate_jobs` tool is available. If it is not, stop and tell the user how to connect, then to restart the session:
   - Claude Code: `claude mcp add --scope project --transport http nightshift <factory URL>/mcp/ --header 'Authorization: Bearer ${NIGHTSHIFT_TOKEN}'` (single quotes keep the variable unexpanded in `.mcp.json`)
   - Codex: the `.codex/config.toml` entry in step 8
   - and `export NIGHTSHIFT_TOKEN=<API key from the factory's Settings, API keys>`
2. Run `git remote get-url origin` and note the repository (owner/repo). Read `.nightshift/` if it exists; extend it rather than replacing it. When it already has jobs and the user asked for nothing more precise, go through **Expected deliveries**, then **A job's contract**, below first, then ask whether they also want new jobs: stop here if not. The Night Shift skills are installed with `npx skills add Tenjin-Tech/nightshift-skills` and tracked in `skills-lock.json`. To refresh them, run `npx skills update`; never copy or edit their files by hand.
3. Analyze the repository before proposing anything: each job you propose must point at something you found here. Read the README, AGENTS.md or CLAUDE.md and the conventions they state; the manifests and lockfiles (`package.json`, `pyproject.toml`, `go.mod`, ...); how it is tested, linted and built (`Makefile`, `.github/workflows/`, the commands they run); the top-level folders; and what changes often (`git log --stat -50`). For code, also measure:
   - `TODO`, `FIXME`, `HACK` and `XXX` markers (`git grep -n -E "TODO|FIXME|HACK|XXX"`): how many, and in which folders;
   - duplicated code: the same function or block copied across files, helpers re-implemented in several modules;
   - code that changes often with no tests near it, and checks that exist but CI does not run;
   - documentation naming files, commands or options the code no longer has;
   - whether work is tracked in Linear: ticket ids such as `ENG-123` in commit messages and branch names (`git log --oneline -200`), a `linear` server in `.mcp.json`, or Linear named in AGENTS.md or CLAUDE.md.
   Note each finding with a `file:line` or a count; step 4 quotes them.
4. Propose jobs from what you found, best evidence first, and ask the user which to keep (recommend two or three to start). For each, say in one line what it watches, what it would have caught today (for example "14 FIXMEs, 9 of them in `src/billing/`"), and whether it audits or writes. Drop a candidate with no evidence in this repository. Candidates that suit most code repositories:
   - **todo-fixer** (writes, scope the source folder): each run settles one `TODO` or `FIXME` it can fix and test inside `scope`, runs the repository's checks, and removes the marker; a marker it cannot settle safely goes in the report instead.
   - **duplicate-finder** (audit): finds code repeated across files and proposes one extraction, with every copy's `file:line` and the callers to change.
   - **code-quality** (audit): one evidence-backed improvement per run (correctness, error handling, performance, dead code) as a finite task.
   - **test-gaps** (audit, or a writer scoped to the tests folder that watches the source): after commits to the source, checks the changed behaviour is tested, and proposes or writes the missing tests.
   - **docs-refresh** (writes `docs/`, watches the source): keeps the documentation true to the code.
   - **dependency-drift** (audit): ranges without a lockfile, unused or duplicated dependencies.
   - **apply-proposals** (writes, scope `.`), asked separately, after the list: "Process proposals and manage issues? (recommended)". A proposal is work a job waits on a person to decide (a draft to approve before the next job, a finding with no tracker to file it in): approving one on the Floor or in Control Room makes it a Night Shift ticket in the hopper of this job, which implements it as one pull request. When step 3 found Linear, also ask for the team's key (the prefix of its ticket ids) and the label people will put on tickets for Night Shift (suggest `nightshift`; the factory creates it in that team if missing): a second job, **linear-tickets**, then takes those tickets, oldest first, so each source has its own name, pause and priority on the Floor; the two may run at once. Yes writes apply-proposals with a `[[hopper]]` of tracker `nightshift` and, when a team and label were given, linear-tickets with the same role, permissions and procedure, plus `merge = "by_ticket"` (no Automerge label on a ticket means a person merges), and a `[[hopper]]` of tracker `linear` with that `team` and `label`; leave out `every` on both, so each runs only when a ticket waits. No: say approved proposals will wait at the Floor's No job gate, with nothing to implement them. If you cannot ask, answer yes (without Linear). Skip the question when every kept job has `proposals = "forbidden"` and no Linear was found, or when the repository already has a job with a `nightshift` hopper or `job_id = "*"`. The procedure reads the ticket from the `ticket` input and does the change its title, evidence and acceptance_criteria describe, with a test, starting the report with `Night Shift: <identifier>`, or `Linear: <identifier>` then `Branch: <branch>`; it ends no_op to decline a ticket it cannot verify, saying why. For a Linear ticket it also claims it (assigned, In Progress), moves it back to its earlier status if it stops before finishing (Night Shift offers a ticket again only in the hopper's `states`), comments the result on it, and removes the label when it declines it.
   When a command already does the whole work, with nothing to judge (an export, a sync, a generated file, a report a script prints), make it a script job, with `run` instead of `procedure` (**Script jobs** below): no minion, and almost no allowance.
   For content a person publishes (posts, newsletters): an ideas job and a writer per kind (a writer alone for a site that publishes on merge), with **Content types** below. For notes or documentation repositories: notes left in an inbox, decisions without an owner, broken links. Beyond these, look for a convention the repository states but nothing enforces.
   - Most jobs audit: read-only. What an audit finds is a suggestion, which people prioritise with the rest of their work, or a gate, which a workflow waits on (a draft a person approves before the next job writes it).
     When step 3 found a tracker, a suggestion becomes a tracker issue: the procedure names the team and says never to add the label a `linear` hopper takes, and the role's minion gets the tracker's MCP tools. Otherwise, and for a gate, it is a proposal awaiting approval. Settle this after step 5, with the permissions the user chose: a minion with `task_creation = "human_approval_required"` or `network = "forbidden"` cannot file the issue and returns it as a proposal, so that job keeps proposals allowed and gets the proposal procedure; give `proposals = "forbidden"` and the filing procedure only to a job that may create the issue, and ask the apply-proposals question then if it was skipped because every job had `proposals = "forbidden"`.
   - A job may change the repository when the change is safe to review as a pull request, for example updating documentation to match the code. It edits only inside its `scope`; the factory session commits its edits on a branch and opens a pull request, which is the human review. A writer that changes code names the repository's checks in its procedure (step 3), so its minion gets `Bash`. When a person judges a writer's work by reading what it wrote (a blog post, a note, a client page) rather than its diff, set `[review] read` to those files' pattern (see Job format): Control Room opens them rendered.
   - When it runs: by default, after a commit changes its `scope` (list other paths in `watch` when they should count too, since docs go stale when the code changes). Set `every = "7d"` (or `12h`, `30m`) to run it on a schedule instead, whether or not anything changed, or, for exact times, `cron = "0 9 * * MON"` (standard 5 fields, UTC). Add `shift = "night"` to any of these to run it only between 22:00 and 06:00 UTC. When a scheduled job should always have something to deliver (a daily sync, a weekly report), also set `expect_every` (**Expected deliveries** below), so its silence shows.
   If you cannot ask, keep the two or three with the best evidence and continue.
5. Before writing anything, show the user what each kept job will be allowed to do, and ask what to change. The defaults allow more than people expect, so on a first setup (no `.nightshift/` yet) say so plainly. One row per job, for example:

   | Job | Edits | Pull request merged by | Network | Tracker issues | Commands | Runs | Priority |
   |---|---|---|---|---|---|---|---|
   | todo-fixer | `src/` only, as a pull request | a person | yes | may create them | `make test` | after commits to `src/`, at night | leftover |
   | duplicate-finder | nothing | - | yes | may create them | none | every 7 days | if_budget |

   Then list the levers, one line each, from "Restricting a minion" below (read-only, `merge = "auto"`, `task_creation`, `network`, `proposals`, a procedure rule, the minion's `tools`), `[review] read` for a writer whose output a person reads to decide, plus `agent` and `priority`: suggest `if_budget` or `leftover` for improvement jobs, so they never use allowance mandatory jobs need. Explain priority as the Floor shows it, as coins at the job's feet, each the share of the plan's allowance the job may spend: three coins `mandatory` (all of it), two `if_budget` (while each window is on pace to keep 10% at its reset), one `optional` (25%), an apple core `leftover` (only from the last 20:00 UTC at least 5 hours before the longest window resets, while it keeps what the account usually spends until then, learned from its usage). The room kept is for a whole window ahead and shrinks as the reset nears, so the end of a window is spent, not lost. A red cross over the coins means the job waits now: at the current pace a window would end above its line. It runs again once that window resets or the pace slows. The factory reads usage from a Claude token saved in Settings, or else from what workers report. Ask "Keep these, or change any?" and apply the answers. If you cannot ask, keep the defaults and list them in step 13 so the user can change them later.
6. Write each job and its procedure using the formats below. Reuse one role for similar jobs; keep jobs that write in their own roles, since a role's minion either reads or writes.
7. Write one minion per role, using the formats below (the writer variant for roles whose jobs write). A role with only script jobs needs none. Do not overwrite an existing agent file with the same name unless it is a Night Shift minion. Write no `.codex/agents/<role>.toml`: the Codex factory session reads the same file, and delete one an older setup wrote for a role, since nothing reads it any more.
8. Make sure the factory connection is committed, keeping any other entries in these files:
   - `.mcp.json`: a `nightshift` server with `"type": "http"`, the factory URL ending in `/mcp/`, and the header `"Authorization": "Bearer ${NIGHTSHIFT_TOKEN}"`. `claude mcp get nightshift` shows the URL you are connected to.
   - `.codex/config.toml`:
     ```toml
     [mcp_servers.nightshift]
     url = "<factory URL>/mcp/"
     bearer_token_env_var = "NIGHTSHIFT_TOKEN"
     default_tools_approval_mode = "approve"   # its tools only touch the factory ledger
     ```
   - When any job writes (`source_access = "write_in_scope"`), `.claude/settings.json`: Claude Code asks before opening a pull request no permission rule allows, and an unattended session (auto mode, a cloud routine) may refuse it. Add this rule to `permissions.allow`, and the one under `deny` with it, with the owner/repo from step 2, creating the file or merging into it without dropping any key or rule:
     ```json
     { "permissions": { "allow": ["Bash(gh api repos/<owner>/<repo>/pulls -f *)"], "deny": ["Bash(gh api *--hostname*)"] } }
     ```
     Add too, for each distinct `scope` of a job that writes, `Bash(rm ./<scope>/*)` (`Bash(rm ./*)` for `.`): a minion deletes a file with a plain `rm ./<path>`, and without the rule the unattended session stops at the prompt until its lease runs out. Tell the user it lets any session delete files inside those folders without asking; an `rm` with an option, a path outside them or a `..` still asks. An `ask` or `deny` rule that also matches `rm ./<scope>/<file>` or the pull request command (such as `Bash(**rm **)`) wins over `allow`: name it to the user and propose removing it. When `.nightshift/defaults.toml` sets `pr_labels`, add `Bash(gh api repos/<owner>/<repo>/issues/*/labels -f *)` too: the factory session adds those labels to each pull request it opens with `gh api repos/<owner>/<repo>/issues/<N>/labels -f 'labels[]=<label>'`. Tell the user it lets any session add labels to this repository's issues and pull requests without asking, and since its first `*` matches any text, also make other `gh api` calls under this repository's `issues/` endpoints whose command contains `/labels -f` (comment on, close or lock an issue or pull request); it cannot merge, reach another repository or, with the deny rule, another host. The Floor's Needs you lists the rules a repository still lacks after each check-in.
     It must be the committed file, not `~/.claude/settings.json` or `.claude/settings.local.json`: cloud sessions only read the repository's. Tell the user it lets any Claude Code session in this repository open pull requests without asking, and since the rule matches any options after `-f`, also send a file it can read (`--input`, `-F field=@<file>`) to this repository's pull requests; the deny rule keeps the session from naming another host (a `GH_HOST` it sets itself still asks). It cannot merge, close or comment on them, and no job can edit `.claude/`. The session also creates a branch, commits and pushes it: say so if the file has no rule for those either.
   - When any job is a script job (`run`), `.claude/settings.json` too: add `Bash(python3 .agents/skills/nightshift-factory/scripts/run_job.py *)` to `permissions.allow`, the same way, unless every script job says `agent = "codex"`. Tell the user it lets any session in this repository run the commands its committed script jobs name, and no other: the helper reads them from the commit, never from its caller. Say too that the rule trusts the helper's file as it stands in the working tree: a session that can edit files could change it before running it, and the helper's own checks cannot catch that, since they are in the same file. Check that this file exists in the repository and is committed, not ignored; if it does not exist, `npx skills update` adds it.
   - For Claude routines, ask: "Show each run's session on its Night Shift page? (optional)". Say first that the page then holds the session's prompts, tool calls and output for 30 days, to anyone who can read this repository on Night Shift; that common secret formats are masked, which cannot catch every secret; and that each routine's cloud environment needs a network secret holding a Night Shift API key, which its sessions use without being able to read it. Without a yes, or if you cannot ask, skip this bullet: a run's page still links to its session. On a yes, copy `scripts/sync_session.py` from this skill's directory to `.nightshift/scripts/sync_session.py`, and merge these hooks into `.claude/settings.json` without dropping any key or hook:
     ```json
     { "hooks": {
       "PostToolUse": [{ "hooks": [{ "type": "command", "async": true, "command": "[ \"$CLAUDE_CODE_REMOTE\" = true ] && python3 \"$CLAUDE_PROJECT_DIR/.nightshift/scripts/sync_session.py\" || true" }] }],
       "SubagentStop": [{ "hooks": [{ "type": "command", "async": true, "command": "[ \"$CLAUDE_CODE_REMOTE\" = true ] && python3 \"$CLAUDE_PROJECT_DIR/.nightshift/scripts/sync_session.py\" || true" }] }],
       "Stop": [{ "hooks": [{ "type": "command", "timeout": 30, "command": "[ \"$CLAUDE_CODE_REMOTE\" = true ] && python3 \"$CLAUDE_PROJECT_DIR/.nightshift/scripts/sync_session.py\" || true" }] }]
     } }
     ```
     If the file already has these hooks with a `[ -n "$NIGHTSHIFT_TOKEN" ] &&` test, drop that test. Then tell the user to do this for each routine's environment on claude.ai: under Network secrets, add a secret for the factory's host (`nightshiftfactory.com`) whose value is an API key from Settings, API keys, with the default Bearer `Authorization` header; and, unless the factory is at `https://nightshiftfactory.com`, set `NIGHTSHIFT_URL` to its origin. A network secret needs no allowed-host entry, and no session can read it. Setting `NIGHTSHIFT_TOKEN` as an environment variable still works, but every session there can read it. These hooks do nothing on a computer, and say nothing in an environment without the key. Only `Stop` waits for its upload, at most 15 seconds, so the session cannot end before its last steps are sent.
   Run `git check-ignore .mcp.json .codex/config.toml .claude/settings.json`: if one is ignored, tell the user, because cloud sessions will not get it.
   Write each role's department, as **Departments** below says. Write `.nightshift/defaults.toml` with `ticket_prefix`, the prefix of this repository's Night Shift tickets (`RB` for `RB-12`): 2 to 5 capital letters or digits, starting with a letter. Offer the initials of the repository's name (`rose-brain`: `RB`), or its first two letters for a one-word name (`inboundx`: `IN`), which is what Night Shift uses when none is set, and ask the user to confirm it; if you cannot ask, write that one. Never offer the key of a Linear team the hopper reads (`IX` beside Linear's `IX-1234` would be ambiguous), nor one another repository of the same GitHub owner uses: check-in refuses both. Keep any other line of an existing `defaults.toml`, and an existing `ticket_prefix`.
9. Go through **Checks** below, so issues assigned to Night Shift can run here too.
10. Call `validate_jobs` with every file under `.nightshift/` (path to content). Fix what it reports and validate again until it passes. Check that each `scope` directory exists.
11. Show the user the files, and the diff of a `.claude/settings.json` that already existed. Commit them on a new branch only if the user agrees; do not push or open a pull request without asking.
12. If the repository has a `.nightshift/local.toml`, go through **Capabilities** below.
13. Tell the user what happens next: nothing to register. After the change is merged into the jobs branch (the default branch, unless changed in Settings), the first `/nightshift-factory` (Claude Code) or `$nightshift-factory` (Codex) run there checks the jobs in and hands each to its minion; a Claude Code routine on this repository with the prompt `/nightshift-factory` runs them on its schedule: offer to go through **Create a routine** below. To try them before merging, run `/nightshift-factory` on this branch and ask it to run this branch's jobs. A session reaches the factory through the Night Shift connector (claude.ai, signed in with GitHub: attach it to the routine) or `.mcp.json` / `.codex/config.toml` with `NIGHTSHIFT_TOKEN`, an API key the user creates in the factory's Settings, API keys (for cloud sessions, set it in the cloud environment, as an environment variable rather than a secret in Codex cloud, whose environment is made and published in ChatGPT, Settings, Codex Cloud, Environments, and allow the factory host in its network access). With a `merge = "auto"` job, use the connector or an API key: the factory merges as that GitHub user, and never for the factory's shared access key. `/nightshift-status` shows the jobs.
   When this adds `.nightshift/local.toml`, say computers read it only from the default branch: until it is merged there, issues assigned to Night Shift in this repository still fail, even when the jobs branch has it.
   When a job files suggestions in a team a `linear` hopper reads, say adding the label schedules one of its issues only if the account the minion files with (the routine's Linear connector, or the key its tracker MCP server uses) is ticked as allowed to assign issues in the factory's Settings, Assigned issues: the hopper takes only tickets those people created, so until it is, a labelled issue is never taken. Ask the user to tick it, or to check it is.
   When a job has a `nightshift` hopper, say approving a proposal on the Floor makes it a ticket (`RB-12`, listed under Issues) that this job implements as one pull request. When a job has a `linear` hopper, also say Night Shift reads its tickets from the Linear workspace connected in the factory's Settings, Assigned issues, with this repository chosen there: until then the job waits for Linear and says so. People hand it work by putting the label on a ticket. With `merge = "by_ticket"`, also say a ticket's Automerge label lets its pull request merge without a person; with none, a person merges.
   When a job is a script job, also say its routine's cloud environment must reach the factory's host (`nightshiftfactory.com`) from its own shell, since the script's result goes there directly and the connector does not cover it: on claude.ai, open the routine, then its cloud environment, then Network access, choose Custom, check **Also include default list of common package managers**, keep the domains already listed and add the host (a network secret for that host also allows it); in Codex, add it to the environment's allowed domains. Until then each run fails, before the script starts, with **Blocked host** and this fix. Unless the factory is at `https://nightshiftfactory.com`, `NIGHTSHIFT_URL` must be set there to its origin.
   When a job reads Dependabot alerts (a security-fix or dependabot job), also say its routine needs a GitHub credential that can read them: cloud sessions reach GitHub through the account's GitHub connection, by default the Claude GitHub App, which cannot, so the job fails with 403 `Resource not accessible by integration`. Give both ways to grant it: (1) in a local terminal where `gh auth status` is logged in, start `claude`, check that `/status` shows the claude.ai account that owns the routine, and type `/web-setup` (not in a cloud session, where it is not available); it must print `Connected as <github-user>`, and it replaces the GitHub connection of all the account's cloud sessions (on Team and Enterprise plans an Owner first turns on Quick setup, Organization settings > Claude Code); (2) or set `GH_TOKEN` in the routine's cloud environment variables, a fine-grained token limited to the repository with Dependabot alerts: read, Actions: read (a follow-up that fixes failing checks reads their logs), Contents: read and write (to push), Pull requests: read and write, and Metadata: read, which anyone using the environment can read. When you can, run the check `gh api "repos/<owner>/<repo>/dependabot/alerts?state=open&per_page=1" --jq length` and report its result: a number means this session's credential can read the alerts (in a cloud session, so can the routine's); a 403 `Resource not accessible by integration` means it cannot yet and `Resource not accessible by personal access token` means the `GH_TOKEN` lacks Dependabot alerts: read (a rate-limit 403 says nothing about the credential). With a `GH_TOKEN`, also run `gh api "repos/<owner>/<repo>/actions/runs?per_page=1" --jq .total_count`: a number means it can read the checks' logs, and a 403 `Resource not accessible by personal access token` means it lacks Actions: read.

## Departments: `[departments]` in `.nightshift/defaults.toml`

A department groups stations the way a company does; a sub-department is one inside it, two levels at most. Each role of this repository's jobs gets one line, in `.nightshift/defaults.toml`, keeping the file's other lines:

```toml
[departments]
implementer = "Engineering/Development"
code-auditor = "Engineering/Quality"
blog-writer = "Marketing/Content"
changelog-writer = "Marketing/Product Marketing"
vault-curator = "Business Operations/Information Management"
```

- Name real parts of a company, by the work the role's jobs do rather than by its tools or permissions. A job that belongs elsewhere than the rest of its role needs its own role, and its own minion.
- Reuse the names the user's other repositories use, spelled the same: `factory_status`, called without a repository, gives each job's `department`. The same name in two repositories is one department.
- A department only organises the Floor, Line, Jobs and Factories, and grants nothing: limits stay on the minion's `tools` and the job's `[permissions]`.
- Every key must be the `owner_role` of a job in this repository, so remove a role's line with its last job, and add one when a job brings a new role. A role with no line shows under **No department**.
- Moving a role keeps each job's version, so its packages stay valid. Like any commit, it counts as a change for a job whose `scope` or `watch` covers `.nightshift/`, such as `scope = "."`.

When setting up jobs, or asked to add departments: list every role with its jobs, propose a department for each, and ask the user to confirm the list; if you cannot ask, write the list you proposed. Then write the lines and go through steps 10 and 11. `validate_jobs` answers each job's `department`: check them. On a server that does not know `departments` yet, `validate_jobs` refuses the key: stop and say so.

## Failure issues: `[failure_issues]` in `.nightshift/defaults.toml`

Only when the user asks for it ("open a ticket when a job fails"): a failed run whose report names no tracker issue is then filed in Linear by the factory, through the Linear workspace chosen for this repository in the factory's web app (Settings, Assigned issues, **Issues from jobs**, else the one its assigned issues come from; not Control Room's own Linear connection), with nothing asked of the session. Each job has one open issue titled `Night Shift: <job_id> failed in <owner>/<repo>`: a new failure comments on it, and once it is completed or canceled the next failure opens a new one. Either holds the run's summary, the delivery steps that failed and its report, cut together past 50,000 characters, then a link to its page. `assignee` is a person of that workspace, by name or email; leave it out for none.

```toml
[failure_issues]
tracker = "linear"
team = "ENG"
assignee = "someone@example.com"
```

Tell the user it lets the factory write to their tracker unattended, and that a failed run's report, which may quote private repository content, becomes the issue's description, visible to everyone who can see that team. It is not a minion permission: `task_creation` stays as it is. A run's steps show **Failure filed in Linear**, or **Failure not filed** and why.

## Expected deliveries: a job's `expect_every`

A job can stop producing without failing: no machine can take it, or each run ends `no_op` because what it reads from broke. With `expect_every = "3d"`, Needs you says so once the job has delivered nothing for that long. Only a `completed` run of its own counts as a delivery: not a `no_op`, a reply to a person or a reworked pull request.

Do this when setup runs on a repository that already has jobs, and on its own when the user asks to check their jobs or which ones went silent.

1. Call `factory_status` with this repository. Each job's `deliveries` says how many of its runs delivered in the last 60 days, the last date and the longest time between two; `eligibility` and `last_run` say where it stands. If jobs have no `deliveries`, the factory is older than this: stop and say so.
2. Put each job in one group, from its file and these numbers:
   - **Silent now**: it has a schedule, but no run or no delivery, or its last delivery is much older than its usual rhythm. A job added in the last days is only new: check with `git log -1 --format=%cs -- .nightshift/jobs/<id>.toml`.
   - **Regular**: it has a schedule, delivered at least three times, and always should: a sync, a digest, a report.
   - **Silence is normal**: it takes tickets (`[[hopper]]`), runs after changes or on another job's packages, or looks for problems there may be none of (audits, repairs, security fixes). Leave `expect_every` out.
3. For each silent job, look for why before proposing anything. No run at all: compare its `agent`, `runs_on`, `needs` and `priority` with the machines that run this repository's other jobs. Runs that all end `no_op`: read the last one's report (`run_report`) and check that its source still answers. Say what you found and what you only suspect, and propose the fix; never loosen `needs` or a permission to make a job run.
4. Choose a delay for the regular jobs, and for the silent ones that should deliver: longer than the longest time between two deliveries, by about a third, in whole days, and at least twice `every`, or one day more than the longest wait between two `cron` times. When that longest time was itself an outage (a daily job that delivered nothing for a week, then caught up), leave it out of the count. Too short cries wolf, and people stop reading it.
5. Show the user one row per job: its group, what it delivered, the delay you propose or why it gets none. Put the silent ones first. Ask what to change; if you cannot ask, write the regular ones only and list the rest.
6. Add `expect_every = "<delay>"` beside the job's `every` or `cron`, above its first `[table]`. Change nothing else: the job keeps its version, so it does not run again and its open pull request keeps its packages. Then go through steps 10 and 11. If `validate_jobs` refuses the key, the factory is older than this: stop and say so.
7. Say when it starts: at the first pass after the merge. A job that never delivered is given the whole delay from then; one whose last delivery is already older than its delay shows in Needs you at once. Pausing a job ends the wait, and resuming it starts a new one.

## A job's contract: `[[publishes]]`, `fresh_for`, `max_open`

A job file is a contract: what the job reads, what it may do, what it owes. Each clause here is checked by the factory. What nobody checks stays an instruction, in the procedure. Every clause is optional: propose one only for a problem you can show in this repository, never all of them on every job.

| Clause | What it says | When it is broken |
|---|---|---|
| `expect_every = "3d"` | The job delivers at least this often (**Expected deliveries**) | Needs you says so |
| `[[publishes]]` | What a completed run hands over | The run cannot finish as completed |
| `fresh_for = "3d"`, on a `[[dependencies]]` | How old an input may be | The job waits for the next one |
| `max_open = 2` | How many of its pull requests and proposals may wait at once | It starts nothing new until one is settled |

Find the problems, job by job:

1. **`[[publishes]]`**: two jobs whose procedures both describe the same package in prose ("return the title, the audience and the sources"), or a procedure that fixes a place or a heading its output must have. Read the package's last real outputs (`run_report`, or the files its merged pull requests changed) and write only what every good one already has.
   - `carries`: the package's fields, as names (`carries = ["title", "sources"]`) or with types: `text`, `number`, `boolean`, `list`, `object` or `any`. A field the next job reads from the package's content starts with `content.`. Say what a field means in `about`, where its name does not.
   - Give every field an honest way out: `optional = true` when it can be unknown, or a value such as `"unknown"` in `one_of`. An agent made to fill a field it cannot know invents it.
   - `files`: for a job that writes, patterns inside its `scope`; the pull request must add or change a file for each one. `contains`: exact texts, such as a heading, which each of those files holds, or the report when there is no `files`.
   - Then cut from the procedure what the clause now says: the factory adds it to the minion's instructions, so it is written once.
   - A completed run owes every package listed. A `no_op` run owes none, but may still give one: a rerun that finds the work already done can hand the same package on, so never drop a package from a job that does. Leave out a package only some completed runs give.
2. **`fresh_for`**: a job whose procedure checks the date of what it receives, or whose output is wrong when its input is last week's. It makes nothing run: the job that gives the input keeps its own schedule, so `fresh_for` is longer than that job usually takes to deliver and for its pull request to merge, counted from the end of its run.
3. **`max_open`**: a scheduled job with several pull requests or proposals open at once (`gh api "repos/<owner>/<repo>/pulls?state=open&per_page=100" --jq '.[] | [.created_at, .head.ref] | @tsv'`, its branches start with `nightshift/`). Suggest 1 when each builds on the same files, else 2 or 3. Reworking one, and a run a person asks for, never wait.

Show the user one row per clause: the job, the clause, what you saw that calls for it, and what changes. Ask which to keep; if you cannot ask, write none and list them. Then add them: `max_open` is a top-level key, above the first `[table]`; `fresh_for` goes inside its `[[dependencies]]`; `[[publishes]]` is a table of its own. Say that adding or changing `[[publishes]]`, like any change to what a job does, gives the job a new version: it runs again, its dependents wait for that run, and packages an open pull request still holds are no longer handed on, so merge or close that one first. The other clauses never do. Then go through steps 10 and 11. If `validate_jobs` refuses a key, the factory is older than this: stop and say so. A job that writes and has `[[publishes]]` also needs this repository's `nightshift-factory` skill up to date (`npx skills update`), or it waits and says so.

## Review by reading: `[review] read`

A person says what they want in their own words ("when I review a blog post I want to read the post, not the diff"); you turn it into the job's `[review] read` (see Job format), and they never write a pattern.

1. Find the job: the one whose mission or procedure produces what they named. Several could: ask which, by mission.
2. Read the files its last few merged pull requests changed (`git log --name-only -10` on its scope, or `gh api repos/<owner>/<repo>/pulls/<n>/files --jq '.[].filename'` for a pull request the job opened). Split them into what the person reads to decide (the post, the note) and what the job only keeps up to date (a board, a log, an index).
3. Write the narrowest patterns that match the first group and not the second, from the repository's root: a folder and an extension (`content/blog/*.md`), `**/` only when posts sit in subfolders. A file of the second group in the same folder as the first, which no pattern can leave out, is named in the summary.
4. Show the person, in plain words, which of those recent files would open rendered and which stay in the diff, then add `[review]` with `read = [...]` to the job, after its other top-level keys. No other field changes, and the job keeps its version, so its open pull request keeps its packages.
5. Deliver it as any change to `.nightshift/`: a pull request a person merges. Once merged, the factory's next pass reads it, and pull requests already open get the Read tab too.

## Content types: `content/types.json`

Do this when the user asks to define their content types or set up a content factory, or during setup when the repository holds content a person publishes (blog posts, LinkedIn posts, newsletters). Describe each kind in `content/types.json` at the root: what it is, where its pieces live, where its ideas come from, when it goes out. Tools read it from there (Control Room's Content factory shows one board and one publishing calendar per type), and each piece's state stays in the repository.

```json
{
  "blog": { "name": "Blog", "folder": "content/blog", "ideas": "blog-ideas", "publish": { "days": ["tue", "thu"], "at": "09:00", "keep_ready_weeks": 3 } },
  "linkedin": { "name": "LinkedIn", "folder": "content/linkedin", "ideas": "post-ideas", "manual": true, "publish_via": "buffer", "publish": { "days": ["mon", "wed"], "at": "08:30", "keep_ready_weeks": 2 } }
}
```

- `folder`: where the type's pieces live, one Markdown or MDX file each (`<slug>.md`, or `<slug>/index.mdx` with its images beside it). Keep the folder and the file layout pieces already use: never move published content.
- `ideas`: the id of the job whose proposals are this type's ideas: an audit with proposals allowed, which proposes one piece per proposal (title, angle, why now). Approving one gives it to the writer. When the ideas come from a job of another repository (a brain repository that proposes topics for a site), write `owner/name:job-id`: a `proposal` dependency only comes from a job of the same repository, so that repository runs a job on each approved idea (a brief), and the writer depends on that job's package with `repository = "owner/name"`, once that job lists this repository in its `consumers` (**Job format**).
- `publish`: the days (`mon` to `sun`), the hour, and how many weeks ahead the person wants pieces ready. Ask them; if you cannot, leave `publish` out.
- `manual: true` for a type nobody publishes for them (LinkedIn): it is due at its time, and keeps its links once posted.
- `publish_via` (optional, a `manual` type): who posts its pieces at their time, unless a piece says otherwise: `buffer` (the Content tab's Add to queue sends a LinkedIn or X piece to the person's Buffer) or `manual` (the person posts it by hand). Ask how they post.
- `on_merge: true` for a type whose site shows a piece as soon as its pull request merges, whatever its date (a blog with no scheduled build): its date waits on the pull request, and a person merges it once that time came, from Control Room's Content tab (Publish) or on GitHub. Check how the site builds, or ask: without it, a piece merged early is taken to wait for its `publish_at`. The writer's job must not merge its own pull requests. Leave out `ideas`: its writer picks the topic and writes the piece itself (**One piece per pull request**, below).
- Each piece: a Markdown or MDX file in its type's folder, front matter with `title` (without one, tools show the file's name, or its folder's for `index.mdx`); `publish_at` (ISO 8601 with its offset) once a person queues it, `pinned: true` when a person pins it to that time, and for a `manual` type `links` once posted. Optional: `image`, the post's picture as a path from the repository's root (or a list), which the Content tab shows and copies with the text; `todo` and `visual`, notes for the person, never posted. In a `manual` type, `network`, where it goes (`linkedin`, `x`, `product-hunt`, `hacker-news`, `communities`, `direct-messages`…), which gives its logo, and `publish_via` when it differs from its type's (`buffer` or `manual`); the title is only a title. A `linkedin` or `x` piece whose `publish_via` is `buffer` goes to Buffer when a person adds it to the Content tab's Queue, which keeps the post's id in `buffer`; never write or remove it. A piece with no `network` is read from its title's start (`LinkedIn: …`, `X: …`), as older pieces are. No status field: a piece's stage comes from Git (a plan with no piece beside it, an open pull request, no `publish_at`, one to come or past).

The type's writer job (an `on_merge` type's differs, below) has a `scope` that covers every path a piece needs: its folder, or a folder above it when a piece also needs files elsewhere (its images, a script that renders them), `[review] read` = the pattern of its pieces and their plans (`["<folder>/*.md"]`, or `["<folder>/*/index.mdx", "<folder>/*/_plan.md"]`), and a `[[dependencies]]` on its ideas job's `proposal` package (`job_id = "<ideas>"`, `package = "proposal"`, as in **Job format**; for another repository's ideas, the package of the job that runs on approval there, with its `repository`), so it runs when an idea is approved. Its procedure writes one plan per approved idea in the run's inputs, each its own file (a run can hold several), and not the piece: a piece starts from its plan, which a person approves first. The plan is a very high-level overview the person reads in a few seconds: at most 8 one-line bullet points under its title (its angle, its audience, the key points in their order, its call to action), with no sections, tables, paragraphs, sources or notes; the sources and any open question go in the run's report, which is the pull request's description. It is a Markdown file beside where the piece goes: `<slug>/_plan.md` beside `<slug>/index.mdx`, `_<slug>.plan.md` beside `<slug>.md`. Its name starts with `_`, which sites (Astro, Jekyll) and Control Room's Content tab never publish; check how the site builds, and say so if it would. The person approves or comments on the plan in its pull request's Control Room thread, whose agent then writes the piece from it on the same branch; the plan stays committed beside the piece, and when one of them changes, the other can follow. The procedure never writes `publish_at`, `pinned`, `links`, `buffer` or a status: a person queues each piece. A piece that already has `publish_at` is left as it is. Show the user the file in plain words with the jobs (step 5), and deliver it as any change to `.nightshift/`: a pull request a person merges. When the types already exist, change only what the user asked, keeping the other types and the pieces' folders.

**One piece per pull request (`on_merge` types).** Pieces with different dates cannot be merged separately from one pull request, and Control Room gives a date and Publish only to one that adds a single piece (its plan does not count). So the type has no ideas job, and no idea or plan to approve first: the person judges the piece itself, in its pull request. Its writer job is as above, except:
- No `[[dependencies]]`: it runs on `every = "1d"`, with `max_open = 1`. A run does not see the pieces in open pull requests, so a second one could take the same topic: the next piece is written by the first daily run after a person merged or rejected the last. Set the type's `keep_ready_weeks` to 1, and tell the user this keeps one piece ready at a time, not weeks of them, and that **Run in next pass** ignores the limit.
- Its procedure picks one topic, from the sources the user names, that no piece in the folder covers and `earlier_proposals` does not list as rejected, then writes the plan and the piece from it in the same run. Its summary names the topic, which is how a later run knows a rejected one: tell the user to reject it in Night Shift, since closing the pull request on GitHub records no rejection. With no topic worth a piece, it ends no_op.
- Topics from another repository: its brief job runs on a schedule, one brief per run, with no approval, and the writer depends on that package (with its `repository`) instead of `every`, keeping `max_open = 1`. Several briefs may wait by then: the procedure drops those whose topic is covered or rejected, writes only the latest of the rest and names the others in its report, since a run uses up all it was given.

## Create a routine

Do this when the user asks for a routine, or accepts the offer at the end of setup, on its own, without proposing jobs. Claude Code only: routines are Claude's, and the factory starts Codex's cloud tasks itself.

A routine belongs to the Claude account that creates it. It spends that account's plan, has that account's connectors and shows on Machines under that account.

1. Run `claude auth status` and `git remote get-url origin`. Name the account's email and the repository, say what the account decides, as above, and ask the user to confirm they match. Create nothing without this yes, even in a session that skips permission prompts. If they do not match, or you cannot ask, stop: the user starts a new session on the right account.
2. Call `RemoteTrigger` with action `list`. If a routine on this repository already runs the factory, show it and ask before adding another: two routines of one account on one repository are one machine.
3. Ask how often it runs, offering every day at 23:00 UTC. Work out the connectors from the jobs: always Night Shift; Linear for jobs that create tickets or read a `linear` hopper; Sentry for error-fix jobs. Name them only: with none named, every connector on the account is attached.
4. Run `/schedule` to create it, on this repository, with the prompt `/nightshift-factory`, that schedule and those connectors. If a connector is not connected on this account, or no cloud environment exists, stop and say to add it on claude.ai, then ask again. If the account's GitHub connection cannot reach the repository, say so: the account may be the wrong one.
5. Give the routine's link and its next run. Say to set Expected check-ins in Settings to the same interval, so a stopped routine shows up under Needs you. If a job reads Dependabot alerts, add what step 13 says about its credential.

## Checks: `.nightshift/local.toml`

Do this during setup, and on its own, without connecting the factory or proposing jobs, when the user only asks to add a repository's checks. A computer that takes an issue assigned to Night Shift reads this file from the repository's default branch, and without it the issue fails. Jobs do not use it. If the file exists, keep it and go on.

1. From what step 3 found (on its own: the `Makefile`, manifests and `.github/workflows/`), pick the commands that prove a change works, and the one command that installs dependencies in a fresh checkout, if it needs one.
2. Run them as a computer will, in a new clone in a temporary folder, the install first, each with only `HOME` and `PATH` set: `env -i HOME="$HOME" PATH="$PATH" <command>`. They run without a shell, so write a pipe, `&&` or `cd` as a script or a make target. Remove the clone afterwards.
3. Keep only those that exit 0 there and change no tracked file. A check that fails runs up to two more attempts on every issue and then fails it, and one that changes a tracked file fails delivery. Replace one that needs a variable, database or service with a form that does not, when there is one (a `make test` that needs `TEST_DATABASE_URL`: the test runner itself). Read the output too: a test run that passes by skipping proves less, so count what it skipped.
4. Show the user the commands, what passed and what they leave out, and ask what to change. If you cannot ask, write those that passed. When none passes or the repository has no checks, write nothing: `verify` is required. Say that issues assigned here fail until the repository has one.

```toml
bootstrap = ["npm", "ci"]  # One command, run once in each new worktree.
verify = [["npm", "test"], ["npm", "run", "lint"]]  # One list of words per check. A change is delivered once all pass.
```

## Capabilities: `[[capability]]` in `.nightshift/local.toml`

Do this at the end of setup when the repository has a `.nightshift/local.toml`, and on its own, without connecting the factory or proposing jobs, when the user only asks to declare or update capabilities. Without that file, go through **Checks** above first, and stop if it writes none: `verify` is required there, so a file of capabilities alone is invalid.

It lists what runs on a person's computer really use, so each computer can test it and show it on its card. Nothing here blocks a run.

1. Infer candidates, naming where each came from: `.mcp.json` and `enabledMcpjsonServers` in `.claude/settings.json`; the repository's skills, AGENTS.md and CLAUDE.md, which name the tools they rely on; the MCP tools past runs called, when transcripts exist on this computer; the commands those skills and checks call. These overstate: a server can be configured and never needed, and instructions can name a tool for work the factory does itself, such as moving an issue or sending its screenshots.
2. For each, propose one way to test it: an MCP tool that only reads and needs no arguments, named in full (`mcp__linear-server__GetCurrentUser`; a claude.ai connector is `mcp__claude_ai_Linear__GetCurrentUser`), or a command that succeeds when it is there. Never a tool that changes anything: it runs every day. List the same tool under each name it can have.
3. Ask the user which to keep, and write only those. If you cannot ask, write nothing. When the file already declares some, show only the difference: new candidates, and declared ones nothing points to any more. Remove nothing without asking.
4. Say that every computer running this repository must be updated before this is merged: an older one refuses a `.nightshift/local.toml` with this field, which fails its issues.

```toml
[[capability]]
name = "linear"
tools = ["mcp__linear-server__GetCurrentUser", "mcp__claude_ai_Linear__GetCurrentUser"]  # Any one that answers activates it.

[[capability]]
name = "browser"
command = ["agent-browser", "--version"]  # A list of words, run without a shell. Its output is never reported.
```

Show the diff, and commit on a new branch only if the user agrees.

## Needs: `.nightshift/capabilities.toml` and a job's `needs`

Do this when the user wants a job to run only where something works: a connector signed in as one account, a browser, a database, a site the sandbox must reach (a routine's Network access may refuse it: `getaddrinfo ENOTFOUND <host>`). A job with `needs = ["<name>"]` goes only to a worker whose own test found each of them: a session (a Claude routine, Codex cloud, a pass on a computer) tests them right after check-in, a computer running nightshift-local once a day from `[[capability]]` in its `.nightshift/local.toml`. Others show `waiting for a worker with <name>`. Prefer it to `runs_on`, which only trusts a label someone typed.

Declare each name the jobs need in `.nightshift/capabilities.toml`, with one read-only test: never a tool or command that sends, writes or changes anything, since it runs at every check-in. A tool is named in full, under each name it has (a claude.ai connector is `mcp__claude_ai_<Name>__<tool>`, a Claude Code server `mcp__<server>__<tool>`). `expect` checks whose account answered, not only that one did: `value` must appear as a whole word in what the result holds at `path`, ignoring case (`Name <me@example.com>` holds `me@example.com`). `path` joins by dots the keys and list indexes of the tool's JSON result, then, where that reaches text, the label of a line in it: many tools answer `{"result": "User ID: U0123\n..."}`, whose `result.User ID` is `U0123`. Without `path`, the whole result, or a command's output. Prefer a tool that names the signed-in account (a profile or whoami) to a search: a mail thread, even in Sent, also holds other people's addresses.

```toml
[[capability]]
name = "slack-work"
tools = ["mcp__claude_ai_Slack__slack_read_user_profile", "mcp__Slack__slack_read_user_profile"]
expect = { path = "result.User ID", value = "U0123ABCD" }  # With no user_id, it reads the signed-in user.

[[capability]]
name = "browser"
command = ["npx", "playwright", "--version"]  # A list of words. Exit code 0 activates it.

[[capability]]
name = "source-sites"
command = ["curl", "-sSfL", "--fail-early", "--max-time", "20",
           "-o/dev/null", "https://example.com/changelog", "-o/dev/null", "https://example.org/docs"]
```

- A command holds at most 20 words: write `-o/dev/null` as one word, one before each URL, which fits seven sites. Keep `--fail-early`, or curl exits with the last site's status and an earlier refused one passes; and `-L`, or `-f` passes a redirect without fetching where it leads.
- Run each test once yourself before writing it, and read the real result to set `path`: tools answer in their own shape.
- A job's `needs` must name declared capabilities: `validate_jobs` refuses others. Changing `needs` never makes a job run again.
- A command runs unattended in a routine: add an allow rule for it to `.claude/settings.json`. Codex cloud loads no MCP tool, so the factory starts no Codex cloud task for a job that needs a tool-only capability.
- A computer counts a capability its `local.toml` declares under the same name, activated on each of its logins, never one with `expect`: it does not check identities yet.
- Sessions need the nightshift-factory skill at version 9 or later; an older one shows `update the nightshift-factory skill to run jobs that need capabilities`.

## Connections: a job's `connections`

Do this when a job needs a service behind a remote MCP server (Linear, PostHog, Sentry, Notion…) and its runs may happen where that service is not connected, such as a routine without the connector. A person signs in to the server once in Control Room (Settings › MCP servers), and Night Shift holds the sign-in: a job with `connections = ["linear"]` reaches the claimer's Linear connections that are on for its repository, through Night Shift, whichever routine, Codex cloud task or computer runs it. Prefer it to `needs` on a connector: no routine needs the connector, and the session's connection names the account (`linear-tenjin-tech`).

```toml
connections = ["linear", { provider = "posthog", write = true }]  # read tools only, unless write = true
```

- A provider is the catalogue's key (`linear`, `posthog`, `sentry`, `notion`…), or for a server added by its URL, its host without `mcp.` (`mcp.acme.dev`: `acme-dev`).
- Without `write = true`, the run gets the server's read tools (`readOnlyHint`) alone. With it, its other tools too, each as its owner's permission says: Allow, Ask (the call waits up to 10 minutes for the owner's Allow, in Control Room or on the run's page) or Off. A job that files tickets needs `write = true`, and its owner may set that tool to Allow in Settings › MCP servers so the run never waits.
- The runs use the connections of whoever claimed them, signed in with GitHub: a session connected with the access key gets none, so such a job waits for a signed-in session. It also waits until that person has a connection of each provider it lists, on for its repository and needing no new sign-in, and tells the session that asked for work which one is missing. Sessions need the nightshift-factory skill at version 12 or later.
- The procedure names the service's tools as the server does (`CreateIssue`), never a connector's full name: the factory session calls them for the minion. Changing `connections` never makes a job run again.

## Job format: `.nightshift/jobs/<id>.toml`

Only these fields are accepted; anything else fails validation.

```toml
id = "inbox-triage"                       # letters, digits, - and _; unique in this repository
owner_role = "notes-gardener"             # who does this kind of work; reuse a role for similar jobs
mission = "Find notes in the inbox that need a home, with evidence."
procedure = "procedures/inbox-triage.md"  # relative to .nightshift/
scope = "Inbox"                           # a directory, relative to the repository root; . for the whole repository
output = ["triage_report", "optional_finite_task_proposal"]
lease_minutes = 30
# model = "high"                          # optional: the minion's model; low (Haiku, luna), medium (default:
                                          # Sonnet, terra), high (Opus, sol), xhigh (Fable, astra)
# model = { codex = "gpt-6.1-sol" }       # or per agent, a level or an exact model; others get medium
# effort = "high"                         # optional: how hard it thinks; low, medium (default), high, xhigh
# priority = "if_budget"                  # optional: mandatory (default) runs whatever the provider allowance;
                                          # if_budget needs each window on pace to keep 10% at its reset
                                          # (or usage unknown); optional needs 25%; both less as the reset nears
                                          # leftover only spends what a reset would waste: from 20:00 UTC before the longest
                                          # window resets, keeping what the account usually spends until then; handed out last

[permissions]                             # these exact values; jobs are read-only
source_access = "read_only"
external_writes = "forbidden"
# task_creation = "human_approval_required"  # optional: forbid the tracker issue the procedure asks for; only a proposal
# network = "forbidden"                   # optional: network only for the repository's bootstrap and checks
# proposals = "forbidden"                 # optional: no proposals; follow-ups become tracker issues
# flags = "allowed"                       # optional: may flag things for a person to look into (Flags below)
```

A job that changes the repository edits only inside `scope`, delivered as a pull request, and can watch other paths:

```toml
id = "docs-refresh"
owner_role = "docs-writer"
mission = "Keep docs/ accurate to the code in src/."
procedure = "procedures/docs-refresh.md"
scope = "docs"                            # the only directory it may edit
every = "7d"                              # weekly, whether or not anything changed; omit to run on changes
# cron = "0 9 * * MON"                    # advanced, instead of every: Mondays 09:00 UTC
# expect_every = "21d"                    # Needs you says so once it delivered nothing for this long; omit when silence is normal
# max_open = 2                            # starts nothing new while this many of its pull requests and proposals wait
# shift = "night"                         # only run between 22:00 and 06:00 UTC, whatever makes it due
# agent = "codex"                         # only Codex workers run it ("claude": only Claude Code; "any": both)
# agent = ["codex", "claude"]             # Codex while it can; Claude when Codex is out of allowance or not checking in
# runs_on = "brain-a-reader"              # only routines whose NIGHTSHIFT_LABELS include this label, or the computer of that name, run it
# needs = ["browser"]                     # only workers whose own test found these .nightshift/capabilities.toml capabilities run it
# connections = ["linear"]                # MCP servers its claimer signed in to on Night Shift; { provider = "linear", write = true } for changes
# secrets = ["BILLING_KEY"]               # on a computer: variables its session gets from that job's own Keychain entry
# allow = ["Bash(bq query:*)"]            # on a computer: permission rules for its session alone
watch = ["src"]                           # without every: also run again when these change
output = ["docs_change"]
# [[hopper]]                              # run on tickets: one per run, by Linear priority then oldest, whatever their tracker
# tracker = "nightshift"                  # the proposals people approve on the Floor
# [[hopper]]
# tracker = "linear"                      # the Linear tickets a person labels
# team = "ENG"                            # the team's key, as in ENG-123
# label = "nightshift"
# [review]                                # optional: how a person reviews its pull requests
# read = ["docs/*.md"]                    # the files they read to decide, opened rendered before the diff
# [[publishes]]                           # optional: what a completed run owes, checked by the factory (A job's contract)
# package = "docs_change"                 # one of output
# carries = { summary = "text", pages = { type = "list", optional = true, about = "The pages rewritten" } }
# files = ["docs/**/*.md"]                # the pull request adds or changes a file here
# contains = ["## See also"]              # and each of those files holds this text

[permissions]
source_access = "write_in_scope"
external_writes = "pull_request"          # required with write_in_scope, and only allowed with it
# merge = "auto"                          # optional: the factory merges the pull request once GitHub reports it clean
# merge = "by_ticket"                     # or: the Linear ticket's Automerge label decides, ticket by ticket
```

`[review]` `read` lists glob patterns, from the repository's root (`*` within a folder, `**` across folders, `?` one character), of the files a person reads to judge the job's work, such as the post a blog job writes: `read = ["content/blog/*.md"]`. Control Room opens the changed Markdown files they match rendered, in a Read tab, as soon as the person opens the run's pull request, with what the pull request added to a file it edited marked; the other changed files stay in the diff. Name the deliverable, not the job's `scope`: a job that also updates a board or a log keeps those out of Read. It is not part of the job's version, and it applies to pull requests already open.

`merge = "by_ticket"` needs a `[[hopper]]` with `tracker = "linear"`, and lets a person choose per ticket. The factory creates a single-select `Automerge` label group in the connected Linear workspace, and the label decides: `Never`, a person merges; `Low`, it merges when the worker rates the change low risk; `Medium`, low or medium; `Always`, whatever the worker says. No label means a person merges. The label counts only if someone who may assign work (Settings, Assigned issues) set it after the ticket's first 3 minutes: Linear records no one before that. Everything below about `merge = "auto"` applies too: the same checks, at every level, and it takes effect once it is on the default branch.

`merge = "auto"` suits low-risk writers whose dependents should not wait for a person, for example a mirror that only touches its own folder. When the run finishes, the factory merges the pull request as the GitHub user the session is signed in as (the Night Shift connector), and only when GitHub reports it clean: it waits up to 10 minutes for the checks, and one whose checks fail or still run after that, or that waits on a review, stays open for a person. It takes effect once `merge = "auto"` is on the default branch on GitHub: running a branch's jobs before merging them never merges on its own. A session on the factory's shared access key merges as no one (an API key from Settings merges as its user), so the factory logs `pr_auto_merge_refused` and leaves the pull request open. It is only allowed for jobs that write. With `scope = "."` it still never merges changes to agent instructions: the factory's own files are outside every scope, and a pull request that touches agent instructions (any `AGENTS*.md` or `CLAUDE*.md`, the files they import, or what a symlink in those folders points to) waits for a person. Otherwise leave it out: a person merges the pull request.

`model` decides the minion's model: the factory session starts it on the newest of that family, whatever the session's own model: `low` Haiku or Codex luna, `medium` (the default) Sonnet or terra, `high` Opus or sol, `xhigh` Fable or astra. To pin a model, set it per agent: `model = { claude = "high", codex = "gpt-6.1-sol" }`, each a level or an exact model id; an agent it leaves out gets `medium`. Claude Code only picks a family, so a Claude id runs on the newest of its family. `model` never decides which agents run the job: `agent` does. `effort` decides how hard it thinks (its reasoning effort): `low`, `medium` (the default), `high` or `xhigh`. Suggest `low` for both on mechanical jobs (a mirror, a format check), and `high` for jobs that judge code or write it. Changing them never makes a job run again.

`agent` decides which workers may claim the job; leave it out and the job takes `agent` from `.nightshift/defaults.toml` (one line, `agent = "codex"`), or `"any"` without that file. Set it only when the user asks for it, for example to spend one provider's allowance. A list (`["codex", "claude"]`) is an order of preference: a later agent takes the job only while the earlier one cannot, because it has not checked in this repository within twice its Expected check-ins (a day without them) or its last usage reading leaves no room for the job's priority. A job with `runs_on` never waits: check-ins carry no labels. Changing it never makes a job run again. A job whose scope is the whole repository still runs again, as after any commit to it.

`[[hopper]]` lists where the job's tickets come from, one entry per source, and hands each run the first ticket of any that no run took, by Linear priority (none last, like every Night Shift ticket) then oldest, a Linear ticket only once its sub-issues and blockers are finished: the run finds it as `ticket` in its inputs, with its `tracker`, `identifier`, `title` and `url`, and a Linear ticket's `branch`. Use it for work a person decides, instead of a procedure that lists a tracker on a timer: leave out `every`, and the job runs only when a ticket waits. A run that fails hands its ticket back; a no_op run declines it for good; a completed one keeps it, and the Floor's Issues page shows its pull request's state: Needs you while it waits, Done once merged, or Closed if closed unmerged.
- `tracker = "nightshift"`: Night Shift's own tickets, the proposals a person approved on the Floor, of every job of the repository that no other job takes them from (as `job_id = "*"` below). A ticket also carries the proposal's `evidence` and `acceptance_criteria`. Its identifier is the repository's `ticket_prefix` (`.nightshift/defaults.toml`) and its number: `RB-12`. One job per repository may have it. Night Shift follows each ticket itself: the procedure moves or comments nothing.
- `tracker = "linear"`: the Linear tickets of `team` that carry `label` (in `states`, `["Todo", "Backlog"]` unless set). Night Shift reads them from the Linear workspace connected to the repository in Settings, Assigned issues, creates the label in `team` if neither the team nor the workspace has it, and takes only those created by the people ticked there as allowed to assign issues. The procedure still moves and comments the ticket, moves it back to its earlier status when a run cannot finish (the hopper offers it again only in `states`), and ends no_op to decline one for good. List several to take several teams or labels.

`runs_on` names a label: only sessions whose `NIGHTSHIFT_LABELS` (comma-separated, set in the routine's environment) include it claim the job; others show `waiting for a worker labelled <label>`. Jobs without it run on any session. Set it only when the user asks to route a job to one routine. When a job needs access some routines lack (a site their network refuses, a connector), use `needs` instead of a routine label (**Needs** above; a computer still needs its `runs_on`, below): a session's own test proves it, where a label only trusts whoever typed it. It routes work, it is not a permission: anyone who can push the job can add the label, so tell the user never to give a labelled routine access that the repository's other writers should not have. Changing it never makes a job run again.

A computer running nightshift-local also takes a job whose `runs_on` is its name, a label set with `nightshift-local jobs --label <label>`, or `computer` (any computer), when a route in Settings, Assigned issues binds it to the repository. Suggest it when a job needs what only a prepared machine has: local credentials, a bootstrapped checkout, a browser session. It never takes a job without `runs_on`, runs a job only once it is merged into the default branch (its `secrets` and `allow` are read there), and runs read-only jobs on Claude Code for now. So a job meant for a computer needs an `agent` that includes `claude` (`"claude"`, `"any"`, or a list with it): set it on the job when the `agent` in `.nightshift/defaults.toml` leaves Claude out (`agent = "codex"`), or no computer takes it. On a computer, `secrets` names the environment variables the job's session gets, each set once on that computer with `nightshift-local job-secret <owner/repo> <job> <NAME>` (the value on stdin, never on the command line), and no other job sees them; `allow` lists the Claude Code permission rules only that job's session may use, beside the committed `.claude/settings.json`. A checkout a person prepared for the jobs (an env file, a virtualenv) is named with `nightshift-local jobs --checkout <owner/repo> <path>`, and `job_bootstrap` in `.nightshift/local.toml` refreshes it before each run. Routines ignore `secrets` and `allow`: their environment holds what their cloud environment sets.

### Script jobs: `run`

A job whose work is a command sets `run` instead of `procedure`. The factory session runs it, with no minion, and the rest of the job stays the same: when it runs, its dependencies, its scope, its pull request, its place on the Floor.

```toml
id = "price-refresh"
owner_role = "data-keeper"                # its station on the Floor; it needs no minion
mission = "Refresh the price list from the supplier's API."
run = ["python3", "scripts/refresh_prices.py"]  # a list of words, run from the repository root without a shell
scope = "data/prices"
every = "1d"
output = ["price_report"]
lease_minutes = 30                        # the script is stopped a few minutes before

[permissions]
source_access = "write_in_scope"          # or read_only, for a script that changes no file
external_writes = "pull_request"
```

- **Outcome:** exit code 0 is a success, anything else a failed run, with the end of its output in the report. A write job's changed files become a pull request; with none, the run ends no_op.
- **Report:** what it prints on stdout, shown as is, and its last line is the summary, which is also the pull request's title: end with a line that sums the run up ("Imported 12 notes"). To choose them (a `report` there is Markdown), or to give packages, it writes a JSON object to the file `$NIGHTSHIFT_RESULT` names, with any of `summary`, `report`, `packages` (a list of `name` from `output`, `data`, and optional `content`) and `outcome` (`"no_op"` when there was nothing to do).
- **Inputs:** with `[[dependencies]]`, `$NIGHTSHIFT_INPUTS` names a JSON file listing them: each one's `job_id`, `name` and `packages`, with their `data` and `content`.
- **What it can reach:** the variables and network of the session that runs it. `network` and `task_creation` restrict a minion, not a script, which does what its code says: review it as code. The values of variables named like a secret (`TOKEN`, `KEY`, `PASSWORD`...) are masked in the report and summary, never in packages.
- **When the script changes:** a job without `every` or `cron` runs again when its `scope` changes; add the script to `watch` to count it too.
- **Not for a script job:** `[[hopper]]` tickets and instructions for one run, which need someone to read them. A person who asks for changes on its pull request gets a minion, on the job's `model`; one who wants the next runs to differ changes the script.
- It runs in a routine or a session you start, not yet on a computer through nightshift-local. Sessions need the nightshift-factory skill at version 10 or later; an older one shows `update the nightshift-factory skill to run script jobs`.

Run the command once yourself before writing the job, from a clean checkout, and check `git status` after it: a file it leaves outside `scope` fails every run.

A job that needs another job's result declares it; the factory rejects cycles and unknown outputs:

```toml
[[dependencies]]
job_id = "inbox-triage"
package = "triage_report"
```

The dependent runs when the upstream publishes new packages, so a job with dependencies and no `every` or `cron` runs only when there is something new to handle. A read-only upstream's packages, and those of a run that changed nothing (`no_op`), are available as soon as it finishes. A `write_in_scope` upstream that opens a pull request publishes its packages only once that pull request is merged: until then the dependent waits (`waiting for package: <job>/<package> (PR #N awaiting merge)`), and once it is merged, the dependent runs only from a factory session whose checkout contains the merge commit, so it always sees the merged edits. If the pull request is closed without merging, its packages are discarded and the dependent does not run (`PR #N of run <run_id> closed without merging`) until the upstream produces again.

`job_id` names a job of this repository. A dependency may name a job of another repository with `repository`, once that job lists this repository in its `consumers`:

```toml
# downstream job (acme/company-brain)
[[dependencies]]
job_id = "granola-export"
package = "digest"
repository = "acme/mind"                  # owner/repo of the upstream job
```

```toml
# upstream job (acme/mind), top level, before any [[...]] table
consumers = ["acme/company-brain"]        # repositories whose jobs may depend on its outputs
```

The dependent's session gets each package's `data` and `content` with its assignment, never the upstream repository's files, runs or reports, so the upstream's procedure decides what crosses: have its minion return the shared material as the package's `content` (only the claim that consumes it receives it, and the factory clears it once every dependent has), and keep `data` to light metadata such as paths and counts, which the Floor shows. When a script must decide what crosses, make the upstream a script job (below): its packages reach the factory as the script wrote them, whatever their size up to 10 MB a run. Until the upstream exists and lists this repository, the dependent waits (`no job of this factory shares this package with this repository`), the same answer whether the job is missing or does not share. `proposal` packages only come from a job of this repository: leave out `repository`. Changing `consumers` never makes a job run again.

Every job also has a `proposal` package, without listing it in `output`: the proposals of its runs that a person approved on the Floor. A job that depends on it implements them, usually a `write_in_scope` job whose procedure says to make the change the proposal describes and meet its acceptance criteria:

```toml
[[dependencies]]
job_id = "backend-audit"
package = "proposal"
```

To have one job apply every job's proposals, without listing each, give it a `[[hopper]]` of tracker `nightshift` (above): it takes those of every job in the repository that no other job takes, jobs added later included, except its own and those of jobs downstream of it, one ticket per run. One job per repository may have it. The older `job_id = "*"` dependency still works, handing each run every approval at once; write the hopper instead.

Each approval reaches one dependent's next successful run, once: the first job to take it, even when two depend on the same job's proposals or the one that took it is later removed, whatever happens to the upstream since; proposals still awaiting a decision hold it (`waiting for package: backend-audit/proposal (1 awaiting approval)`). A dependent that also runs on a schedule (`every` or `cron`) or on other packages is never held by proposals: it runs as those say, and each run takes the approvals there are, so a backlog job (labelled tracker tickets every 30 minutes, say) can also implement the proposals approved on the Floor; its procedure then says to do an approved proposal first. Without such a job, approving only records the decision.

### Flags: `flags = "allowed"`

A flag is something a run hands a person to look into, when it is neither a change to the repository (a proposal, which a job implements as a pull request) nor a ticket for a team: a figure that moved for no reason the run can tell, a client gone quiet, tracking that looks broken. Off by default. With `flags = "allowed"` in `[permissions]`, the procedure says when to flag, in place of "file a Linear ticket": "Flag it for a person, keyed `traffic-jump-<YYYY-MM>`: what moved, by how much, from when, what you checked and ruled out, and your sources." It needs no write access, network or tracker, so a read-only job keeps them as they are.

Control Room lists each open flag in Needs attention, for the people who can read the repository: **Start thread** opens a thread on their Mac, in that repository, with the flag's context as its task, and **Dismiss** sets it aside; either closes it for everyone, and needs push access. One flag per job and key: a later run raising an open key updates it, and a key someone dealt with is never raised again, so the key names the occurrence (a month, a client), not the kind of problem. A run raises at most 10. A job with flags allowed waits for nightshift-factory skill version 13, since an older one would drop them.

## Procedure format: `.nightshift/procedures/<name>.md`

Write it for a worker who has never seen the repository. Keep these rules, which every Night Shift procedure follows:

```markdown
You are the **notes-gardener**. This is a read-only audit of the `scope` directory given in your assignment.

## Rules

- Do not modify, create or delete anything. Do not create issues, pull requests, commits or any external write. A fix is a proposal awaiting human approval. <A job that files suggestions (`proposals = "forbidden"`): "Do not modify, create or delete any file, and create no pull request or commit. Your one external write is the tracker issue of the last step."> <A job that flags (`flags = "allowed"`): "What needs a person to look into, rather than a change, you flag for them as the last step says; you file no ticket for it.">
- Every claim needs a `file:line` reference you actually read. No reference, no claim.

## Steps

1. Read the files in `scope`. <what to look for, concretely>
2. Pick the findings worth a human's time. Prefer clear evidence over impressive claims.
3. Write the report with `## Finding`, `## Evidence`, `## Proposed finite task` (title, 2-4 testable acceptance criteria, marked **Proposal, awaiting approval**; its title and first sentence in plain words, with no code, since a person decides from them) and `## Review`, where you re-read each reference and confirm or downgrade the claim.
<A job that files suggestions, before the outcome: "When the review passed, file the proposed task as one tracker issue in <team>, with the labels the repository requires on every ticket, if it names any, but never `<label>`: a person decides to do it by adding that one, so never add it.", `<label>` being the label of the `linear` hopper that reads <team> (with no such hopper, leave out "but never" and what follows), and `completed` then needs the issue filed.>
<A job that flags, before the outcome: "For each <what needs a person>, return a flag keyed `<key with what makes it new>`: its title, what you saw, and as its context everything a person's agent needs to start without this run: the figures and their source, what you checked and ruled out, and links to each source. Say each flag in the report too.">
4. Outcome: `completed` when the report is written and the review passed; `no_op` when nothing needs review (say what you checked); `failed` when you could not finish (say why).
```

A procedure for a job that writes replaces the audit rules and steps with:

```markdown
You are the **docs-writer**. You may edit files inside the `scope` directory given in your assignment, and nowhere else.

## Rules

- Edit only inside `scope`. Read anything you need elsewhere, but never edit it. Never run git, commit, push or create issues; the factory session delivers your edits as a pull request.
- Every change needs a reason you can cite with `file:line` from the source of truth (for docs, the code). No reference, no change.
- Keep changes minimal and in the existing style.

## Steps

1. Read `scope` and the paths it describes. <what must stay true, concretely>
2. Fix what is wrong or missing, inside `scope` only.
3. Write the report with `## Changes` (each file changed, with the `file:line` that justifies it) and `## Review`, where you re-read each change against its reference.
4. Outcome: `completed` when you changed files and the review passed; `no_op` when nothing needed changing (say what you checked); `failed` when you could not finish (say why).
```

A procedure may rely on what the factory allows every minion: reading and searching the whole repository, running the commands it names from the directory it names (a bootstrap from the repository root, checks from a package directory) even outside `scope`, the network, and the external writes it asks for, such as the tracker issue, an API call or a message. Restrict any of these per job, as in "Restricting a minion" below. Those commands may change nothing outside `scope` except caches and dependency or build directories the repository already ignores, and edits stay inside `scope`. Write each command on its own, without `&&`, `;`, `|` or `$(...)`, since the minion runs one command per call. A procedure cannot have the minion push, merge, open or comment on a pull request, install packages beyond the repository's bootstrap, change env files, or run git beyond `git status --short`.

## Restricting a minion

Everything above is allowed by default. When the user wants a limit (step 5), use the narrowest lever that holds:

| To keep the minion from | Use |
|---|---|
| editing files | `source_access = "read_only"` (with `external_writes = "forbidden"`); the factory session checks a reader edited nothing, and a writer only inside `scope` |
| having its pull request merged without a person (the minion and the session never merge; the factory does with `merge = "auto"` or `"by_ticket"`) | leave out `merge` (the default is `manual`) |
| creating the tracker issue | `task_creation = "human_approval_required"`: it returns the issue as a proposal |
| returning proposals, so its pull request is the only thing to review | `proposals = "forbidden"`, with `task_creation` and `network` allowed: its follow-ups become tracker issues |
| any network beyond the repository's bootstrap and checks | `network = "forbidden"`; the tracker issue then becomes a proposal too |
| one action in particular (posting to Slack, a write API, a command, a folder it should not read) | a rule in the job's procedure, such as "Do not post messages; report them instead." |
| running commands, fetching web pages or calling an MCP tool, for every job of a role | Claude Code: leave `Bash`, `WebFetch`/`WebSearch` or that MCP tool out of the minion's `tools`. With `Bash` kept, the minion can still reach the network through commands (`curl`), so only leaving out `Bash` keeps a role off the network |

None of these stops the factory itself filing a failed run in the tracker: only `[failure_issues]` (above) turns that on, for the whole repository.

A minion asks no questions by default: it decides each open point itself and makes the change it decided, or returns it as a proposal or tracker issue as its permissions allow. To let a job leave questions for a person, say so in its procedure, such as "List under `## Needs a person` what a person must settle before merging." The Floor shows that section above the pull request's actions.

`[permissions]` and procedure rules are instructions the minion follows. Claude Code enforces a minion's `tools`, so use them when a limit must hold even if the minion misreads; Codex holds its minion to none of them, only to the factory session's sandbox, so set `agent = "claude"` on such a job. Keep jobs with different limits in different roles, since a role's minion has one set of tools.

## Minion formats

`.claude/agents/<role>.md`, for Claude Code and Codex alike (Codex reads its body as the minion's instructions):

```markdown
---
name: notes-gardener
description: Night Shift minion for the notes-gardener station. Runs one assigned read-only Night Shift job and returns its report. Use when the factory hands out a notes-gardener assignment.
tools: Read, Grep, Glob
---

You are the notes-gardener minion of the Night Shift floor. You receive one assignment: a task, a scope_path relative to the repository root, permissions and instructions. Follow the instructions exactly. You only read: never edit, create or delete files, and make no external write your instructions do not ask for, and never push, merge, open or comment on a pull request. Return the report Markdown, an outcome (completed, no_op or failed), a one-line factual summary and, only for completed, an optional proposal with title, evidence and acceptance_criteria.
```

For a role whose jobs write, the minion may also edit: `tools: Read, Grep, Glob, Edit, Write`. When the role's procedures run commands, add `Bash` to its tools. Its instructions say it may edit files only inside scope_path, never runs git beyond `git status --short`, and lists each change with its justifying `file:line` in the report.

When a role's procedures call MCP tools, list each one in the Claude Code `tools` under every name a session may give it, since the name depends on how the session reaches the server: `mcp__claude_ai_<connector>__<tool>` through a claude.ai connector (its name with spaces as underscores, as in `mcp__claude_ai_Claap__get_recording`), and `mcp__<server>__<tool>` through `.mcp.json` or `claude mcp add` (`mcp__Claap__get_recording`). A name the session does not have is dropped without an error, so a minion listing only the other name starts without the tool and fails its job. `mcp__<server>__*` gives a role a whole server, again once per name. Claude Desktop's local sessions name a claude.ai connector by its connection id instead (`mcp__<uuid>__<tool>`), which no committed file can list for every user: there, a role gets that service only through a `.mcp.json` server, or with no `tools` line, which gives the minion every tool of the session.

Never add a model to a minion file: the factory starts the minion on its job's `model`, whatever the file says. When the user asks for a model, set the job's `model` (per agent for an exact model id).
