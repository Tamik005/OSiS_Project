"""Точный замкнутый обход целевых узлов методом Хелда — Карпа."""

from .graph import RouteError, WarehouseGraph


def route(graph: WarehouseGraph, depot: str, targets: list[str], optimize: bool = True) -> dict:
    # dict.fromkeys удаляет совпадающие узлы, сохраняя порядок первого появления.
    targets = list(dict.fromkeys(node for node in targets if node != depot))
    if len(targets) > 6:
        raise RouteError("Хелд — Карп поддерживает не более 6 целевых узлов")
    if optimize and targets:
        # state[(mask, last)] = (length, order indices)
        state = {(1 << i, i): (graph.length(depot, node), (i,)) for i, node in enumerate(targets)}
        for mask in range(1, 1 << len(targets)):
            for last in range(len(targets)):
                previous = state.get((mask, last))
                if previous is None:
                    continue
                for nxt in range(len(targets)):
                    if mask & (1 << nxt):
                        continue
                    key = (mask | (1 << nxt), nxt)
                    candidate = (previous[0] + graph.length(targets[last], targets[nxt]), previous[1] + (nxt,))
                    if key not in state or candidate < state[key]:
                        state[key] = candidate
        full = (1 << len(targets)) - 1
        _, order = min(
            (state[(full, i)][0] + graph.length(targets[i], depot), state[(full, i)][1])
            for i in range(len(targets))
        )
        targets = [targets[i] for i in order]

    visits = [depot, *targets, depot]
    path_nodes = [depot]
    distance = 0.0
    for start, end in zip(visits, visits[1:]):
        segment = graph.path(start, end)
        path_nodes.extend(segment[1:])
        distance += graph.length(start, end)
    return {
        "visit_order": visits,
        "path_nodes": path_nodes,
        "length_m": distance,
        "time_s": distance / graph.speed,
    }
