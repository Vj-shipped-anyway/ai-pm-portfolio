"""The outer body: what an app is made of.

An app is one function, run(x, engine, body):

    x        what the person typed in, one attribute per input
    engine   the language model.  engine.ask(question, shape) returns JSON in that shape.
             engine.until(question, shape, test) also runs your checks, and gives the engine one more try.
             engine.act(goal, tools) lets the model choose tools, one step at a time.
    body     plain code around it. body.fact() shows what the code looked up, body.finding() shows
             a problem in the input, body.check() tests the engine's answer, and body.release() or body.hold() decides whether a person gets to use it.

Each call is also an event, so the page, the command line and the recorded runs all show the same trace.
"""
from __future__ import annotations

import atexit
import contextlib
import csv
import hashlib
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
MAX_INPUT = 20000
APPS = {}
PRINTING = threading.Lock()


class Refused(Exception):
    """Raise inside a tool when the body will not let the engine do that."""


class App:
    def __init__(self, run, folder, **about):
        self.run, self.folder = run, folder
        self.id = re.match(r"[A-Za-z]*-?\d+", folder.name).group(0).upper()
        self.emoji, self.name, self.group, self.line = (about[k] for k in ("emoji", "name", "group", "line"))
        self.engine_does, self.body_does = about["engine_does"], about["body_does"]
        self.inputs, self.samples = about["inputs"], about["samples"]
        self.system = about["system"]

    def card(self):
        return {"id": self.id, "emoji": self.emoji, "name": self.name, "group": self.group, "line": self.line,
                "engine_does": self.engine_does, "body_does": self.body_does, "folder": self.folder.relative_to(ROOT).as_posix(),
                "inputs": [{"key": k, "label": v} for k, v in self.inputs.items()],
                "samples": [{"label": k, "values": v} for k, v in self.samples.items()]}

    def start(self, values, engine, emit):
        """Run once. emit(event) is called for each step. Returns the outcome event."""
        missing = [k for k in self.inputs if not str(values.get(k, "")).strip()]
        if missing:
            raise ValueError("fill in: " + ", ".join(self.inputs[k] for k in missing))
        if sum(len(str(values[k])) for k in self.inputs) > MAX_INPUT:
            raise ValueError("this input is longer than the %d characters the app reads" % MAX_INPUT)
        body = Body(emit, [str(values[k]) for k in self.inputs])
        try:
            self.run(SimpleNamespace(**{k: str(values[k]) for k in self.inputs}), Driver(engine, self.system, body), body)
        except ValueError:
            raise
        except Exception as e:
            if body._asked:   # after the engine spoke, a crash is a bug and must be seen
                raise
            raise ValueError("this input does not have the layout the app expects. Compare it with a sample") from e
        if body.outcome is None:
            raise RuntimeError("%s finished without a decision" % self.name)
        return body.outcome


def app(folder, **about):
    """Register the function below it as an app. The first argument is always __file__."""
    def register(run):
        a = App(run, Path(folder).resolve().parent, **about)
        APPS[a.id] = a
        return run
    return register


