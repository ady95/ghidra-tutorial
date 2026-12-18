#!/usr/bin/env python3
"""Draw a call graph from an export_analysis.py output folder.

Reads only functions.json and calls.csv from the export folder (Ghidra is not
run) and writes callgraph.dot, callgraph.svg (via /usr/bin/dot) and
callgraph.mmd (Mermaid flowchart) into the same folder.

Usage: python callgraph.py <export folder> [--root FUNCTION_NAME]
"""

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

DOT_BIN = "/usr/bin/dot"


def load_functions(folder):
    with open(os.path.join(folder, "functions.json"), encoding="utf-8") as f:
        return json.load(f)


def load_calls(folder):
    with open(os.path.join(folder, "calls.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build_nodes(functions):
    """Return (node_of_entry, nodes).

    node_of_entry maps every function entry to a node id; nodes maps a node id
    to {"name", "external", "entries"}.  A PLT thunk and the external function
    of the same name share one node (thunk_target holds the name only).
    """
    external_by_name = {}
    for fn in functions:
        if fn["kind"] == "external":
            external_by_name.setdefault(fn["name"], fn["entry"])

    node_of_entry = {}
    nodes = {}

    def add(node_id, name, external, entry):
        node = nodes.setdefault(node_id, {"name": name, "external": external, "entries": []})
        node["entries"].append(entry)
        node_of_entry[entry] = node_id

    for fn in functions:
        entry, name, kind = fn["entry"], fn["name"], fn["kind"]
        if kind == "plt_thunk":
            target = fn.get("thunk_target") or name
            ext_entry = external_by_name.get(target)
            add(ext_entry or entry, target, True, entry)
        elif kind == "external":
            add(entry, name, True, entry)
        else:
            add(entry, name, False, entry)
    return node_of_entry, nodes


def build_edges(calls, node_of_entry, nodes):
    """Count call sites per (caller node, callee node) pair."""
    edges = Counter()
    for row in calls:
        ids = []
        for entry, name in ((row["caller_entry"], row["caller"]), (row["callee_entry"], row["callee"])):
            node_id = node_of_entry.get(entry)
            if node_id is None:  # referenced in calls.csv but missing from functions.json
                node_id = entry
                nodes.setdefault(node_id, {"name": name, "external": entry.startswith("EXTERNAL:"),
                                           "entries": [entry]})
                node_of_entry[entry] = node_id
            ids.append(node_id)
        edges[tuple(ids)] += 1
    return edges


def reachable(root_ids, edges):
    succ = defaultdict(set)
    for a, b in edges:
        succ[a].add(b)
    seen, stack = set(root_ids), list(root_ids)
    while stack:
        for nxt in succ[stack.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def longest_paths(root_id, edges):
    """All longest simple call paths starting at root_id."""
    succ = defaultdict(list)
    for a, b in sorted(edges):
        succ[a].append(b)
    best = [[root_id]]

    def dfs(path, on_path):
        extended = False
        for nxt in succ[path[-1]]:
            if nxt in on_path:
                continue
            extended = True
            on_path.add(nxt)
            path.append(nxt)
            dfs(path, on_path)
            path.pop()
            on_path.discard(nxt)
        if not extended:
            if len(path) > len(best[0]):
                best[:] = [list(path)]
            elif len(path) == len(best[0]) and path != best[0]:
                best.append(list(path))

    dfs([root_id], {root_id})
    return best


def dot_quote(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def write_dot(path, nodes, edges, root_ids):
    lines = [
        "digraph callgraph {",
        "  rankdir=LR;",
        '  node [fontname="Helvetica", fontsize=11];',
        '  edge [fontname="Helvetica", fontsize=9];',
        "  subgraph cluster_legend {",
        '    label="legend"; fontsize=10; style=dashed;',
        '    legend_internal [label="internal", shape=box, style="filled,rounded", fillcolor="#cfe2ff", color="#3d6eb4"];',
        '    legend_external [label="external (library)", shape=ellipse, style=filled, fillcolor="#ffe0b2", color="#c77700"];',
        "  }",
    ]
    for node_id in sorted(nodes, key=lambda n: (nodes[n]["external"], nodes[n]["name"])):
        node = nodes[node_id]
        if node["external"]:
            attrs = 'shape=ellipse, style=filled, fillcolor="#ffe0b2", color="#c77700"'
        else:
            attrs = 'shape=box, style="filled,rounded", fillcolor="#cfe2ff", color="#3d6eb4"'
        if node_id in root_ids:
            attrs += ", penwidth=3"
        lines.append(f"  {dot_quote(node_id)} [label={dot_quote(node['name'])}, {attrs}];")
    for (a, b), count in sorted(edges.items()):
        label = f" [label={dot_quote(count)}]" if count > 1 else ""
        lines.append(f"  {dot_quote(a)} -> {dot_quote(b)}{label};")
    lines.append("}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def mermaid_label(text):
    # Mermaid quoted labels cannot contain a raw double quote.
    return '"' + str(text).replace('"', "#quot;") + '"'


def write_mermaid(path, nodes, edges, root_ids):
    mid = {}
    for i, node_id in enumerate(sorted(nodes, key=lambda n: (nodes[n]["external"], nodes[n]["name"]))):
        mid[node_id] = f"n{i}_" + re.sub(r"\W", "_", nodes[node_id]["name"])[:40]
    lines = [
        "flowchart LR",
        "  classDef internal fill:#cfe2ff,stroke:#3d6eb4,color:#000",
        "  classDef external fill:#ffe0b2,stroke:#c77700,color:#000",
        "  classDef root stroke-width:3px",
    ]
    for node_id, m in mid.items():
        node = nodes[node_id]
        if node["external"]:
            lines.append(f"  {m}([{mermaid_label(node['name'])}]):::external")
        else:
            lines.append(f"  {m}[{mermaid_label(node['name'])}]:::internal")
    for (a, b), count in sorted(edges.items()):
        arrow = f"-->|{count}|" if count > 1 else "-->"
        lines.append(f"  {mid[a]} {arrow} {mid[b]}")
    for node_id in sorted(root_ids):
        lines.append(f"  class {mid[node_id]} root")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Draw a call graph from export_analysis.py output.")
    parser.add_argument("folder", help="export folder containing functions.json and calls.csv")
    parser.add_argument("--root", help="draw only functions reachable by calls from this function")
    args = parser.parse_args()

    functions = load_functions(args.folder)
    calls = load_calls(args.folder)
    node_of_entry, nodes = build_nodes(functions)
    edges = build_edges(calls, node_of_entry, nodes)

    root_ids = set()
    if args.root:
        root_ids = {n for n, node in nodes.items() if node["name"] == args.root}
        if not root_ids:
            sys.exit(f"error: function {args.root!r} not found in functions.json")
        keep = reachable(root_ids, edges)
        nodes = {n: v for n, v in nodes.items() if n in keep}
        edges = Counter({e: c for e, c in edges.items() if e[0] in keep and e[1] in keep})

    dot_path = os.path.join(args.folder, "callgraph.dot")
    svg_path = os.path.join(args.folder, "callgraph.svg")
    mmd_path = os.path.join(args.folder, "callgraph.mmd")
    write_dot(dot_path, nodes, edges, root_ids)
    write_mermaid(mmd_path, nodes, edges, root_ids)

    result = subprocess.run([DOT_BIN, "-Tsvg", dot_path, "-o", svg_path], capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"error: dot failed ({result.returncode}): {result.stderr.strip()}")

    n_internal = sum(not v["external"] for v in nodes.values())
    print(f"nodes: {len(nodes)} ({n_internal} internal, {len(nodes) - n_internal} external), "
          f"edges: {len(edges)}, call sites: {sum(edges.values())}")

    callers = defaultdict(set)
    for a, b in edges:
        callers[b].add(a)
    if callers:
        top = max(len(s) for s in callers.values())
        names = sorted(nodes[n]["name"] for n, s in callers.items() if len(s) == top)
        print(f"called by the most functions ({top} callers): {', '.join(names)}")
    for root_id in sorted(root_ids):
        paths = longest_paths(root_id, edges)
        print(f"deepest call path from {nodes[root_id]['name']} ({len(paths[0]) - 1} calls):")
        for p in paths:
            print("  " + " -> ".join(nodes[n]["name"] for n in p))
    for p in (dot_path, svg_path, mmd_path):
        print(f"wrote {p}")


if __name__ == "__main__":
    main()
