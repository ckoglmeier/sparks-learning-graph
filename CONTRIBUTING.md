# Contributing

## Small contributions: one activity, explanation, misconception or connection

1. Copy a template from `contrib/templates/` (`activity.json`, `explanation.json`, `misconception.json` or `connection.json`). Filled examples are in `examples/contributions/` and `examples/activities/`.
2. Find topic IDs with the explorer (`explorer/index.html`) or `python3 examples/quickstart.py "your question"`.
3. Run `python3 tools/validate_contribution.py your-file.json --preview` and fix what it reports. It works offline.
4. Send the file with a sentence on why it helps. For a connection, give the reason and a countercase: when could a learner manage without it? A “needed” link must hold for nearly every learner.

Contributions describe activities and ideas, never children: no names, contact details or results. Say what is original and what is adapted, from where and under which licence. A maintainer regenerates derived files and runs the full checks; passing the validator does not mean a contribution will be merged.

## New topics and larger changes


Search the complete existing claims before proposing a topic. One topic represents one assessable concept or operation; a new application, grade or tool name alone does not justify another node. Preserve IDs and unaffected records. Explain the evidence, countercase, transfer and reason for each prerequisite.

Keep new authoring within primary scope through age 12 unless explicitly agreed. Proposed teaching ages do not establish statutory alignment. Read official source meaning before mapping a curriculum code. Record component coverage, remaining requirements and explicit assessment exclusions; never convert an unmapped claim into a claim that every curriculum omits it.

Author scoped associations in `data/curriculum-alignments.json`. Flat ages and standards are derived compatibility fields. Keep canonical v2 research, stable activity/citation IDs, original authorship and evidence limits. Follow PROVENANCE.md; no restricted curriculum text, learner records or downloaded source papers.

For graph regeneration and the full curation suite, use the pinned upstream authoring tools linked in UPSTREAM.json. Those tools are not redistributed here. This release includes standalone schema, integrity and preservation checks; these do not regenerate derived artifacts. Refresh the release inventory with `python3 tools/refresh_manifest.py` after authorized edits, then run the checks in README.md and rebuild the archive. Never refresh a manifest merely to hide an unexplained mismatch.

Database contributions use ODbL 1.0; authored content uses CC BY-SA 4.0; original Python tools use MIT. State borrowed material and its license. Upstream collaboration is welcome but no endorsement or acceptance is implied by publication here.
