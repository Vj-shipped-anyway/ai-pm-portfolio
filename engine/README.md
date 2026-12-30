# The engine and the body

Every app in this repository has two parts.

- **The engine** is a language model. You choose it: a free local model, Claude, GPT or Gemini.
- **The body** is ordinary Python around it. It looks up the facts, checks the engine's answer and decides whether a person gets to use it.

You can change the engine without touching the body. That is the point: the model will be replaced, the checks stay.

## One app, start to finish

Every project folder has one `llm_app.py`. This is a complete one:

```python
from engine import app, cite


@app(__file__, emoji="📞", name="Call Notes to Tasks", group="Customers and small business",
     line="Turns call notes into follow-up tasks, each pinned to the sentence that promised it",
     engine_does="Finds the promises in the notes",
     body_does="Checks that each promise is really in the notes",
     system="You turn a banker's call notes into tasks. Quote the sentence behind each task.",
     inputs={"notes": "Call notes"},
     samples={"One promise": {"notes": "Sam asked for a rate sheet. I will send it by Friday."},
              "A hope, not a promise": {"notes": "Sam may want a rate sheet one day."}})
def run(x, engine, body):
    a = engine.until("Notes:\n" + x.notes, {"tasks": [{"task": str, "quote": str}]},
                     lambda a: [body.check("A task was found", a["tasks"])]
                     + [body.check("The notes say this", cite(t["quote"], x.notes), t["quote"]) for t in a["tasks"]])
    body.finish("%d tasks" % len(a["tasks"]), [t["task"] for t in a["tasks"]], held="Check the notes yourself")
```

## What you can call

| Call | What it does |
| --- | --- |
| `engine.ask(question, shape)` | Asks once. `shape` is the JSON you want back: `str`, `int`, `float`, `bool`, a tuple of allowed values, a list, or a dict. |
| `engine.until(question, shape, test)` | Asks, runs your checks, and gives the engine one more try if any fail. |
| `engine.act(goal, tools)` | Lets the engine choose tools one at a time. A tool that raises `Refused` is blocked and shown. |
| `body.fact(label, value)` | Shows something the code worked out. |
| `body.finding(label, detail)` | Shows a problem in the input itself, such as a comp that is not in the records. It does not count against the engine. |
| `event["own"]` | Added for you to the result: each sentence that is only the engine's wording, neither written by code nor copied from the input. The page marks it. Prefer results that code writes, and keep these few. |
| A condition the engine slipped in | Also automatic: if one of those sentences says "until", "unless", "do not" and the like, and that phrase is nowhere in the input or the facts, `release` turns into a hold. It is a word list, so treat it as a net with holes. An app that writes rules for a living passes `rules=True`. |
| `about(text, facts)` | True when the text is a real sentence about these facts. Stops an empty or lazy answer; it does not prove the answer right. |
| `body.check(label, ok, detail)` | Tests the answer. A failed check is remembered. |
| `body.finish(title, text, held=...)` | Releases the answer if every check passed, but as "read first" if the engine had a part in it. Only `proved="how code established it"` gives a plain release, and only when no sentence is the engine's own. Otherwise holds it for a person. |
| `body.release(...)`, `body.hold(...)` | Decide directly. |
| `cite(quote, source)` | True when the quote is really in the source. |
| `strays(text, source)` | The numbers in the text that are not in the source. Rounding is allowed, and a bare single digit is ignored, so check small counts yourself. |
| `number(text)` | Reads a number as people type it: `4,800` or `1.5 million`. |
| `printed(command, arguments)` | Runs a project's own command and returns what it prints. Unreadable input stops the run. |
| `project(__file__, "module")` | Imports a script from the project's own `src/` folder, or from beside the app, so the original project becomes the body. |

## Engines

`python3 run.py --doctor` shows what is connected. Local engines are found on their own (Ollama, or a llama.cpp server on port 8080). Hosted engines cost money, so they run only when you name one:

```bash
ANTHROPIC_API_KEY=... python3 run.py 01 --engine claude
OPENAI_API_KEY=...    python3 run.py 01 --engine openai --model <model>
GEMINI_API_KEY=...    python3 run.py 01 --engine gemini
```

The recorded runs in `apps/runs/` were made with a local llama.cpp model. The Claude, OpenAI and Gemini connections are written from the providers' documentation and have not been run by the author.

There is no pretend engine. If nothing is connected, the app says so.

## House rules for a new app

1. One short file, plain Python with nothing to install.
2. The engine does something code cannot do. If a regular expression would do, use the regular expression.
3. The body can prove the engine wrong, or overrule it. An app that releases whatever the engine says is not finished.
4. Two samples: one where the answer is easy, one where it is not.
5. A held answer is a good result. Say what a person should do next.
6. Try to break it before you share it: `python3 tools/check_apps.py` and `python3 tools/attack_apps.py`.
7. Text for people: short, plain, no jargon.
