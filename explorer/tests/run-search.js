// SPDX-License-Identifier: MIT
// Prints search results for a JSON list of [query, options] pairs, for comparison with the Python toolkit.
// Usage: node explorer/tests/run-search.js queries.json
const path = require('path');
const SparksGraph = require('../sparks-graph.js');
const graph = SparksGraph.openFolder(path.join(__dirname, '..', 'data'));
const sorted = (o) => (Array.isArray(o) ? o.map(sorted) : o && typeof o === 'object' ? Object.fromEntries(Object.keys(o).sort().map((k) => [k, sorted(o[k])])) : o);
const queries = require(path.resolve(process.argv[2]));
process.stdout.write(JSON.stringify(sorted(queries.map(([q, opts]) => graph.search(q, opts || {})))));
