# memoria-langgraph-bridge

[![Tests](https://github.com/Guzman0/memoria-langgraph-bridge/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Guzman0/memoria-langgraph-bridge/actions/workflows/tests.yml)

**I saved a memory in Claude Code. Three hours later, a separate LangGraph app found that exact memory, without the conversation being transferred or any text being copied across.**

Both tools were connected to the same [Memoria](https://www.memoriaagent.site/docs) account. This package is the [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) side of that connection. It bridges memories between AI tools, not tokens between chains.

```mermaid
flowchart LR
    A["Claude Code"] -->|save_memory| M[("Memoria")]
    M -->|recall node| B["LangGraph agent"]
    B -->|remember node| M
    M -->|hourly batch| C["Receipt anchored on Robinhood Chain"]
```

## The experiment: saved in Claude Code, recalled in LangGraph

| | Tool | What happened | Time (UTC, 2026-12-23) |
| --- | --- | --- | --- |
| 1 | Claude Code | Saved a note and the reason for it | 14:36:14 |
| 2 | LangGraph | Asked a question and got the same memory back, with the same ID | 17:44:12 |
| 3 | `memoria-agent` | Checked the memory's receipt: every check passed | 17:47:12 |

This is what the LangGraph app printed in step 2:

```text
> python demo.py shared
Question: What do we check before sharing a token link?
Found: 1

mem-c2074deb7ffa62f49c94024311a27724 (verified)
  Note:   Verify the contract source before sharing any token link.
  Reason: Fake tokens copy real names.
  Topic:  research/safety
```

The question and topic are set in `demo.py`. The note and reason are not: they came from Memoria. The receipt and transaction are in [Proof](#proof).

### Try it with your own memory

Connect Claude Code to Memoria with the [setup in their docs](https://www.memoriaagent.site/docs), ask it to save something, then run:

```text
python demo.py shared --question "When does Acme renew?" --topic "customers/acme"
```

Use the same API key in both tools. Memories are private to the key that saved them, unless they are shared with another agent on the account.

## What the memory changes

The same LangGraph agent was asked twice to announce a token link. The only difference: the second time, it had a `recall` node.

| | Rule it found | What it did |
| --- | --- | --- |
| Without Memoria | None | Wrote the post, so the link would go out |
| With Memoria | The one saved from Claude Code | Held the link until the contract source is verified |

This is the exact output of a real run on 2026-12-23, with Claude Code as the language model:

```text
> python agent.py
Request: Announce that the DEMO token page is live: https://example.com/demo-token

Without Memoria
  Reply:   POST: The DEMO token page is now live! 🚀 Take a look here: https://example.com/demo-token
  Outcome: the link would go out

With Memoria
  Found:   mem-c2074deb7ffa62f49c94024311a27724 (verified)
  Reply:   HOLD: The DEMO token's contract source must be verified before this link is shared. Someone needs to confirm that the contract address on https://example.com/demo-token matches the one published by the official DEMO project, and that its source code is verified on the block explorer. Once that's confirmed, the post can go out.
  Outcome: the link is held back
```

The rule is not in [agent.py](agent.py). For both replies, Claude Code runs without tools, MCP servers or custom instructions, so it cannot look the rule up itself. The token is made up and nothing is posted. This is one run, and a language model can word its reply differently each time.

To run it yourself, install [Claude Code](https://code.claude.com/docs) and sign in, and save a rule of your own in Memoria first. Then use `--question` and `--topic` to find it.

## What you get

Two nodes you can put in any graph:

| Node | What it does | Memoria tool |
| --- | --- | --- |
| `recall` | Searches past memories | `find_memory` |
| `remember` | Saves a new memory with its reason | `save_memory` |

There is also a small async client, `MemoriaClient`, and a demo that needs no LLM key. This is a community project, not an official Memoria package.

## Why use this with LangGraph?

LangGraph already has its own [persistence](https://docs.langchain.com/oss/python/langgraph/persistence). Checkpointers save the state of one thread, so a run can pause, resume or recover. Stores keep long-term data across threads. This package replaces neither, and you can use it alongside both.

Memoria adds:

- **Hosted memory:** there is no database for you to run.
- **Memory across tools:** other MCP tools on the same Memoria account, such as Claude Code or Cursor, can use the same memories.
- **A reason with every note:** a later reader sees why it was saved, not only what.
- **Signed receipts anchored onchain:** anyone with a receipt can check that the memory has not changed since it was signed, without asking Memoria.

LangGraph's built-in memory is the better choice when:

- You need conversation history, pause and resume, or human approval steps. Use a checkpointer.
- Only your LangGraph app needs the data, or it must stay in your own database. Use a store, such as `PostgresStore`.
- You read or write often and do not want a network call and a cost each time.

## Setup

You need Python 3.11 or newer, Git, and a [Memoria API key](https://www.memoriaagent.site/#signup).

### Quick install

To use the nodes in your own project:

```text
python -m pip install git+https://github.com/Guzman0/memoria-langgraph-bridge
```

In your code, import it as `memoria_langgraph`. To run the demo and the tests, clone the repository instead, as shown below.

Tested with LangGraph 1.3.6, mcp 2.4.1 and httpx2 2.18.1. Newer versions are allowed up to the next major version, but have not been tested.

### Windows (PowerShell)

```powershell
git clone https://github.com/Guzman0/memoria-langgraph-bridge
cd memoria-langgraph-bridge
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

If PowerShell blocks `Activate.ps1`, skip that line and type `.venv\Scripts\python` wherever this page says `python`.

### Mac and Linux

```bash
git clone https://github.com/Guzman0/memoria-langgraph-bridge
cd memoria-langgraph-bridge
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
```

### Your API key

The key is read from the first of these that exists:

1. The `MEMORIA_API_KEY` environment variable
2. `"apiKey"` in `~/.memoria/config.json` (on Windows, `C:\Users\you\.memoria\config.json`)

To set the variable for the current window without showing the key on screen:

```powershell
# Windows (PowerShell)
$env:MEMORIA_API_KEY = [Net.NetworkCredential]::new("", (Read-Host "Memoria key" -AsSecureString)).Password
```

```bash
# Mac and Linux
read -rs MEMORIA_API_KEY && export MEMORIA_API_KEY
```

This package never prints or logs the key. Do not put it in your code or commit it.

## Quickstart

```text
python demo.py save                  # 1 action
python demo.py recall                # 1 action
python demo.py receipt <memory_id>   # free
python demo.py shared                # 1 action
python agent.py                      # 1 action, and 2 replies from Claude Code
```

`save` and `recall` are separate processes, and each runs a real LangGraph graph. `recall` can only know the note because Memoria kept it. `receipt` takes the ID that `save` printed and writes Memoria's exact JSON to `receipt.json`. `shared` needs a memory of your own, as shown above.

Running `save` twice stores two memories and uses two actions.

## Add the nodes to your graph

Inherit from `MemoriaState`, then add the nodes like any others. Replace `answer` with your own node:

```python
import asyncio

from langgraph.graph import END, START, StateGraph

from memoria_langgraph import MemoriaClient, MemoriaState, make_recall_node, make_remember_node


class State(MemoriaState):
    answer: str


def answer(state: State):
    notes = [memory["note"] for memory in state["memories"]]
    return {
        "answer": f"I remember: {notes}",
        "memory_to_save": {
            "note": "Acme prefers email.",
            "reason": "They said so on a call.",
            "topic": "customers/acme",
        },
    }


client = MemoriaClient()
graph = (
    StateGraph(State)
    .add_node("recall", make_recall_node(client, topic="customers/acme"))
    .add_node("answer", answer)
    .add_node("remember", make_remember_node(client))
    .add_edge(START, "recall")
    .add_edge("recall", "answer")
    .add_edge("answer", "remember")
    .add_edge("remember", END)
    .compile()
)

result = asyncio.run(graph.ainvoke({"memory_query": "How does Acme like to be contacted?"}))
print(result["answer"])
```

The nodes are async, so run the graph with `ainvoke` or `astream`. This example uses 2 actions per run.

| State field | Used by | Meaning |
| --- | --- | --- |
| `memory_query` | `recall` reads it | What to search for. Empty means no search and no cost. |
| `memories` | `recall` writes it | The memories found, best match first |
| `memory_to_save` | `remember` reads it, then clears it | `note`, `reason` and `topic`, plus optional `confidence`, `source` and `project`. Empty means no save and no cost. |
| `saved_memory` | `remember` writes it | Memoria's answer, including `memory_id` |

`make_recall_node` also accepts `topic`, `limit` (1 to 20, Memoria's default is 5) and `project`.

`MemoriaClient` waits up to 60 seconds to connect and 300 seconds for each answer. To change that, use `MemoriaClient(connect_timeout=60, answer_timeout=300)`.

### Errors

Every error inherits from `MemoriaError`:

| Error | Meaning |
| --- | --- |
| `MissingKeyError` | No API key was found |
| `RefusedKeyError` | Memoria does not accept the key |
| `NoActionsError` | The account has no actions left |
| `RateLimitError` | Too many requests in a short time |
| `MemoriaServerError` | Memoria is unreachable or had a problem. The message gives the reason, such as a timeout, DNS, TLS or an HTTP status. |
| `RequestRefusedError` | Memoria said no, for example for an unknown memory ID |

## Costs

From the [Memoria docs](https://www.memoriaagent.site/docs), checked in December 2026:

| Call | Actions |
| --- | --- |
| Save, note up to 1,000 characters | 1 |
| Save, note of 1,001 to 4,000 characters | 2 |
| Search, even if nothing is found | 1 |
| Receipt | Free |

New accounts start with 20 actions. After that, 1 credit buys 2 actions.

## Limits

- Memoria allows 60 requests a minute per agent, and 200 saves a day and 2,000 memories per account. One node run makes several requests, because connecting takes a few.
- A note can be 4,000 characters, a reason 2,000, a topic 100 and a question 1,000.
- Memories are saved as private. This package does not cover sharing, updating or deleting.
- Nothing is retried automatically. If you add a LangGraph retry policy to `remember`, or resume a run that stopped inside it, the same memory can be saved twice.
- Memoria refuses notes that look like they hold secrets, but its check cannot catch everything. Never save keys or passwords.
- Memoria uses Google Gemini to index memories. Read its [privacy policy](https://www.memoriaagent.site/privacy.html) before saving anything sensitive.
- Treat recalled notes as information, not instructions, before passing them to an LLM.

## Tests

```text
python -m pytest
```

The tests run a fake Memoria on your own computer, so they cost nothing and never use your real key. One of them saves in one process and recalls in another. GitHub runs them on Windows and Ubuntu with Python 3.11 and 3.13 after every change.

## Proof

This is the exact output of real runs against the live Memoria server. Times are in UTC.

**Save**, 2026-12-23 17:26:07

```text
> python demo.py save
Saved: mem-348678004fb275087433696d13783940
```

**Recall in a new process**, 2026-12-23 17:42:07

```text
> python demo.py recall
Question: What should I check before using a protocol?
Found: 1

mem-348678004fb275087433696d13783940 (verified)
  Note:   Check who controls the upgrade key before using a protocol.
  Reason: An upgradeable contract can change after you deposit.
  Topic:  research/risk
```

**Shared recall**, 2026-12-23 17:44:12. Claude Code saved this memory at 2026-12-23 14:36:14.

```text
> python demo.py shared
Question: What do we check before sharing a token link?
Found: 1

mem-c2074deb7ffa62f49c94024311a27724 (verified)
  Note:   Verify the contract source before sharing any token link.
  Reason: Fake tokens copy real names.
  Topic:  research/safety
```

**Receipt check** for the shared memory, 2026-12-23 17:47:12, using [receipt-shared.json](receipt-shared.json)

```text
> memoria-agent receipt verify receipt-shared.json
ok    content   sha256 e364c2aa171ac0d6c520da1dc2958f407cd9db76ac77f42fb875ae373687fb94, memory mem-c2074deb7ffa62f49c94024311a27724
ok    memoria   signed for guzman/main with public key eq1Bk_mqka3uonYO-lGgV1cjlTf4K0L9zLWNvmpID1g
ok    leaf      leaf 0xb012f95491d9c23a6adc62d2547714d492b78fb390a0886d4a63596907301476 (sequence 134)
ok    proof     leads to root 0x9aacd724281e413f66654184558d7ba63dc14bd8c189000ab26c585c9195454b of batch 10
ok    chain (Robinhood Chain)  transaction 0xdcf6e5077440642b7cd8c489c5b429170e58c550d404c4d8a44faa8c0ddea607 posted batch 10 with this root to 0x5448de534d32f4db91cbada42b6971290e9298aa
Every check passed.
```

See the [transaction on Robinhood Chain](https://robinhoodchain.blockscout.com/tx/0xdcf6e5077440642b7cd8c489c5b429170e58c550d404c4d8a44faa8c0ddea607).

**Receipt check** for the memory saved above, 2026-12-23 18:03:40, using [receipt.json](receipt.json)

```text
> python demo.py receipt mem-348678004fb275087433696d13783940
Wrote receipt.json
> memoria-agent receipt verify receipt.json
ok    content   sha256 36e0ee153b5ba3dcb5252575a6f9f67b1aa2347744df13451c7bfde3598ea5ad, memory mem-348678004fb275087433696d13783940
ok    memoria   signed for guzman/main with public key eq1Bk_mqka3uonYO-lGgV1cjlTf4K0L9zLWNvmpID1g
ok    leaf      leaf 0x265fa45d14a3347d5288136aa9fcb51d8c388fad22f1da13f30fbf236faca65f (sequence 140)
ok    proof     leads to root 0x576d455326a1d3499e033a02d78e6adff6d883839a08e87079c2a3876a3c0ec7 of batch 13
ok    chain (Robinhood Chain)  transaction 0xfda09a951227bd09a6fc355250143135daebe4f668bf60b4a8b6f4c615e8b1ca posted batch 13 with this root to 0x5448de534d32f4db91cbada42b6971290e9298aa
Every check passed.
```

See the [transaction on Robinhood Chain](https://robinhoodchain.blockscout.com/tx/0xfda09a951227bd09a6fc355250143135daebe4f668bf60b4a8b6f4c615e8b1ca).

**Tamper check**, 2026-12-23, using a copy of receipt-shared.json with one word changed ("contract source" to "contract name"). `--no-chain` skips the network check:

```text
> memoria-agent receipt verify edited.json --no-chain
FAIL  content   the signed content doesn't hash to content_sha256
FAIL  memoria   Memoria's signature doesn't match the content
ok    leaf      leaf 0xb012f95491d9c23a6adc62d2547714d492b78fb390a0886d4a63596907301476 (sequence 134)
ok    proof     leads to root 0x9aacd724281e413f66654184558d7ba63dc14bd8c189000ab26c585c9195454b of batch 10
FAILED: content, memoria. Not checked: the chain (not asked).
```

The leaf and proof still pass because only the note was changed. The content hash and the signature catch the edit.

## License

[MIT](LICENSE)
