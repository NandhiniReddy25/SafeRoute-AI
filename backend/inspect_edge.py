import networkx as nx

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

G = nx.read_graphml(GRAPH_FILE, node_type=int)

print("=" * 70)
print("EDGE DATA INSPECTION")
print("=" * 70)

count = 0

for u, v, key, data in G.edges(keys=True, data=True):
    print("\nSource node :", u)
    print("Target node :", v)
    print("Edge key    :", key)

    print("\nAll edge attributes:")
    for attribute, value in data.items():
        print(f"  {attribute}: {value!r}  | type = {type(value).__name__}")

    count += 1

    if count >= 5:
        break

print("\n" + "=" * 70)