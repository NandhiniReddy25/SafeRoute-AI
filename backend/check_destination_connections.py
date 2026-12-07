import networkx as nx

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print("=" * 70)
print("DESTINATION EDGE CONNECTION CHECK")
print("=" * 70)

u = 3618949589
v = 3618947144
key = 0

print("\nDestination edge:")
print(f"From : {u}")
print(f"To   : {v}")
print(f"Key  : {key}")

print("\nEdge exists:", G.has_edge(u, v))

if G.has_edge(u, v):

    data = G.get_edge_data(u, v, key)

    print("\nEdge attributes:")

    for name, value in data.items():
        print(f"  {name}: {value}")

print("\nChecking node connectivity...")

print(f"Node {u} exists:", u in G.nodes)
print(f"Node {v} exists:", v in G.nodes)

print("\nOutgoing edges from destination edge nodes:")

print(f"\nNode {u}:")

for edge in list(G.out_edges(u, keys=True))[:10]:
    print(" ", edge)

print(f"\nNode {v}:")

for edge in list(G.out_edges(v, keys=True))[:10]:
    print(" ", edge)

print("\n" + "=" * 70)