class Body:
    def __init__(self, emit, given=()):
        self._emit, self.outcome, self.failed = emit, None, []
        self._given, self._engine_said, self._asked = list(given), [], []

    def fact(self, label, value):
        """Something the code worked out before the engine was asked."""
        self._emit({"by": "body", "kind": "fact", "label": label, "text": as_text(value)})
        if not self._engine_said:   # looked up before the engine spoke, so no engine wording can be in it
            self._given.append(as_text(value))
        return value

    def check(self, label, ok, detail=""):
        """Test the engine's answer. Returns ok, and remembers the failure."""
        self._emit({"by": "body", "kind": "check", "label": label, "ok": bool(ok), "text": as_text(detail)})
        if not ok:
            self.failed.append("%s: %s" % (label, as_text(detail)) if detail else label)
        return bool(ok)

    def finding(self, label, detail=""):
        """Something wrong with the input itself: a bad comp in a memo, a permission nobody needs. It is not a mark against the engine."""
        self._emit({"by": "body", "kind": "finding", "label": label, "text": as_text(detail)})

    def retry(self):
        """Forget earlier failures, because the engine is about to answer again. Returns them."""
        old, self.failed = self.failed, []
        return old

    def finish(self, title, text, held="Held for a person", rules=False, proved=""):
        """Release the answer when every check passed, otherwise hold it and say which checks failed."""
        if self.failed:
            self.hold(held, self.failed)
        else:
            self.release(title, text, rules, proved)

    def _end(self, kind, title, text, proved=""):
        """Every piece of the result is accounted for: code wrote it, it is copied from the input or a looked-up fact,
        or it is the engine's own wording. The last kind is listed in "own" and marked on the page, because code can test
        its figures and quotes but not its meaning. "Pay it, but only after they call back" has no wrong figure in it.
        So a result that holds any of it is never a plain "release". It becomes "read": the checks passed, a person reads the marked words.
        The same goes for a result that rests on how the engine understood a text, even when every word shown is a quote:
        a real sentence can still be the wrong sentence. Only an app that proved the result another way says so with proved=."""
        text = as_text(text)
        own = [part for _, part in self._own(text)]
        if kind == "release" and (own or not proved):
            kind = "read"
        self.outcome = {"by": "body", "kind": kind, "label": title, "text": text}
        if kind == "release" and proved:
            self.outcome["proved"] = proved
        if kind == "read" and not self._asked:
            self.outcome["rules_only"] = True
        if own:
            self.outcome["own"] = own
        self._emit(self.outcome)

    def _own(self, text):
        """The engine's sentences that show up in the text, each with the part that does. An app may trim a full stop or
        change the opening words, so a run of four words or more counts as the engine's."""
        given, found = flat("\n".join(self._given)), []
        for s in dict.fromkeys(self._engine_said):
            if flat(s) in given:
                continue
            words = [re.escape(w) for w in s.rstrip(".!? ").split()]
            m = re.search(r"(?<!\w)%s(?!\w)" % r"\s+".join(words), text) if words else None
            for first in range(1, len(words) - 3):
                m = m or re.search(r"(?<!\w)%s(?!\w)" % r"\s+".join(words[first:]), text)
            for last in range(len(words) - 1, 3, -1):
                m = m or re.search(r"(?<!\w)%s(?!\w)" % r"\s+".join(words[:last]), text)
            if m and flat(m.group(0)) not in given:
                found.append((s, m.group(0)))
        return found

    def release(self, title, text="", rules=False, proved=""):
        """Send the result. proved says how code established it without taking the engine's word, for example by running the
        outage again. Without it the result ends as "read". That goes for fixed rules too: "no rule fired" is not proof that all is well. If the engine slipped in a condition or an order that is nowhere in the input or the facts, a person reads it first.
        An app whose job is to write rules passes rules=True."""
        text = as_text(text)
        added = [] if rules else self._conditions(text)
        if added:
            self.check("The engine added no condition of its own", False, added)
            self._end("hold", "Read this first: the engine added a condition", text)
        else:
            self._end("release", title, text, proved)

    def _conditions(self, text):
        given = flat("\n".join(self._given + self._asked))   # a condition the app itself asked for is fine
        return [s for s, _ in self._own(text) if any(flat(m.group(0)) not in given for m in CONDITION.finditer(flat(s)))]

    def hold(self, title, text=""):
        self._end("hold", title, text or self.failed)


CONDITION = re.compile(r"\b(until|unless|only (?:after|if|when|once)|as long as|as soon as (?!possible)|provided (?:that|they|he|she|you|it)|on condition|before you|do not|don.t|never|must not|wait for|hold off|hold the|hold this|till|pending|subject to|contingent|refrain|avoid|await|not yet)\b(?:\s+\w+)?", re.I)   # a word list, so it catches the usual ones and no more

MANNERS = "\n\nWhen a field asks for a quote, copy it word for word from the text you were given, as one unbroken piece. Write every other field in your own words, with numbers exactly as printed."


