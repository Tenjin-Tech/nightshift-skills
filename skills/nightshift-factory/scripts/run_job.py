#!/usr/bin/env python3
"""Run a Night Shift script job: python3 run_job.py <job_id> <run_id> <lease_token>, from the repository root.
The lease token stays in argv: an agent's shell holds the whole command text in its own argv, so stdin or a variable would hide nothing.

The factory session calls it for an assignment with `run`. It runs the command the job's committed .nightshift/ file
names, and only that one, then sends the script's report and packages straight to the factory, so no model copies them.
It prints one JSON line for the session: outcome, summary, uploaded, and url (the run's page) or error.

It runs nothing in a checkout with an uncommitted change or a new file: what runs is what people reviewed. Its script ends with it.

The script gets two paths in its environment. NIGHTSHIFT_INPUTS: a JSON file, the packages the job depends on.
NIGHTSHIFT_RESULT: where it may write a JSON object with any of summary, report (Markdown), packages (a list of name,
data, content) and outcome ("no_op": nothing to do). Without a report, what it printed is the report, shown as is, and its last line the summary."""
import codecs
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

try:
    import tomllib
except ImportError:
    sys.exit("run_job.py needs Python 3.11 or later")

MAX_REPORT = 800_000
MAX_OUTPUT = 4000
MAX_SUMMARY = 200  # It is also the pull request's title, after the job's id: GitHub takes 256 characters.
SECRET_NAME = re.compile(r"TOKEN|SECRET|KEY|PASSWORD|PASSWD|CREDENTIAL", re.I)
MIN_SECRET = 5  # Shorter, and masking says nothing: "true" or "1" would vanish from every line.
TRIES = 3


class Stopped(Exception):
    """The script cannot run, or its result cannot be sent."""


class Refused(Stopped):
    """The factory answered, and said no."""


class Tail:
    """The end of a stream, however much a script prints: its last `most` characters and some more, so a secret the cut
    went through is gone once the text is masked, then cut to `most`."""

    def __init__(self, most: int) -> None:
        self.most, self.parts, self.size = most + 10_000, [""], 0

    def add(self, text: str) -> None:
        self.parts.append(text)
        self.size += len(text)
        if self.size > 2 * self.most:
            self.parts = [str(self)[-self.most:]]
            self.size = self.most

    def __str__(self) -> str:
        return "".join(self.parts)


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if done.returncode:
        raise Stopped(f"git {args[0]} failed: {done.stderr.strip()[:300]}")
    return done.stdout


def changes() -> list[str]:
    return [line[3:] for line in git("status", "--porcelain", "-uall").splitlines()]


def committed_command(job_id: str, head: str) -> list[str]:
    """The job's run as HEAD holds it, never the working tree: an earlier job's edit, or a caller, names no command."""
    for path in git("ls-tree", "--name-only", "-z", head, "--", ".nightshift/jobs/").split("\0"):
        if not path.endswith(".toml"):
            continue
        try:
            job = tomllib.loads(git("show", f"{head}:{path}"))
        except tomllib.TOMLDecodeError:
            continue
        if job.get("id") == job_id:
            command = job.get("run")
            if not isinstance(command, list) or not command or not all(isinstance(word, str) for word in command):
                raise Stopped(f"{path} has no run: it is not a script job")
            return command
    raise Stopped(f"no job {job_id} in .nightshift/jobs/ at this commit")


def call(method: str, run_id: str, what: str, lease: str, body: Any = None) -> dict[str, Any]:
    """curl, not urllib: a cloud sandbox sets curl up for its proxy. The token goes on stdin, so no process list shows it."""
    url = f"{os.environ.get('NIGHTSHIFT_URL', 'https://nightshiftfactory.com').rstrip('/')}/api/script-runs/{run_id}/{what}"
    with tempfile.NamedTemporaryFile(suffix=".json") as data:
        data.write(json.dumps(body if body is not None else {}).encode())
        data.flush()
        for left in reversed(range(TRIES)):
            done = subprocess.run(
                ["curl", "-sS", "-m", "120", "-w", "\n%{http_code}", "-X", method, "-H", "Content-Type: application/json",
                 "--data-binary", f"@{data.name}", "--config", "-", url],
                input=f'header = "X-Nightshift-Lease: {lease}"\n', capture_output=True, text=True, check=False)
            answer, _, status = done.stdout.rpartition("\n")
            if done.returncode == 0 and status.startswith("2"):
                return json.loads(answer)
            if done.returncode == 0 and status.startswith("4"):
                try:
                    detail = json.loads(answer)["detail"]
                except (ValueError, KeyError, TypeError):  # Not the factory's answer: a proxy on the way said no.
                    raise Stopped(f"could not reach the factory at {url}: HTTP {status}: {' '.join(answer.split())[:300]}") from None
                raise Refused(f"the factory refused it (HTTP {status}): {detail if isinstance(detail, str) else json.dumps(detail)[:1000]}")
            if left:
                time.sleep(2)
    # The URL and curl's error on one line: the factory finds the refused host there (factory.blocked_hosts).
    raise Stopped(f"could not reach the factory at {url}: {done.stderr.strip()[:500] or f'HTTP {status}'}")


