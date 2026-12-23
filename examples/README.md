# Use the graph in your own tools

Everything here runs offline from this folder. No account, API key, package install or hosted service.

## 1. From a question to a topic, an activity and next steps

```
python3 examples/quickstart.py "Why do boats float?"
node examples/quickstart.mjs "Why do boats float?"
```

Python 3.9+ (standard library only) or Node 18+. Both print exactly [expected-output.txt](expected-output.txt). Each run:

1. **searches** all topics, including ones with no connections yet, and says why each result matched;
2. switches to the **stable topic ID** (`mt_…`) for everything after that;
3. picks the reviewed **starting activity** and its steps;
4. shows a common **misconception** with a response to try;
5. lists **prerequisites** (`needed` or `helpful`, with the reason) and **what to try next** (suggestions, not a fixed order);
6. cites a **source**, and prints the data **version**;
7. finds **your own lesson** attached to that topic ID ([a fictional example](activities/EX-001-cargo-raft/activity.json)).

The toolkit API is the same in both languages:

| Python (`explorer/python/sparks_graph.py`) | JavaScript (`explorer/sparks-graph.js`) | Returns |
| --- | --- | --- |
| `open_folder(path)` | `openFolder(path)` (Node) · `await openBrowser(url)` (browser) | a graph |
| `search(q, subject=, age=, limit=)` | `search(q, {subject, age, limit})` | results with `reasons`, `ages`, `connected`; `note` and `suggestions` explain empty or ambiguous searches |
| `resolve(q)` | `resolve(q)` | the best topic ID, or none |
| `prerequisites(id)`, `what_next(id)` | `prerequisites(id)`, `whatNext(id)` | links with `strength` (`needed`/`helpful`) and `reason` |
| `activities(id)`, `misconceptions(id)`, `guide(id)` | `await activities(id)`, `await misconceptions(id)`, `await guide(id)` | teaching content from the record, with sources and limits |

Search is deterministic and identical in both languages; `explorer/tests/search-cases.json` holds the shared test cases.

## 2. Put the explorer on your own page

Open [embed.html](embed.html) straight from disk. It shows the explorer inside an ordinary page, opened on one topic, using your page's font and leaving your address bar alone. Copy these lines into your page and change the paths:

```html
<link rel="stylesheet" href="explorer/explorer.css">
<div id="graph"></div>
<script src="explorer/sparks-graph.js"></script>
<script src="explorer/explorer.js"></script>
<script>
  SparksGraphExplorer.mount(document.getElementById('graph'),
    { data: 'explorer/data/', topic: 'mt_0df627589564d732', syncUrl: false });
</script>
```

With `syncUrl: false` the explorer leaves your address bar alone and hides its Share button, because your page would not reopen the same topic. To give each topic a real link on your site, pass `topicHref: (id) => '/science/floating?topic=' + id` and read `topic` on that page.

To add your own material to a topic's guide, such as a lesson you keep for that topic ID, pass `onGuide: (element, guide) => { … }`. It runs each time a guide is drawn; `guide.id` is the topic ID.

There is no tracking, cookies, sign-in or network request beyond the files in `explorer/`. Keep the credit line: the content is ODbL 1.0 and CC BY-SA 4.0, built on Marble Skill Taxonomy.

## 3. Attach and check one activity

An activity is one JSON file that points at graph topics by ID ([format](../schema/sparks-activity-1.schema.json)). It describes what a learner does and what an adult can observe. It never holds children's names or results.

```
cp contrib/templates/activity.json my-activity.json   # fill it in
python3 tools/validate_contribution.py my-activity.json --preview
```

The checker accepts up to 4,300 digits per whole number unless your Python installation sets a lower limit. An existing activity in `--known` still reserves its ID if a number is too long. The checker reports each problem with the field and a fix. Try it on the [deliberately broken example](activities/broken/EX-002-broken.json): it reports a reused ID, an unknown topic, a topic name that doesn't match its ID, swapped ages, a missing file, no sources, no licence and a claimed child test with no date or reviewer.

It also rejects any field the format doesn't have, at any depth, and any value of the wrong kind, and gives the exact place: `task.scores`, `concepts[0].id`.

Templates for an **explanation**, a **misconception** and a **connection correction** are in `contrib/templates/`, with filled examples in `examples/contributions/`. See [CONTRIBUTING.md](../CONTRIBUTING.md) for what makes a good contribution.
