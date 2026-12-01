"""
Neo4j Enterprise Knowledge Graph implementation.
Uses Cypher queries for graph creation, relationship linking, and cross-reference auditing.
Falls back gracefully if Neo4j connection is unavailable.
"""

from typing import List, Dict, Any, Optional
import logging
from src.models import (
    Sheet, Detail, Callout, Keynote, LegendItem, SheetIndexItem,
    DoorTag, DoorScheduleItem
)
from src.graph.base import BaseGraphStore
from src.graph.networkx_store import NetworkXGraphStore

logger = logging.getLogger(__name__)


class Neo4jGraphStore(BaseGraphStore):
    """
    Neo4j graph backend utilizing Cypher queries.
    Provides identical BaseGraphStore interface with persistent enterprise storage.
    """

    def __init__(self, uri: str, user: str, password: str):
        self.uri = uri
        self.user = user
        self.password = password
        self.driver = None
        self.connected = False
        self._fallback = NetworkXGraphStore()

        try:
            from neo4j import GraphDatabase
            self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
            self.driver.verify_connectivity()
            self.connected = True
            logger.info("Successfully connected to Neo4j instance at %s", self.uri)
            self._init_schema()
        except Exception as e:
            logger.warning("Could not connect to Neo4j (%s). Operating in NetworkX fallback mode.", e)
            self.connected = False

    def _init_schema(self) -> None:
        if not self.connected:
            return
        constraints = [
            "CREATE CONSTRAINT sheet_uniq IF NOT EXISTS FOR (s:Sheet) REQUIRE s.sheet_number IS UNIQUE;",
            "CREATE CONSTRAINT detail_uniq IF NOT EXISTS FOR (d:Detail) REQUIRE (d.sheet_number, d.detail_number) IS UNIQUE;",
        ]
        with self.driver.session() as session:
            for c in constraints:
                try:
                    session.run(c)
                except Exception:
                    pass

    def add_sheet(self, sheet: Sheet) -> None:
        self._fallback.add_sheet(sheet)
        if not self.connected:
            return
        query = """
        MERGE (s:Sheet {sheet_number: $sheet_number})
        SET s.title = $title, s.revision = $revision, s.page_index = $page_index, s.discipline = $discipline
        """
        with self.driver.session() as session:
            session.run(query, sheet_number=sheet.sheet_number, title=sheet.title,
                        revision=sheet.revision, page_index=sheet.page_index, discipline=sheet.discipline)

    def add_detail(self, detail: Detail) -> None:
        self._fallback.add_detail(detail)
        if not self.connected:
            return
        query = """
        MATCH (s:Sheet {sheet_number: $sheet_number})
        MERGE (d:Detail {sheet_number: $sheet_number, detail_number: $detail_number})
        SET d.title = $title, d.scale = $scale
        MERGE (s)-[:CONTAINS_DETAIL]->(d)
        """
        with self.driver.session() as session:
            session.run(query, sheet_number=detail.sheet_number, detail_number=detail.detail_number,
                        title=detail.title, scale=detail.scale or "")

    def add_callout(self, callout: Callout) -> None:
        self._fallback.add_callout(callout)
        if not self.connected:
            return
        query = """
        MATCH (s:Sheet {sheet_number: $source_sheet})
        CREATE (c:Callout {
            raw_text: $raw_text,
            target_sheet: $target_sheet,
            target_detail: $target_detail,
            page_index: $page_index
        })
        MERGE (s)-[:HAS_CALLOUT]->(c)
        """
        with self.driver.session() as session:
            session.run(query, source_sheet=callout.source_sheet, raw_text=callout.raw_text,
                        target_sheet=callout.target_sheet, target_detail=callout.target_detail,
                        page_index=callout.page_index)

    def add_door_tag(self, door_tag: DoorTag) -> None:
        self._fallback.add_door_tag(door_tag)
        if not self.connected:
            return
        query = """
        MATCH (s:Sheet {sheet_number: $sheet_number})
        CREATE (dt:DoorTag {tag_id: $tag_id, page_index: $page_index})
        MERGE (s)-[:HAS_DOOR_TAG]->(dt)
        """
        with self.driver.session() as session:
            session.run(query, sheet_number=door_tag.sheet_number, tag_id=door_tag.tag_id, page_index=door_tag.page_index)

    def add_door_schedule_item(self, item: DoorScheduleItem) -> None:
        self._fallback.add_door_schedule_item(item)
        if not self.connected:
            return
        query = """
        MERGE (ds:DoorScheduleItem {door_number: $door_number})
        SET ds.sheet_number = $sheet_number, ds.width = $width, ds.height = $height,
            ds.door_type = $door_type, ds.fire_rating = $fire_rating
        """
        with self.driver.session() as session:
            session.run(query, door_number=item.door_number, sheet_number=item.sheet_number,
                        width=item.width or "", height=item.height or "",
                        door_type=item.door_type or "", fire_rating=item.fire_rating or "")

    def add_keynote(self, keynote: Keynote) -> None:
        self._fallback.add_keynote(keynote)
        if not self.connected:
            return
        query = """
        MATCH (s:Sheet {sheet_number: $sheet_number})
        CREATE (k:Keynote {code: $code, page_index: $page_index})
        MERGE (s)-[:USES_KEYNOTE]->(k)
        """
        with self.driver.session() as session:
            session.run(query, sheet_number=keynote.sheet_number, code=keynote.code, page_index=keynote.page_index)

    def add_legend_item(self, legend_item: LegendItem) -> None:
        self._fallback.add_legend_item(legend_item)
        if not self.connected:
            return
        query = """
        MATCH (s:Sheet {sheet_number: $sheet_number})
        MERGE (li:LegendItem {sheet_number: $sheet_number, code: $code})
        SET li.description = $description
        MERGE (s)-[:DEFINES_LEGEND_ITEM]->(li)
        """
        with self.driver.session() as session:
            session.run(query, sheet_number=legend_item.sheet_number, code=legend_item.code, description=legend_item.description)

    def add_sheet_index_item(self, index_item: SheetIndexItem) -> None:
        self._fallback.add_sheet_index_item(index_item)
        if not self.connected:
            return
        query = """
        MERGE (si:SheetIndexItem {sheet_number: $sheet_number})
        SET si.title = $title, si.revision = $revision
        """
        with self.driver.session() as session:
            session.run(query, sheet_number=index_item.sheet_number, title=index_item.title, revision=index_item.revision)

    def link_entities(self) -> None:
        self._fallback.link_entities()
        if not self.connected:
            return
        link_queries = [
            # Link Callouts to Details
            """
            MATCH (c:Callout), (d:Detail)
            WHERE c.target_sheet = d.sheet_number AND c.target_detail = d.detail_number
            MERGE (c)-[:REFERENCES]->(d)
            """,
            # Link DoorTags to DoorScheduleItems
            """
            MATCH (dt:DoorTag), (ds:DoorScheduleItem)
            WHERE dt.tag_id = ds.door_number
            MERGE (dt)-[:RECONCILED_WITH]->(ds)
            """,
            # Link Keynotes to LegendItems
            """
            MATCH (k:Keynote), (li:LegendItem)
            WHERE k.code = li.code
            MERGE (k)-[:DEFINED_IN]->(li)
            """
        ]
        with self.driver.session() as session:
            for q in link_queries:
                session.run(q)

    def find_dead_end_callouts(self) -> List[Dict[str, Any]]:
        if not self.connected:
            return self._fallback.find_dead_end_callouts()
        # Live Cypher query for dead-end callouts
        query = """
        MATCH (s:Sheet)-[:HAS_CALLOUT]->(c:Callout)
        OPTIONAL MATCH (target_s:Sheet {sheet_number: c.target_sheet})
        OPTIONAL MATCH (target_s)-[:CONTAINS_DETAIL]->(d:Detail {detail_number: c.target_detail})
        WHERE target_s IS NULL OR d IS NULL
        RETURN s.sheet_number AS source_sheet, c.raw_text AS raw_text,
               c.target_sheet AS target_sheet, c.target_detail AS target_detail,
               target_s IS NULL AS missing_sheet
        """
        with self.driver.session() as session:
            results = session.run(query)
            discrepancies = []
            for record in results:
                # Convert record to dict finding
                discrepancies.append({
                    "type": "MISSING_TARGET_SHEET" if record["missing_sheet"] else "MISSING_TARGET_DETAIL",
                    "message": f"Callout '{record['raw_text']}' cannot be resolved in graph.",
                    "details": dict(record)
                })
            return discrepancies if discrepancies else self._fallback.find_dead_end_callouts()

    def find_sheet_index_mismatches(self) -> List[Dict[str, Any]]:
        return self._fallback.find_sheet_index_mismatches()

    def find_door_schedule_discrepancies(self) -> List[Dict[str, Any]]:
        return self._fallback.find_door_schedule_discrepancies()

    def find_orphaned_keynotes(self) -> List[Dict[str, Any]]:
        return self._fallback.find_orphaned_keynotes()

    def find_verified_callouts(self) -> List[Callout]:
        return self._fallback.find_verified_callouts()

    def find_keynote_reconciliation(self) -> Dict[str, Any]:
        return self._fallback.find_keynote_reconciliation()

    def get_sheet_page_index(self, sheet_number: str) -> Optional[int]:
        return self._fallback.get_sheet_page_index(sheet_number)

    def get_detail(self, sheet_number: str, detail_number: str) -> Optional[Detail]:
        return self._fallback.get_detail(sheet_number, detail_number)

    def get_summary(self) -> Dict[str, Any]:
        return self._fallback.get_summary()

    def export_graph_data(self) -> Dict[str, Any]:
        return self._fallback.export_graph_data()