class Driver:
    """What an app calls 'engine': the connected model, this app's instructions and the conversation so far."""

    def __init__(self, engine, system, body):
        self._engine, self._system, self._body = engine, system + MANNERS, body
        self._messages, self._shape = [], None

    def ask(self, question, shape, new=True):
        if new:
            self._messages = []
        self._shape = shape
        self._messages.append({"role": "user", "content": question})
        self._body._asked.append(question)
        value, seconds = self._engine.reply(self._system, self._messages, shape)
        if any(abs(n) > 1e15 for n in numbers_in(value)):
            raise ValueError("the engine answered with a number no app can use. Run it again")
        self._messages.append({"role": "assistant", "content": json.dumps(value)})
        self._body._engine_said += list(sentences(value, shape))
        self._body._emit({"by": "engine", "kind": "reply", "prompt": question, "reply": json.loads(self._messages[-1]["content"]), "seconds": seconds,
                          "key": fingerprint(self._system, self._messages[:-1])})
        return value

    def fix(self, problems):
        """Send the failed checks back and ask for the whole answer again, once."""
        return self.ask("Your answer failed these checks:\n%s\n\nCorrect it and send the whole answer again. If a quote failed, you reworded it: find the sentence in the text above and copy it."
                        % "\n".join("- " + p for p in problems), self._shape, new=False)

    def until(self, question, shape, test):
        """Ask, let test(answer) run its body.check() calls, and if any fail send the failures back for one more try."""
        earlier = self._body.retry()   # what failed before the engine was asked still counts, and asking again cannot mend it
        answer = self.ask(question, shape)
        test(answer)
        if self._body.failed:
            answer = self.fix(self._body.retry())
            test(answer)
        self._body.failed = earlier + self._body.failed
        return answer

    def act(self, goal, tools, steps=6):
        """Let the engine pick one tool at a time until it calls finish. Each tool is (function, {argument: shape}).

        The first line of the function's docstring tells the engine what it is for. A tool that raises Refused
        shows as blocked, and the engine is told why. Returns the arguments of finish, or None if it ran out of steps.
        """
        menu = "\n".join("- %s(%s): %s" % (n, ", ".join(a), (f.__doc__ or "").strip().split("\n")[0]) for n, (f, a) in tools.items())
        question = "%s\n\nTools:\n%s\n\nReply with the one tool to call next and its arguments." % (goal, menu)
        shape = {"tool": tuple(tools), "args": {k: v for _, a in tools.values() for k, v in a.items()}}
        for i in range(steps):
            call = self.ask(question, shape, new=(i == 0))
            fn, wants = tools[call["tool"]]
            args = {k: call["args"][k] for k in wants}
            shown = "%s(%s)" % (call["tool"], ", ".join("%s=%s" % kv for kv in args.items()))
            try:
                result = fn(**args)
                self._body._emit({"by": "body", "kind": "tool", "label": shown, "ok": True, "text": as_text(result) or "accepted"})
            except Refused as e:
                result = "REFUSED: %s" % e
                self._body._emit({"by": "body", "kind": "tool", "label": shown, "ok": False, "text": str(e)})
            else:
                if call["tool"] == "finish":
                    return args
            question = "Result of %s:\n%s\n\nCall the next tool. Leave arguments the tool does not use empty." % (call["tool"], as_text(result))
        return None


def flat(s):
    """Text without the differences that do not matter: case, spacing, quote marks."""
    return re.sub(r"[\s\"'\u2018\u2019\u201c\u201d]+", " ", s).strip(" .").lower()


def sentences(value, shape):
    """Each sentence the engine wrote freely. Choices from a list are left out: the body offered those words."""
    if shape is str:
        yield from (s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", value) if re.search(r"\w", s))
    elif isinstance(shape, dict):
        for k in shape:
            yield from sentences(value[k], shape[k])
    elif isinstance(shape, list):
        for v in value:
            yield from sentences(v, shape[0])


def numbers_in(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        for v in value:
            yield from numbers_in(v)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield value


def fingerprint(system, messages):
    return hashlib.sha256(json.dumps([system, messages], sort_keys=True).encode()).hexdigest()[:16]


def as_text(v):
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)):
        return "\n".join("- " + as_text(i).replace("\n", " ") for i in v)
    if isinstance(v, dict):
        return "\n".join("%s: %s" % (k, x if isinstance(x, (str, int, float)) else json.dumps(x)) for k, x in v.items())
    return str(v)


# ---- small helpers the apps share ----
def project(folder, module):
    """Import a script from the src/ folder next to an app: the original project, reused as the body."""
    home = Path(folder).resolve().parent
    src = home / "src" if (home / "src").is_dir() else home  # some projects keep their scripts beside the app
    name = "%s__%s" % (home.name.replace("-", "_"), module)
    if name not in sys.modules:
        siblings = [p.stem for p in src.glob("*.py")]   # many projects share file names such as common.py
        before = {k: sys.modules.pop(k) for k in siblings if k in sys.modules}
        sys.path.insert(0, str(src))
        try:
            spec = importlib.util.spec_from_file_location(name, src / (module + ".py"))
            sys.modules[name] = m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        finally:
            sys.path.remove(str(src))
            for k in siblings:
                sys.modules.pop(k, None)
            sys.modules.update(before)
    return sys.modules[name]


