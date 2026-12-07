"""
SafeRoute AI
Exact Point-to-Point Router

Routes between exact snapped positions while respecting
directed / one-way road restrictions.
"""

import networkx as nx


# ============================================================
# CONSTANTS
# ============================================================

RISK_FACTOR = 3.0


# ============================================================
# BASIC HELPERS
# ============================================================

def safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def clamp_fraction(value):
    return max(0.0, min(1.0, safe_float(value, 0.0)))


def get_edge_weight(data, weight):
    if data is None:
        return 0.0

    value = data.get(weight)

    if value is not None:
        return safe_float(value, 0.0)

    if weight == "length":
        return safe_float(data.get("length"), 0.0)

    if weight == "travel_time":
        return safe_float(data.get("travel_time"), 0.0)

    if weight == "risk_weight":
        return safe_float(data.get("risk_weight"), 0.0)

    return safe_float(
        data.get("length"),
        0.0
    )


# ============================================================
# EDGE HELPERS
# ============================================================

def get_best_parallel_edge(graph, u, v, weight):
    """
    Return the lowest-weight edge between u and v.
    """

    if not graph.has_edge(u, v):
        return None

    collection = graph.get_edge_data(u, v)

    if not collection:
        return None

    if not graph.is_multigraph():
        return 0, dict(collection)

    best_key = None
    best_data = None
    best_value = float("inf")

    for key, data in collection.items():

        value = get_edge_weight(
            data,
            weight
        )

        if value < best_value:
            best_value = value
            best_key = key
            best_data = data

    if best_data is None:
        return None

    return best_key, dict(best_data)


def get_exact_snapped_edge(graph, snap, weight):
    """
    Return the exact snapped edge whenever possible.
    """

    if snap is None:
        return None

    try:
        u = int(snap["u"])
        v = int(snap["v"])
    except (KeyError, TypeError, ValueError):
        return None

    if not graph.has_edge(u, v):
        return None

    collection = graph.get_edge_data(u, v)

    if not collection:
        return None

    if not graph.is_multigraph():
        return 0, dict(collection)

    snapped_key = snap.get("key")

    if snapped_key is not None:

        if snapped_key in collection:
            return (
                snapped_key,
                dict(collection[snapped_key])
            )

        try:
            key_int = int(snapped_key)

            if key_int in collection:
                return (
                    key_int,
                    dict(collection[key_int])
                )
        except (TypeError, ValueError):
            pass

        key_string = str(snapped_key)

        if key_string in collection:
            return (
                key_string,
                dict(collection[key_string])
            )

    return get_best_parallel_edge(
        graph,
        u,
        v,
        weight
    )


# ============================================================
# PARTIAL EDGE
# ============================================================

def create_partial_edge_data(original_data, fraction):

    fraction = clamp_fraction(fraction)

    data = dict(original_data)

    length = safe_float(
        original_data.get("length"),
        0.0
    )

    travel_time = safe_float(
        original_data.get("travel_time"),
        0.0
    )

    risk_weight = safe_float(
        original_data.get("risk_weight"),
        0.0
    )

    risk = safe_float(
        original_data.get(
            "accident_risk_score",
            original_data.get(
                "risk_score",
                0.0
            )
        ),
        0.0
    )

    data["length"] = length * fraction
    data["travel_time"] = travel_time * fraction
    data["risk_weight"] = risk_weight * fraction
    data["distance_weight"] = length * fraction
    data["accident_risk_score"] = risk * fraction

    return data


# ============================================================
# SOURCE CANDIDATES
# ============================================================

def build_source_candidates(graph, snap, weight):

    if snap is None:
        return []

    try:
        u = int(snap["u"])
        v = int(snap["v"])
    except (KeyError, TypeError, ValueError):
        return []

    fraction = clamp_fraction(
        snap.get("fraction", 0.0)
    )

    candidates = []

    # --------------------------------------------------------
    # Forward: source -> v
    # --------------------------------------------------------

    exact_edge = get_exact_snapped_edge(
        graph,
        snap,
        weight
    )

    if exact_edge is not None:

        key, data = exact_edge

        candidates.append({
            "u": u,
            "v": v,
            "key": key,
            "remaining_fraction": 1.0 - fraction,
            "data": dict(data),
            "direction": "forward"
        })

    # --------------------------------------------------------
    # Reverse: source -> u
    #
    # Only if the reverse directed edge exists.
    # --------------------------------------------------------

    if graph.has_edge(v, u):

        reverse = get_best_parallel_edge(
            graph,
            v,
            u,
            weight
        )

        if reverse is not None:

            reverse_key, reverse_data = reverse

            candidates.append({
                "u": v,
                "v": u,
                "key": reverse_key,
                "remaining_fraction": fraction,
                "data": dict(reverse_data),
                "direction": "reverse"
            })

    return candidates


