"""
Knowledge Graph module providing factory and store implementations.
"""

from src.graph.base import BaseGraphStore
from src.graph.networkx_store import NetworkXGraphStore
from src.graph.neo4j_store import Neo4jGraphStore
from src.config import GRAPH_BACKEND, NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD


def get_graph_store(backend: str = None) -> BaseGraphStore:
    """
    Factory function returning the configured graph backend.
    Defaults to NetworkX (in-memory) unless Neo4j is specified.
    """
    selected = (backend or GRAPH_BACKEND).lower()
    if selected == "neo4j":
        return Neo4jGraphStore(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    return NetworkXGraphStore()


__all__ = ["BaseGraphStore", "NetworkXGraphStore", "Neo4jGraphStore", "get_graph_store"]
