# Changelog

## 0.1.0-rc.10 — local candidate prepared 22 December 2026

Guide warnings distinguish missing files from digital instructions. Starting activities are unchanged. A search with no matches preserves the visible topic and activity when the page reloads.

## 0.1.0-rc.9 — local candidate prepared 22 December 2026

Guides without a recommended starting activity open in Discussion. Choose an activity or return to Discussion, even with a single activity. Shared links omit unknown activity IDs and IDs from other topics.

## 0.1.0-rc.8 — local candidate prepared 22 December 2026

Only topic links switch guides. Print, Share and ordinary links now keep their own actions. Share resolves relative links to complete URLs for the selected activity.

## 0.1.0-rc.7 — local candidate prepared 22 December 2026

The first page is now a learner response sheet for a guided activity. An adult introduces the selected task using the full instructions on the following pages. Those pages include the original steps, assessment questions, prompts and prediction guidance, including in print. Air Resistance & Friction has four distinct questions. Existing activity IDs stay reserved even when an unrelated integer in a reference record exceeds Python’s conversion limit.

## 0.1.0-rc.6 — local candidate prepared 22 December 2026

Teaching guides put prediction guidance in the adult section. Five stale review notes were removed from Sparks additions. The contribution checker limits whole numbers to 4,300 digits across Python versions, subject to stricter interpreter limits.

## 0.1.0-rc.5 — candidate prepared 22 December 2026 (not yet published)

Fixes to the contribution checker in the unpublished rc.4 after a third independent review. The topics, connections and teaching records are the same.

- `tools/validate_contribution.py` also treats text as empty when it holds only variation selectors (including the supplementary and Mongolian ones) or any other character Unicode says to draw as nothing. The same characters inside visible text are kept.
- Half of a character, such as a cut-off emoji, is reported with its field. It used to pass, though it cannot be saved as UTF-8.
- A number with thousands of digits is explained. It used to crash the checker on Python 3.11 and later.

## 0.1.0-rc.4 — candidate prepared 22 December 2026 (not yet published)

One fix to the unpublished rc.3 after a second independent review. The topics, connections and teaching records are the same.

- `tools/validate_contribution.py` treats text made only of spaces, tabs, line breaks or invisible characters as empty, in every required field of all four contribution kinds, including source titles and claims. It names the exact field and says what to write there. Ordinary spacing and line breaks inside text are kept. The activity schema now asks for at least one visible character in the same fields.

## 0.1.0-rc.3 — candidate prepared 22 December 2026 (not yet published)

Fixes to the unpublished rc.2 after an independent review. The topics, connections and teaching records are the same.

- Search no longer lets one shared word in a topic's name outrank a topic that answers the whole question. “What slows my bike down?” now opens Air Resistance & Friction instead of Fast & Slow Earth Changes. Everyday phrases were added for that topic, and a reviewed phrase counts only when all its words are in the search.
- `tools/validate_contribution.py` rejects fields that are not part of the format at any depth, including learner names or scores inside `task`, and reports a value of the wrong kind with its exact field instead of stopping with an error.

## 0.1.0-rc.2 — candidate prepared 21 December 2026 (not yet published)

- Added one concept and teaching record: planning a limited energy supply with a reserve (`mt_e7179efcfaac8fe2`), with seven proposed prerequisite links (two required, five helpful) recorded for review in `extensions/sparks/connection-review.json`. One previously unconnected topic, energy resources and limited supplies, is now linked as helpful background.
- Added one activity, “Known spot or moving target”, to the Sparks record for sensing and acting in physical control systems.
- Added an offline explorer toolkit (`explorer/`): search across every topic, including unconnected ones, and a printable teaching guide for each topic, with matching JavaScript and Python helpers. Topics with no recorded next step suggest related ideas that build on the same background. Hosts can embed the explorer (`examples/embed.html`) and add their own content to each guide (`onGuide`).
- Added offline Python and JavaScript quick starts with expected output, a one-file activity format (`schema/sparks-activity-1.schema.json`) with a fictional example, contribution templates and `tools/validate_contribution.py`, which checks one activity, explanation, misconception or connection change and says how to fix each problem.
- Archives now take their folder name and file dates from the release manifest instead of a fixed `0.1.0-rc.1` prefix.
- Totals: 1,928 topics, 4,053 connections, 1,928 teaching records and 16 Sparks concepts. Original Marble topic and teaching claims and inherited connections are unchanged.

## Repository update — 24 November 2026

- Added five concepts and teaching records: shape and floating, practical compass use, sound/rest durations, French sentence listening and French decoding.
- Added 23 soft connections and corrected seven inherited directions; confidence and counterarguments are retained in `extensions/sparks/connection-review.json`.
- Totals: 1,927 topics, 4,046 connections, 1,927 teaching records and 15 Sparks concepts.
- Added five global age-only contexts; no formal standards links. Original topic and teaching claims and the existing curriculum catalogue are unchanged.
- This update is available on main; the v0.1.0-rc.1 tag retains the earlier release.

## 0.1.0-rc.1 — 24 November 2026

- Added ten bounded concepts and canonical teaching records: density, displacement, buoyancy, hydrostatic pressure, physical control, feedback, simple-machine force/travel, static tipping, contact pressure and solar-panel orientation.
- Added twenty-one reasoned prerequisite edges and ten proposed primary-age contexts. No new standards links are asserted.
- Retained all 1,912 original topic and teaching records, original dependencies and scoped curriculum mappings. New centralities remain null/uncomputed.
- Reused the existing six-simple-machine recognition topic rather than duplicating it.
- Preserved eight earlier computing research records as historical supplements, without replacing canonical guidance.
- Added source-specific curriculum relationship notes and reusable release checks.

Origin: Marble commit `acac33d2a23bef7d60c462da2cd8ef124c7faa2a`. Original upstream changes remain available in that repository's changelog. No topic retirements or consumer mastery migrations are introduced by this release.

## Documentation/license review — 24 November 2026

Clarified third-party rights exceptions, corrected the Common Core notice, distinguished schema structure from software licensing, and identified the outstanding commercial trademark review question. Graph records are unchanged.

## Public edition — 24 November 2026

Omitted 3,268 standard-text payloads from the curriculum catalogue, retaining all identifiers and topic links. Updated source-rights disclosures for publication. All learning topics, prerequisites and teaching records remain unchanged. Includes the US educator guide and ten scoped editorial relationships.