# ============================================================
# DESTINATION CANDIDATES
# ============================================================

def build_destination_candidates(graph, snap, weight):

    if snap is None:
        return []

    try:
        u = int(snap["u"])
        v = int(snap["v"])
    except (KeyError, TypeError, ValueError):
        return []

    fraction = clamp_fraction(
        snap.get("fraction", 0.0)
    )

    candidates = []

    # --------------------------------------------------------
    # Forward arrival:
    #
    # u -> destination
    # --------------------------------------------------------

    exact_edge = get_exact_snapped_edge(
        graph,
        snap,
        weight
    )

    if exact_edge is not None:

        key, data = exact_edge

        candidates.append({
            "start_node": u,
            "end_node": v,
            "key": key,
            "arrival_fraction": fraction,
            "data": dict(data),
            "direction": "forward"
        })

    # --------------------------------------------------------
    # Reverse arrival:
    #
    # v -> destination
    #
    # Only if v -> u exists.
    # --------------------------------------------------------

    if graph.has_edge(v, u):

        reverse = get_best_parallel_edge(
            graph,
            v,
            u,
            weight
        )

        if reverse is not None:

            reverse_key, reverse_data = reverse

            candidates.append({
                "start_node": v,
                "end_node": u,
                "key": reverse_key,
                "arrival_fraction": 1.0 - fraction,
                "data": dict(reverse_data),
                "direction": "reverse"
            })

    return candidates


# ============================================================
# SAME EDGE
# ============================================================

def try_direct_same_edge_route(
    source_snap,
    destination_snap,
    source_candidates,
    weight
):

    if source_snap is None or destination_snap is None:
        return None

    su = int(source_snap["u"])
    sv = int(source_snap["v"])

    du = int(destination_snap["u"])
    dv = int(destination_snap["v"])

    sf = clamp_fraction(
        source_snap.get("fraction", 0.0)
    )

    df = clamp_fraction(
        destination_snap.get("fraction", 0.0)
    )

    # Forward
    if (
        su == du
        and sv == dv
        and df >= sf
    ):

        for candidate in source_candidates:

            if candidate["direction"] != "forward":
                continue

            data = dict(candidate["data"])

            partial = create_partial_edge_data(
                data,
                df - sf
            )

            distance = safe_float(
                partial.get("length"),
                0.0
            )

            return {
                "path": [],
                "partial_source": 0.0,
                "partial_destination": 0.0,
                "graph_distance_m": distance,
                "total_weight": get_edge_weight(
                    partial,
                    weight
                ),
                "direct_same_edge": True,
                "direct_distance_m": distance,
                "source_edge": (su, sv),
                "destination_edge": (du, dv),
                "source_edge_key": candidate["key"],
                "destination_edge_key": candidate["key"],
                "source_direction": "forward",
                "destination_direction": "forward",
                "network_distance_m": 0.0,
                "network_weight": 0.0,
                "source_partial_data": partial,
                "destination_partial_data": {}
            }

    # Reverse
    if (
        su == du
        and sv == dv
        and sf >= df
    ):

        for candidate in source_candidates:

            if candidate["direction"] != "reverse":
                continue

            data = dict(candidate["data"])

            partial = create_partial_edge_data(
                data,
                sf - df
            )

            distance = safe_float(
                partial.get("length"),
                0.0
            )

            return {
                "path": [],
                "partial_source": 0.0,
                "partial_destination": 0.0,
                "graph_distance_m": distance,
                "total_weight": get_edge_weight(
                    partial,
                    weight
                ),
                "direct_same_edge": True,
                "direct_distance_m": distance,
                "source_edge": (sv, su),
                "destination_edge": (dv, du),
                "source_edge_key": candidate["key"],
                "destination_edge_key": candidate["key"],
                "source_direction": "reverse",
                "destination_direction": "reverse",
                "network_distance_m": 0.0,
                "network_weight": 0.0,
                "source_partial_data": partial,
                "destination_partial_data": {}
            }

    return None


# ============================================================
# ROUTE EDGE
# ============================================================

def get_route_edge_data(graph, u, v, weight):

    return get_best_parallel_edge(
        graph,
        u,
        v,
        weight
    )