def load(folder, name):
    """Read a file from the data/ folder next to an app."""
    return (Path(folder).resolve().parent / "data" / name).read_text(encoding="utf-8-sig")


def rows(text):
    """CSV text to a list of dicts."""
    return list(csv.DictReader(io.StringIO(text.strip())))   # not splitlines(): a quoted field may hold line breaks


def as_file(text, name="input.csv"):
    """Put text in a temporary file and return its path, for the projects that read files."""
    p = Path(tempfile.mkdtemp(prefix="llm-app-")) / name
    p.write_text(text, encoding="utf-8")
    atexit.register(shutil.rmtree, str(p.parent), ignore_errors=True)
    return str(p)


def printed(fn, *args):
    """Run a project's own command and return what it prints. Exit status 2 means it could not read the input, so the run stops."""
    out, err = io.StringIO(), io.StringIO()
    with PRINTING, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):  # one at a time: both are shared by every thread
        try:
            status = fn(*args)
        except SystemExit as e:
            status = e.code
    said, problem = (re.sub(r"\S*llm-app-\w+[\\/]", "", s.getvalue()).strip() for s in (out, err))  # drop the temporary folder's name
    if status == 2:
        raise ValueError("this input could not be read. " + (problem or said)[-400:])
    return said


def number(text):
    """A number as people type it: 4,800 or $1.5 million."""
    m = re.fullmatch(r"\s*\$?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|m|million|bn?|billion)?\s*", text, re.I)
    if not m:
        raise ValueError("write %r as a plain number, for example 4800" % text.strip())
    return float(m.group(1).replace(",", "")) * {"": 1, "k": 1e3, "t": 1e3, "m": 1e6, "b": 1e9}[(m.group(2) or "")[:1].lower()]


def about(text, *sources):
    """True when the text is a real sentence about these sources: six words or more, two of them (by their first five letters) from the sources.

    It stops an empty or lazy answer such as "Approved, nothing to do". It does not prove that the text is right."""
    def stems(s):
        return {w[:5] for w in re.findall(r"[a-z]{4,}", s.lower())} - {"this", "that", "with", "from", "have", "will", "your", "they", "them", "were", "been", "what", "when"}
    return len(text.split()) >= 6 and len(stems(text) & stems(" ".join(as_text(s) for s in sources))) >= 2


def cite(quote, source):
    """True when the quote is really in the source, ignoring case, spacing and quote marks.

    A scrap proves nothing, so it takes whole words: three of them, 15 letters, a dollar amount, or the whole of a shorter line."""
    q = flat(quote)
    if len(q.split()) < 3 and len(q) < 15 and not re.fullmatch(r"\$?\d[\d,]*\.\d\d", q) and q not in {flat(line) for line in source.splitlines()}:
        return False
    return bool(q) and re.search(r"(?<!\w)%s(?!\w)" % re.escape(q), flat(source)) is not None


def strays(text, source):
    """Figures in the text that are nowhere in the source. $73.6M matches 73,600,000, and 189 matches 189.52. A bare single digit is ignored."""
    scale = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}

    def found(s):
        for w, unit in re.findall(r"(\$?\d(?:[\d,]*\d)?(?:\.\d+)?%?)(?: ?(k|thousand|mm?|million|bn?|billion)\b)?", s, re.I):
            digits, by = re.sub(r"[$,%]", "", w), scale.get(unit.lower(), 1)
            rounding = by * 10.0 ** -len(digits.partition(".")[2]) if len(digits.replace(".", "")) > 2 else 0
            yield (w + unit, float(digits) * by, rounding)
    known = {v for _, v, _ in found(source)} | {float(re.sub(r"[$,%]", "", w)) for w in re.findall(r"\d(?:[\d,]*\d)?(?:\.\d+)?", source)}
    return [w for w, v, near in found(text) if not re.fullmatch(r"\d", w) and not any(abs(v - k) < max(near, 1e-6 * max(1, abs(k))) for k in known)]


def discover():
    """Import every llm_app.py in the repository and return the apps by id."""
    found = sorted(ROOT.glob("[0-9]*/llm_app.py")) + sorted(ROOT.glob("expansion/*/llm_app.py"))
    for f in found:
        name = "llm_app_" + re.sub(r"\W", "_", f.parent.name)
        if name not in sys.modules:
            spec = importlib.util.spec_from_file_location(name, f)
            sys.modules[name] = m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
    return APPS
