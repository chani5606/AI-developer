from dataclasses import dataclass

from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI  

from core.store import SourceStore, store
from core.sources import format_docs

@dataclass
class Answer:
    text: str
    sources: list[str]


# הגדרת המודל של OpenAI במקום Anthropic
MODEL = ChatOpenAI(model="gpt-4o-mini", temperature=0)
SYSTEM_PROMPT = """You are an intelligent assistant for a notebook of source documents.

You have access to tools for:
1. Searching through local uploaded source documents (`search_sources`).
2. Performing web searches and scraping online content (`firecrawl_search`, `firecrawl_scrape`, `firecrawl_crawl`).

Guidelines:
- First, check if the information exists in the local active sources using `search_sources`.
- If the required information is missing or incomplete in local sources, use `firecrawl_search` to query the web.
- Try formulating multiple query variations to cover different aspects of the topic.
- Use `firecrawl_scrape` to retrieve full page contents from promising search result URLs.
- Always provide clear, accurate answers based on the retrieved information."""

def _make_tools(store: SourceStore):

    @tool
    def search_sources(query: str) -> str:
        """Find passages in the active sources that are relevant to a query"""
        docs = store.search(query=query)
        if not docs:
            return "No relevant documents found in the active sources"
        return format_docs(docs)

    # list sources

    # get source by name

    return [search_sources]


def answer(question: str, thread_id: str) -> Answer:
    agent = create_agent(
        model=MODEL,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=InMemorySaver(),
        tools=_make_tools(store),
        max_iterations=5
    )

    config = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke(
        {"messages": [{"role": "user", "content": question}]}, config=config
    )

    text = result["messages"][-1].text
    # TODO add sources to answer
    return Answer(text=text, sources=[])