def run_script(command: list[str], env: dict[str, str], seconds: float) -> tuple[int | None, str, str, str]:
    """Its exit code (None: stopped at the time limit), its stdout, its stderr, and both as they came."""
    printed, errors, both = Tail(MAX_REPORT), Tail(MAX_OUTPUT), Tail(MAX_OUTPUT)
    try:
        script = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  start_new_session=True)
    except OSError as error:
        raise Stopped(f"{shlex.join(command)} could not start: {error}") from error

    def read(stream: Any, kept: Tail) -> None:
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        while data := os.read(stream.fileno(), 65536):
            text = decoder.decode(data)
            both.add(text)
            kept.add(text)

    readers = [threading.Thread(target=read, args=pair, daemon=True) for pair in ((script.stdout, printed), (script.stderr, errors))]
    code: "int | None" = None
    try:
        for reader in readers:
            reader.start()
        code = script.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        pass
    finally:  # Its children too, also when it ended and left some running: nothing may edit the checkout after this.
        try:
            os.killpg(script.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        script.wait()
    for reader in readers:
        reader.join(timeout=5)
    return code, str(printed), str(errors), str(both)


def url_password(value: str) -> set[str]:
    """The password of a connection string, whatever its variable's name: postgres://user:password@host, its
    ?password= parameter, or libpq's host=... password=... form."""
    try:
        passwords = {urlsplit(value).password}
    except ValueError:
        passwords = set()
    for quoted, bare in re.findall(r"(?:^|[?&\s])password\s*=\s*(?:'((?:[^'\\]|\\.)*)'|([^&\s']+))", value):
        passwords |= {quoted, re.sub(r"\\(.)", r"\1", quoted), bare}  # libpq quotes 'a b' and escapes \' inside.
    return {form for password in passwords if password for form in (password, unquote(password))}


def masked(text: str) -> str:
    """Without the values of this environment's secrets: a report is read by everyone who can read the repository.
    Without NUL characters either, which the factory cannot store."""
    values = {value for name, value in os.environ.items() if SECRET_NAME.search(name)}
    values = {value for value in values | {part for value in os.environ.values() for part in url_password(value)} if len(value) >= MIN_SECRET}
    escaped = {json.dumps(value, ensure_ascii=ascii)[1:-1] for value in values for ascii in (True, False)}  # As a script printing JSON writes it.
    for value in sorted(values | escaped, key=len, reverse=True):
        text = text.replace(value, "[redacted]")
    return text.replace("\0", "")


def last_line(text: str) -> str:
    return next((line.strip() for line in reversed(text.splitlines()) if line.strip()), "")


def fenced(text: str) -> str:
    fence = "`" * max(3, 1 + max((len(run) for run in re.findall("`+", text)), default=0))
    return f"{fence}\n{text.strip()}\n{fence}"


def failed(summary: str, output: str, code: "int | None") -> dict[str, Any]:
    """A failed run's result: why, and the end of what the script printed."""
    tail = masked(output)[-MAX_OUTPUT:]
    summary = masked(summary)[:1500]
    return {"outcome": "failed", "exit_code": code, "summary": summary, "output": tail,
            "report": f"{summary}\n\n{fenced(tail) if tail.strip() else 'It printed nothing.'}"}


def result_of(command: list[str], code: "int | None", printed: str, errors: str, both: str, path: Path, seconds: float) -> dict[str, Any]:
    name = shlex.join(command)
    if code is None:
        return failed(f"{name} was still running after {seconds / 60:.0f} minutes, the time its lease_minutes leaves it, and was stopped.", both, None)
    if code:
        return failed(f"{name} exited {code}: {last_line(masked(errors)[-MAX_OUTPUT:]) or last_line(masked(printed)[-MAX_OUTPUT:]) or 'it printed nothing'}", both, code)
    try:
        given = json.loads(path.read_text()) if path.exists() and path.stat().st_size else {}
    except (OSError, ValueError) as error:
        return failed(f"{name} wrote a result that is not JSON: {error}", both, code)
    known = {"summary", "report", "packages", "outcome"}
    if not isinstance(given, dict) or set(given) - known:
        return failed(f"{name} wrote a result that is not an object with only {', '.join(sorted(known))}.", both, code)
    if not all(isinstance(given.get(key, ""), str) for key in ("summary", "report", "outcome")):
        return failed(f"{name} wrote a result whose summary, report or outcome is not text.", both, code)
    if given.get("outcome", "completed") not in ("completed", "no_op"):
        return failed(f"{name} wrote the outcome {given['outcome']!r}: it is completed or no_op, and a script fails by its exit code.", both, code)
    report = masked(given.get("report") or printed).strip()
    cut = f"The report was cut: its last {MAX_REPORT:,} characters.\n\n" if len(report) > MAX_REPORT else ""
    report = report[-MAX_REPORT:]
    if not given.get("report"):  # What it printed is no Markdown: rendered, its lines would run together.
        report = fenced(report) if report else f"`{name}` ran and printed nothing."
    report = cut + report
    summary = (masked(given.get("summary", "")) or last_line(masked(printed)[-MAX_REPORT:])).strip() or f"Ran {name}."
    result = {"outcome": given.get("outcome", "completed"), "exit_code": code, "summary": summary[:MAX_SUMMARY], "report": report}
    if given.get("packages") is not None:
        result["packages"] = given["packages"]  # As the script wrote them: masking would change a file another job gets.
    return result


def send(run_id: str, lease: str, result: dict[str, Any], output: str) -> tuple[dict[str, Any], str]:
    """Upload the result; one the factory refuses (an undeclared package) fails the run, saying why."""
    try:
        return result, call("PUT", run_id, "result", lease, result)["url"]
    except Refused as error:
        if result["outcome"] == "failed":
            raise
        result = failed(f"The script ran, but {error}", output, result["exit_code"])
        return result, call("PUT", run_id, "result", lease, result)["url"]


def session_url() -> "str | None":
    """This Claude cloud session's page, which the run's page links."""
    session = os.environ.get("CLAUDE_CODE_REMOTE_SESSION_ID", "")
    if os.environ.get("CLAUDE_CODE_REMOTE") != "true" or not session:
        return None
    return f"https://claude.ai/code/{re.sub('^cse_', 'session_', session)}"


def main(job_id: str, run_id: str, lease: str) -> dict[str, Any]:
    result: "dict[str, Any] | None" = None
    try:
        if not re.fullmatch(r"[\w-]+", run_id) or not re.fullmatch(r"[0-9a-f]+", lease):
            raise Stopped("usage: run_job.py <job_id> <run_id> <lease_token>")
        head = git("rev-parse", "HEAD").strip()
        command = committed_command(job_id, head)
        if edited := changes():
            raise Stopped(f"uncommitted changes in {', '.join(edited[:5])}: a script job runs only what is committed")
        # The factory refuses a checkout that is not the commit its jobs were checked in at: same command, other script.
        started = call("POST", run_id, "start", lease, {"session_url": session_url(), "commit": head})  # Before the script: one whose result could not be sent never runs.
        if started["run"] != command:
            raise Stopped(f"the factory runs {shlex.join(started['run'])}, not this commit's {shlex.join(command)}: check in this commit first")
        with tempfile.TemporaryDirectory(prefix="nightshift-") as folder:
            inputs, path = Path(folder) / "inputs.json", Path(folder) / "result.json"
            inputs.write_text(json.dumps(started["inputs"]))
            # No bytecode: an untracked __pycache__ would read as an edit of the job's.
            env = {**os.environ, "NIGHTSHIFT_INPUTS": str(inputs), "NIGHTSHIFT_RESULT": str(path), "PYTHONDONTWRITEBYTECODE": "1"}
            left = started["seconds_left"]
            seconds = max(1.0, left - min(180.0, left / 4))  # The rest is for the upload, the checks and the pull request.
            try:
                code, printed, errors, both = run_script(command, env, seconds)
                result = result_of(command, code, printed, errors, both, path, seconds)
                if result["outcome"] == "no_op" and changes():
                    result["outcome"] = "completed"  # It changed files, so there is something to deliver and review.
            except Stopped as error:
                both, result = "", failed(str(error), "", None)
        result, url = send(run_id, lease, result, both)
        return {"outcome": result["outcome"], "summary": result["summary"], "uploaded": True, "url": url}
    except Stopped as error:
        ran = f"The script ran ({result['outcome']}), but its result was not sent: " if result else "The script did not run: "
        return {"outcome": "failed", "summary": f"{ran}{masked(str(error))}", "uploaded": False, "error": masked(str(error))}


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: run_job.py <job_id> <run_id> <lease_token>")
    for stop in (signal.SIGTERM, signal.SIGHUP):  # The session gave up on it: leave through run_script's finally.
        signal.signal(stop, lambda number, _: sys.exit(128 + number))
    said = main(*sys.argv[1:])
    print(json.dumps(said))
    sys.exit(0 if said["outcome"] != "failed" else 1)
