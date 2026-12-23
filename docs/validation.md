# Release validation

## Candidate 0.1.0-rc.10 — prepared 22 December 2026

The screen field marks explicit digital cues, not a requirement. This text heuristic is separate from the starting activity filter. Checks cover missing files, optional and negated references, and subject-specific language. Empty-search checks cover the address bar, Share, reload and subsequent navigation.

## Candidate 0.1.0-rc.9 — prepared 22 December 2026

Selection checks cover all six guides without a recommended start, including resource warnings. Local browser checks compare the picker, printed guide and reopened shared URL. The source teaching records are unchanged.

## Candidate 0.1.0-rc.8 — prepared 22 December 2026

Guide routing checks distinguish topic anchors from the surrounding guide, preserve modified clicks and cover other controls. Local browser checks exercise real clicks with intercepted print and sharing APIs. No teaching records changed.

## Candidate 0.1.0-rc.7 — prepared 22 December 2026

Rendering checks exercise every default and selectable activity. They verify that mixed teacher material stays on the adult side and prediction notes print without expanding a disclosure. Tests cover all four Air Resistance prompts and reference IDs with 4,300, 4,301 and 6,000 digit integers. Source teaching records remain unchanged. The learner sheet is designed for adult-led use. Subject prompts are shared unless a specific activity has its own question.

## Candidate 0.1.0-rc.6 — prepared 22 December 2026

The rendering test checks every guide for internal draft notes and verifies that prediction guidance stays in the adult section. The contribution test starts with a complete activity and checks durations of 4,300, 4,301 and 6,000 digits. The earlier limits on learner testing and release approval remain.

## Candidate 0.1.0-rc.5 — prepared 22 December 2026

Not yet published. Repeats every rc.4 check below on the same graph data. New checks, each seen to fail on the code before its fix: twenty-two kinds of blank text in every text field of a full record of each kind, every character in Unicode's list of those drawn as nothing, half characters in every text field, and a 6,000-digit number. Mongolian text and Han text with variation selectors still pass unchanged. The checker was also run on Python 3.12 as well as 3.9.

The rc.3 limits still apply.

## Candidate 0.1.0-rc.4 — prepared 22 December 2026

Not yet published. Repeats every rc.3 check below on the same graph data, plus checks for blank text in contributions, written first and seen to fail on rc.3: thirteen kinds of blank text in every text field of a full record of each kind, the messages from the real command, and text in other alphabets and with ordinary spacing, which still passes.

A schema tool on its own is slightly more lenient than the checker: it rejects spaces, but not text made only of zero-width characters.

The rc.3 limits still apply.

## Candidate 0.1.0-rc.3 — prepared 22 December 2026

Not yet published. Repeats every rc.2 check below on the same graph data, plus checks for the two fixes in the changelog, each written first and seen to fail on rc.2:

- **Search:** shared Python and JavaScript cases for the bike question, natural variants (bicycle, scooter, car, sled, pedalling, brakes), Earth science controls, and a small synthetic index that tests the ranking rule on its own. Every topic is still found by its own name.
- **Contribution checker:** wrong values are placed at every position in the example activity, and an extra field in every object. Nothing the JSON Schema rejects gets through, and nothing stops the checker with an error. The eight problems in the broken example are unchanged.

The rc.2 limits still apply.

## Candidate 0.1.0-rc.2 — prepared 21 December 2026

Not yet published. Local checks on macOS with Python 3.9.6 and Node 26:

- **Data:** 1,928 topics, 4,053 dependencies and 1,928 teaching records. The release checker passes: schemas, references, prerequisite DAG, manifest checksums and counts, topic bindings, historical source hashes and the public boundary. The Sparks extension check confirms every original Marble topic, teaching claim and inherited connection is unchanged apart from the reviewed additions. Seeded tamperings are rejected by both checks: edited inherited reason or topic, dropped new link, cycle, dangling prerequisite.
- **Explorer toolkit:** search cases shared by Python and JavaScript; every topic has a printable guide; related ideas never repeat a topic’s own prerequisites. Rendered checks cover desktop, phone, keyboard, no-WebGL, reduced motion and Letter and A4 printing.
- **Developer examples:** both quick starts print the same expected output, from any folder and from the extracted archive. The fictional activity passes the checker and the JSON Schema. The broken example and seeded mistakes fail with the field and the fix. The embed page opens from disk with only local requests.
- **Archive:** two builds and a build from a fresh clone are byte-identical. The archive folder and file dates come from the manifest. After extraction, all checks above pass from the archive alone.

Limits: no hosted CI run, no learner-efficacy testing and no new formal standards coverage. The seven proposed links for the energy-reserve concept are recorded for review and are not yet confirmed by CK.

## Earlier candidate 0.1.0-rc.1

Candidate: **0.1.0-rc.1**, prepared 24 November 2026. Local validation used Python 3.9.6 with jsonschema 4.25.1 and the pinned upstream Node authoring toolchain. GitHub Actions is configured for Python 3.12; the workflow checks each public push; consult the repository Actions history for hosted results.

## Completed checks

- Pinned baseline and extended authoring dataset each pass all **577 upstream tests** (`node --test --test-concurrency=2 scripts/*.test.mjs`).
- Upstream alignment generation, graph validation and generated-artifact check pass. Final counts: **1,922 topics, 4,023 dependencies, 8,721 standards, 177 clusters, 1,922 canonical teaching records**.
- Standalone release checker validates JSON schemas, references, the prerequisite DAG, manifest checksums/counts, topic/schema bindings, historical source hashes and the public boundary.
- Nine regression checks cover the real graph and reject duplicate IDs, dangling prerequisites, cycles, missing activity citations, restricted curriculum wording, wrong counts, tampered files, unlisted files and product-only files.
- Semantic preservation verifies all 1,912 original topic and teaching records and original alignment/dependency arrays, plus exact agreement between the new authored delta and the complete dataset.
- The final archive is checked after extraction; its contents match the release inventory. Repeated archive generation is byte-identical.

## Interpretation and limits

The source review establishes bounded technical support and selected curriculum relationships. It does not validate learner efficacy, proposed ages, all inherited source flags, or every inherited curriculum association. No learner study is required for this release. The eight historical computing supplements retain their original evidence limits and are not active canonical records.

The distribution is a data/content release with original validation tools; upstream applications and authoring scripts are excluded. Local technical checks are complete. The subsequent license review identified an outstanding third-party trademark question; see [reuse and licensing](reuse-and-licensing.md). Public hosting, download links, and hosted CI remain publication actions.

## Next update: local validation scope

The approved update contains 1,927 topics, 4,046 dependencies and 1,927 teaching records. The earlier checks above describe the original candidate. Current validation reruns release schemas, graph integrity, pinned-claim preservation and the release regression suite. The dependency preservation check reconstructs the baseline using the explicit approved connection review; it rejects changes outside that delta. This does not establish learner efficacy or new formal standards coverage.

Local checks passed on 24 November 2026: release schema/inventory/binding/integrity checks; preservation of all original topic and teaching claims; release unit suite. Negative preservation checks rejected an unapproved inherited reason edit, a missing approved edge and a reverted approved reversal. The authoring explorer check also passed for full and subset graphs. No hosted CI or learner-efficacy testing was run before this repository update.
