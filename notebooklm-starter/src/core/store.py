from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, field
from typing import List
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document
from tools.firecrawl_tools import firecrawl_search, firecrawl_scrape
from core.sources import chunk_source

EMBEDDINGS_MODEL = OpenAIEmbeddings(model="text-embedding-3-small")


@dataclass
class Source:
    id: str
    name: str
    content: str
    active: bool = True


@dataclass
class SourceStore:
    _sources: dict[str, Source] = field(default_factory=dict)
    _vector_store: InMemoryVectorStore | None = None
    _vector_ids_by_source: dict[str, list[str]] = field(default_factory=dict)

    def list(self) -> list[Source]:
        return list(self._sources.values())

    def get(self, source_id: str) -> Source | None:
        return self._sources.get(source_id)

    def active_ids(self) -> set[str]:
        return {s.id for s in self._sources.values() if s.active}

    # add
    def add(self, name: str, content: str) -> Source:
        source = Source(id=uuid.uuid4().hex[:8], name=name, content=content)
        self._sources[source.id] = source
        chunks = chunk_source(source.id, source.name, source.content)
        if self._vector_store is None:
            self._vector_store = InMemoryVectorStore(EMBEDDINGS_MODEL)
        vector_ids = self._vector_store.add_documents(chunks)
        self._vector_ids_by_source[source.id] = vector_ids
        return source

    # remove
    def remove(self, source_id: str) -> bool:
        source = self._sources.pop(source_id, None)
        if source is None:
            return False
        ids = self._vector_ids_by_source.get(source.id, [])
        if ids and self._vector_store is not None:
            self._vector_store.delete(ids=ids)
        return True

    def set_active(self, source_id: str, active: bool) -> Source | None:
        source = self._sources.get(source_id)
        if source is not None:
            source.active = active
        return source

    # search
    def search(self, query: str, k: int | None = None) -> list[Document]:
        active_sources = self.active_ids()
        if not active_sources or self._vector_store is None:
            return []

        return self._vector_store.similarity_search(
            query=query,
            k=k,
            filter=lambda doc: doc.metadata.get("source_id") in active_sources,
        )

    def add_from_web_search(self, topic_queries: List[str], max_urls_per_query: int = 2) -> list[Source]:
        urls_to_scrape = set()

        # 1. חיפוש באינטרנט ואיסוף URL-ים
        for query in topic_queries:
            results = firecrawl_search.invoke({"query": query, "limit": max_urls_per_query})
            for item in results:
                url = item.get("url")
                if url:
                    urls_to_scrape.add(url)

        added_sources = []

        for url in urls_to_scrape:
            scrape_result = firecrawl_scrape.invoke({"url": url})
            markdown_content = (
                scrape_result.get("markdown") 
                or scrape_result.get("data", {}).get("markdown")
            )
            title = scrape_result.get("metadata", {}).get("title", url)

            if markdown_content:
                source = self.add(name=title, content=markdown_content)
                added_sources.append(source)

        return added_sources
store = SourceStore()