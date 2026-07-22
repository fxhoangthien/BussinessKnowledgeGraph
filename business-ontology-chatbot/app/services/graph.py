from __future__ import annotations

import json
import re
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field

from app.schemas.chat import EntityCard, GraphSliceResponse, RelationCard


class GraphNode(BaseModel):
    id: str
    type: str
    label: str
    properties: dict[str, object] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    from_id: str = Field(alias="from")
    to_id: str = Field(alias="to")
    relation: str


@dataclass(frozen=True, slots=True)
class GraphContext:
    entities: list[EntityCard]
    relations: list[RelationCard]
    module_codes: set[str]


def _is_boundary(char: str) -> bool:
    return char == "" or not char.isalnum()


def _bounded_find(haystack: str, needle: str) -> int:
    if not needle:
        return -1
    start = 0
    while True:
        position = haystack.find(needle, start)
        if position < 0:
            return -1
        before = haystack[position - 1] if position > 0 else ""
        after_index = position + len(needle)
        after = haystack[after_index] if after_index < len(haystack) else ""
        if _is_boundary(before) and _is_boundary(after):
            return position
        start = position + 1


def _alias_variants(alias: str) -> set[str]:
    """Expand production aliases so short queries can resolve them."""

    base = alias.strip().casefold()
    if len(base) < 2:
        return set()
    variants = {base}
    no_year = re.sub(r"\s+\d{4}\b", "", base).strip()
    if len(no_year) >= 2:
        variants.add(no_year)
    # Only strip numeric document suffixes (NĐ 13/2023), not "IFRS / GAAP".
    no_slash = re.sub(r"/\d.*$", "", base).strip()
    if len(no_slash) >= 2:
        variants.add(no_slash)
    no_trailing_number = re.sub(r"\s+\d+(\.\d+)*$", "", base).strip()
    if (
        len(no_trailing_number) >= 3
        and any(char.isalpha() for char in no_trailing_number)
    ):
        variants.add(no_trailing_number)
    # Never index bare numbers like "13" or "45" derived from legal codes.
    return {
        variant
        for variant in variants
        if len(variant) >= 2 and not variant.isdigit()
    }


def _spans_overlap(left_pos: int, left_len: int, right_pos: int, right_len: int) -> bool:
    return not (left_pos + left_len <= right_pos or right_pos + right_len <= left_pos)


