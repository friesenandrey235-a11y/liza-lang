import json
import sys

parts = json.load(sys.stdin).split(";")
vertices = parts[0].split()
edges = []
for number, raw in enumerate(parts[1:], 1):
    pair = raw.split()
    if len(pair) != 2 or not set(pair).issubset(vertices):
        sys.exit(f"Недопустимое ребро №{number}")
    edges.append(pair)
json.dump({"vertices": vertices, "edges": edges}, sys.stdout)