def calculate_path_total(graph, path, weight):

    total_weight = 0.0
    total_distance = 0.0
    edge_records = []

    for a, b in zip(path[:-1], path[1:]):

        result = get_route_edge_data(
            graph,
            a,
            b,
            weight
        )

        if result is None:
            continue

        key, data = result

        distance = safe_float(
            data.get("length"),
            0.0
        )

        edge_weight = get_edge_weight(
            data,
            weight
        )

        total_distance += distance
        total_weight += edge_weight

        edge_records.append({
            "u": a,
            "v": b,
            "key": key,
            "data": data
        })

    return (
        total_distance,
        total_weight,
        edge_records
    )


# ============================================================
# EXACT ROUTE
# ============================================================

def exact_route(
    graph,
    source_snap,
    destination_snap,
    weight="length"
):

    if graph is None:
        raise RuntimeError(
            "Routing graph is not available."
        )

    if source_snap is None:
        raise RuntimeError(
            "Source road could not be identified."
        )

    if destination_snap is None:
        raise RuntimeError(
            "Destination road could not be identified."
        )

    print()
    print("=" * 70)
    print("EXACT ROUTER")
    print("=" * 70)

    print(
        "Source snap:",
        source_snap
    )

    print(
        "Destination snap:",
        destination_snap
    )

    source_candidates = build_source_candidates(
        graph,
        source_snap,
        weight
    )

    destination_candidates = build_destination_candidates(
        graph,
        destination_snap,
        weight
    )

    print(
        "Source candidates:",
        len(source_candidates)
    )

    for c in source_candidates:
        print(
            " SOURCE:",
            c["u"],
            "->",
            c["v"],
            c["direction"],
            "remaining:",
            round(
                c["remaining_fraction"],
                4
            )
        )

    print(
        "Destination candidates:",
        len(destination_candidates)
    )

    for c in destination_candidates:
        print(
            " TARGET:",
            c["start_node"],
            "-> destination",
            c["direction"],
            "arrival:",
            round(
                c["arrival_fraction"],
                4
            )
        )

    if not source_candidates:
        raise RuntimeError(
            "The selected source road has no usable direction."
        )

    if not destination_candidates:
        raise RuntimeError(
            "The selected destination road has no usable direction."
        )

    # --------------------------------------------------------
    # Same-edge direct route
    # --------------------------------------------------------

    direct = try_direct_same_edge_route(
        source_snap,
        destination_snap,
        source_candidates,
        weight
    )

    if direct is not None:

        print(
            "DIRECT SAME-EDGE ROUTE FOUND:",
            direct["direct_distance_m"],
            "m"
        )

        return direct

    # --------------------------------------------------------
    # Test every combination
    # --------------------------------------------------------

    best_result = None
    best_weight = float("inf")

    tested = 0

    for source in source_candidates:

        for destination in destination_candidates:

            tested += 1

            source_node = source["v"]

            destination_node = destination["start_node"]

            print()
            print(
                "TEST:",
                source["u"],
                "->",
                source_node,
                "TO",
                destination_node,
                "-> destination"
            )

            try:

                path_exists = nx.has_path(
                    graph,
                    source_node,
                    destination_node
                )

            except (
                nx.NetworkXError,
                nx.NodeNotFound
            ):

                path_exists = False

            print(
                " Directed path:",
                path_exists
            )

            if not path_exists:
                continue

            try:

                path = nx.shortest_path(
                    graph,
                    source_node,
                    destination_node,
                    weight=weight
                )

            except (
                nx.NetworkXNoPath,
                nx.NodeNotFound
            ):

                continue

            network_distance, network_weight, edges = (
                calculate_path_total(
                    graph,
                    path,
                    weight
                )
            )

            source_partial = create_partial_edge_data(
                source["data"],
                source["remaining_fraction"]
            )

            destination_partial = create_partial_edge_data(
                destination["data"],
                destination["arrival_fraction"]
            )

            source_distance = safe_float(
                source_partial.get("length"),
                0.0
            )

            destination_distance = safe_float(
                destination_partial.get("length"),
                0.0
            )

            total_distance = (
                source_distance
                +
                network_distance
                +
                destination_distance
            )

            total_weight = (
                get_edge_weight(
                    source_partial,
                    weight
                )
                +
                network_weight
                +
                get_edge_weight(
                    destination_partial,
                    weight
                )
            )

            print(
                " Distance:",
                round(total_distance, 2),
                "m"
            )

            print(
                " Weight:",
                round(total_weight, 4)
            )

            if total_weight < best_weight:

                best_weight = total_weight

                best_result = {
                    "path": list(path),

                    "partial_source":
                        source_distance,

                    "partial_destination":
                        destination_distance,

                    "graph_distance_m":
                        total_distance,

                    "total_weight":
                        total_weight,

                    "direct_same_edge":
                        False,

                    "direct_distance_m":
                        0.0,

                    "source_edge": (
                        source["u"],
                        source["v"]
                    ),

                    "destination_edge": (
                        destination["start_node"],
                        destination["end_node"]
                    ),

                    "source_edge_key":
                        source["key"],

                    "destination_edge_key":
                        destination["key"],

                    "source_direction":
                        source["direction"],

                    "destination_direction":
                        destination["direction"],

                    "network_distance_m":
                        network_distance,

                    "network_weight":
                        network_weight,

                    "source_partial_data":
                        source_partial,

                    "destination_partial_data":
                        destination_partial,

                    "network_edges":
                        edges
                }

    # --------------------------------------------------------
    # No route
    # --------------------------------------------------------

    if best_result is None:

        print()
    print("=" * 70)
    print("EXACT ROUTE FAILED - TRYING ENDPOINT FALLBACK")
    print("=" * 70)

    # --------------------------------------------------------
    # FALLBACK ROUTING
    #
    # Try every endpoint of the snapped source and
    # destination edges.
    #
    # This handles cases where the geographically closest
    # road edge cannot be used directly because of a
    # one-way restriction.
    # --------------------------------------------------------

    source_nodes = []

    destination_nodes = []

    try:
        su = int(source_snap["u"])
        sv = int(source_snap["v"])

        du = int(destination_snap["u"])
        dv = int(destination_snap["v"])

        source_nodes = list(
            dict.fromkeys([su, sv])
        )

        destination_nodes = list(
            dict.fromkeys([du, dv])
        )

    except Exception as error:

        print(
            "Fallback node extraction failed:",
            repr(error)
        )

    fallback_best = None
    fallback_weight = float("inf")

    for source_node in source_nodes:

        for destination_node in destination_nodes:

            print(
                "Fallback test:",
                source_node,
                "->",
                destination_node
            )

            try:

                path = nx.shortest_path(
                    graph,
                    source_node,
                    destination_node,
                    weight=weight
                )

            except (
                nx.NetworkXNoPath,
                nx.NodeNotFound
            ):

                continue

            (
                network_distance,
                network_weight,
                network_edges
            ) = calculate_path_total(
                graph,
                path,
                weight
            )

            if network_weight < fallback_weight:

                fallback_weight = network_weight

                fallback_best = {
                    "path": list(path),

                    "partial_source": 0.0,

                    "partial_destination": 0.0,

                    "graph_distance_m":
                        network_distance,

                    "total_weight":
                        network_weight,

                    "direct_same_edge":
                        False,

                    "direct_distance_m":
                        0.0,

                    "source_edge": (
                        source_node,
                        source_node
                    ),

                    "destination_edge": (
                        destination_node,
                        destination_node
                    ),

                    "source_edge_key":
                        None,

                    "destination_edge_key":
                        None,

                    "source_direction":
                        "fallback",

                    "destination_direction":
                        "fallback",

                    "network_distance_m":
                        network_distance,

                    "network_weight":
                        network_weight,

                    "source_partial_data":
                        {},

                    "destination_partial_data":
                        {},

                    "network_edges":
                        network_edges
                }

    if fallback_best is not None:

        print()
        print(
            "FALLBACK ROUTE FOUND"
        )

        print(
            "Distance:",
            round(
                fallback_best["graph_distance_m"],
                2
            ),
            "m"
        )

        print(
            "Nodes:",
            len(
                fallback_best["path"]
            )
        )

        print("=" * 70)

        return fallback_best

    print()
    print(
        "NO DIRECTED ROUTE FOUND EVEN WITH ENDPOINT FALLBACK"
    )

    print("=" * 70)

    raise RuntimeError(
        "No road-network route could be found between these locations."
    )

    # --------------------------------------------------------
    # Success
    # --------------------------------------------------------

    print()
    print("=" * 70)
    print("EXACT ROUTE FOUND")
    print("=" * 70)

    print(
        "Distance:",
        round(
            best_result["graph_distance_m"],
            2
        ),
        "m"
    )

    print(
        "Weight:",
        round(
            best_result["total_weight"],
            4
        )
    )

    print(
        "Source direction:",
        best_result["source_direction"]
    )

    print(
        "Destination direction:",
        best_result["destination_direction"]
    )

    print("=" * 70)

    return best_result