class GraphService:
    """In-memory property graph with alias and adjacency indexes."""

    def __init__(self, nodes: list[GraphNode], edges: list[GraphEdge]) -> None:
        self.nodes = {node.id: node for node in nodes}
        self.edges = edges
        self._adjacent_edges: dict[str, list[GraphEdge]] = {
            node_id: [] for node_id in self.nodes
        }
        for edge in edges:
            if edge.from_id in self._adjacent_edges:
                self._adjacent_edges[edge.from_id].append(edge)
            if edge.to_id in self._adjacent_edges:
                self._adjacent_edges[edge.to_id].append(edge)
        self._aliases = self._build_aliases()

    @classmethod
    def load(cls, graph_dir: Path) -> GraphService:
        nodes_payload = json.loads(
            (graph_dir / "nodes.json").read_text(encoding="utf-8")
        )
        edges_payload = json.loads(
            (graph_dir / "edges.json").read_text(encoding="utf-8")
        )
        return cls(
            nodes=[GraphNode.model_validate(node) for node in nodes_payload],
            edges=[GraphEdge.model_validate(edge) for edge in edges_payload],
        )

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    def _build_aliases(self) -> list[tuple[str, str]]:
        aliases: set[tuple[str, str]] = set()
        for node in self.nodes.values():
            values: list[str] = [node.id, node.label]
            for key in ("code", "name"):
                value = node.properties.get(key)
                if isinstance(value, str):
                    values.append(value)
            raw_aliases = node.properties.get("aliases", [])
            if isinstance(raw_aliases, list):
                values.extend(str(alias) for alias in raw_aliases)
            for value in values:
                for variant in _alias_variants(value):
                    aliases.add((variant, node.id))
        return sorted(aliases, key=lambda item: (-len(item[0]), item[0]))

    def resolve_entities(self, query: str) -> list[GraphNode]:
        lowered = query.casefold()
        matches: list[tuple[str, int, int]] = []
        for alias, node_id in self._aliases:
            position = _bounded_find(lowered, alias)
            if position >= 0:
                matches.append((node_id, position, len(alias)))
        # Prefer longer aliases when spans overlap (e.g. "IFRS 15" over bare "IFRS").
        kept: list[tuple[str, int, int]] = []
        for node_id, position, length in matches:
            dominated = any(
                other_length > length
                and _spans_overlap(position, length, other_pos, other_length)
                for _, other_pos, other_length in matches
            )
            if not dominated:
                kept.append((node_id, position, length))
        positions: dict[str, int] = {}
        for node_id, position, _length in kept:
            positions[node_id] = min(position, positions.get(node_id, position))
        return [
            self.nodes[node_id]
            for node_id in sorted(positions, key=lambda item: (positions[item], item))
        ]

    def get_node(self, entity_id: str) -> GraphNode | None:
        direct = self.nodes.get(entity_id)
        if direct is not None:
            return direct
        normalized = entity_id.strip().casefold()
        for alias, node_id in self._aliases:
            if alias == normalized:
                return self.nodes[node_id]
        return None

    def _entity_card(self, node: GraphNode) -> EntityCard:
        raw_aliases = node.properties.get("aliases", [])
        aliases = (
            [str(alias) for alias in raw_aliases]
            if isinstance(raw_aliases, list)
            else []
        )
        return EntityCard(
            id=node.id,
            type=node.type,
            label=node.label,
            aliases=aliases,
            properties=node.properties,
        )

    def entity_card(self, entity_id: str) -> EntityCard | None:
        node = self.get_node(entity_id)
        if node is None:
            return None
        return self._entity_card(node)

    def _relation_card(self, edge: GraphEdge) -> RelationCard:
        from_node = self.nodes.get(edge.from_id)
        to_node = self.nodes.get(edge.to_id)
        from_label = from_node.label if from_node else edge.from_id
        to_label = to_node.label if to_node else edge.to_id
        return RelationCard(
            type=edge.relation,
            from_id=edge.from_id,
            to_id=edge.to_id,
            label=f"{from_label} — {edge.relation} → {to_label}",
        )

    def _context(self, node: GraphNode) -> GraphContext:
        related_nodes: dict[str, GraphNode] = {node.id: node}
        valid_edges: list[GraphEdge] = []
        for edge in self._adjacent_edges.get(node.id, []):
            from_node = self.nodes.get(edge.from_id)
            to_node = self.nodes.get(edge.to_id)
            if from_node is None or to_node is None:
                continue
            related_nodes[from_node.id] = from_node
            related_nodes[to_node.id] = to_node
            valid_edges.append(edge)
        module_codes = {
            str(related.properties.get("code", ""))
            for related in related_nodes.values()
            if related.type == "Module" and related.properties.get("code")
        }
        return GraphContext(
            entities=[
                self._entity_card(related)
                for related in sorted(related_nodes.values(), key=lambda item: item.id)
            ],
            relations=[self._relation_card(edge) for edge in valid_edges],
            module_codes=module_codes,
        )

    def module_context(self, module: str) -> GraphContext:
        node = self.get_node(module)
        if node is None and not module.startswith("MOD-"):
            node = self.get_node(f"MOD-{module}")
        if node is None or node.type != "Module":
            return GraphContext([], [], set())
        return self._context(node)

    def entity_context(self, entity_id: str) -> GraphContext:
        node = self.get_node(entity_id)
        if node is None:
            return GraphContext([], [], set())
        return self._context(node)

    def shortest_path(self, start_module: str, end_module: str) -> list[GraphNode]:
        start = self.get_node(start_module) or self.get_node(f"MOD-{start_module}")
        end = self.get_node(end_module) or self.get_node(f"MOD-{end_module}")
        if (
            start is None
            or end is None
            or start.type != "Module"
            or end.type != "Module"
        ):
            return []
        queue: deque[tuple[str, list[str]]] = deque([(start.id, [start.id])])
        visited = {start.id}
        while queue:
            current_id, path = queue.popleft()
            if current_id == end.id:
                return [self.nodes[node_id] for node_id in path]
            for edge in self._adjacent_edges.get(current_id, []):
                neighbor_id = (
                    edge.to_id if edge.from_id == current_id else edge.from_id
                )
                neighbor = self.nodes.get(neighbor_id)
                if (
                    neighbor is None
                    or neighbor.type != "Module"
                    or neighbor_id in visited
                ):
                    continue
                visited.add(neighbor_id)
                queue.append((neighbor_id, [*path, neighbor_id]))
        return []

    def _edge_between(self, left_id: str, right_id: str) -> GraphEdge | None:
        for edge in self._adjacent_edges.get(left_id, []):
            endpoints = {edge.from_id, edge.to_id}
            if endpoints == {left_id, right_id}:
                if edge.from_id == left_id and edge.to_id == right_id:
                    return edge
        for edge in self._adjacent_edges.get(left_id, []):
            if {edge.from_id, edge.to_id} == {left_id, right_id}:
                return edge
        return None

    def path_context(self, start_module: str, end_module: str) -> GraphContext:
        """Return only shortest-path modules and consecutive path edges."""

        path = self.shortest_path(start_module, end_module)
        if not path:
            return GraphContext([], [], set())
        relations: list[RelationCard] = []
        for index in range(len(path) - 1):
            edge = self._edge_between(path[index].id, path[index + 1].id)
            if edge is not None:
                relations.append(self._relation_card(edge))
        module_codes = {
            str(node.properties.get("code", ""))
            for node in path
            if node.properties.get("code")
        }
        return GraphContext(
            entities=[self._entity_card(node) for node in path],
            relations=relations,
            module_codes=module_codes,
        )

    def validate(self) -> list[str]:
        errors: list[str] = []
        for edge in self.edges:
            if edge.from_id not in self.nodes or edge.to_id not in self.nodes:
                errors.append(
                    f"Dangling edge endpoint: {edge.from_id} -> {edge.to_id}"
                )
        return errors

    def slice_graph(
        self,
        mode: str,
        seed_ids: Sequence[str],
        depth: int = 1,
        types: Sequence[str] | None = None,
        limit: int = 120,
    ) -> GraphSliceResponse:
        from app.schemas.chat import GraphEdgeView, GraphNodeView, GraphSliceResponse

        resolved_mode = "full" if mode == "full" else "subgraph"
        depth = max(1, min(int(depth), 2))
        limit = max(1, min(int(limit), 300))
        type_filter = {t.strip() for t in (types or []) if t and t.strip()} or None

        def allowed(node_id: str) -> bool:
            node = self.nodes.get(node_id)
            if node is None:
                return False
            if type_filter is None:
                return True
            return node.type in type_filter

        selected: set[str] = set()
        if resolved_mode == "subgraph":
            seeds = [sid for sid in seed_ids if sid in self.nodes]
            frontier = set(seeds)
            selected.update(seeds)
            for _ in range(depth):
                nxt: set[str] = set()
                for node_id in frontier:
                    for edge in self._adjacent_edges.get(node_id, []):
                        for endpoint in (edge.from_id, edge.to_id):
                            if endpoint in self.nodes and endpoint not in selected:
                                nxt.add(endpoint)
                selected.update(nxt)
                frontier = nxt
        else:
            selected = {node_id for node_id in self.nodes if allowed(node_id)}
            preferred: list[str] = []
            seen: set[str] = set()
            for sid in seed_ids:
                if sid in selected and sid not in seen:
                    preferred.append(sid)
                    seen.add(sid)
            for sid in list(preferred):
                for edge in self._adjacent_edges.get(sid, []):
                    for endpoint in (edge.from_id, edge.to_id):
                        if endpoint in selected and endpoint not in seen:
                            preferred.append(endpoint)
                            seen.add(endpoint)
            remainder = sorted(selected - seen)
            ordered = preferred + remainder
            truncated = len(ordered) > limit
            ordered = ordered[:limit]
            selected = set(ordered)

        if resolved_mode == "subgraph":
            ordered_ids = sorted(selected)
            truncated = len(ordered_ids) > limit
            ordered_ids = ordered_ids[:limit]
            selected = set(ordered_ids)
        else:
            ordered_ids = sorted(selected)

        nodes = [
            GraphNodeView(
                id=node.id,
                type=node.type,
                label=node.label,
                aliases=(
                    [str(a) for a in node.properties.get("aliases", [])]
                    if isinstance(node.properties.get("aliases", []), list)
                    else []
                ),
            )
            for node_id in ordered_ids
            for node in [self.nodes[node_id]]
        ]
        edge_views: list[GraphEdgeView] = []
        for edge in self.edges:
            if edge.from_id in selected and edge.to_id in selected:
                edge_views.append(
                    GraphEdgeView(
                        from_id=edge.from_id,
                        to_id=edge.to_id,
                        relation=edge.relation,
                    )
                )
        edge_views.sort(key=lambda e: (e.from_id, e.relation, e.to_id))
        return GraphSliceResponse(
            mode=resolved_mode,  # type: ignore[arg-type]
            nodes=nodes,
            edges=edge_views,
            truncated=truncated,
            node_count=len(nodes),
            edge_count=len(edge_views),
        )
