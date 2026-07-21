import os
import json
from typing import Any
from dotenv import load_dotenv
import gradio as gr

from llama_index.core import VectorStoreIndex, PromptTemplate
from llama_index.core.query_engine import CustomQueryEngine, RouterQueryEngine
from llama_index.core.tools import QueryEngineTool, ToolMetadata
from llama_index.core.selectors import LLMSingleSelector
from llama_index.core.response_synthesizers import get_response_synthesizer, ResponseMode
from llama_index.core.workflow import Context, Event, StartEvent, StopEvent, Workflow, step
from llama_index.core.schema import NodeWithScore
from llama_index.utils.workflow import draw_all_possible_flows
from llama_index.llms.openai import OpenAI
from pinecone import Pinecone
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_index.embeddings.cohere import CohereEmbedding
from netfree_unstrict_ssl import unstrict_ssl

load_dotenv()
unstrict_ssl()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not PINECONE_API_KEY or not COHERE_API_KEY or not OPENAI_API_KEY:
    raise ValueError("אחד מפתחות ה-API חסר בקובץ ה-.env")


# --- 1. הגדרת ה-Workflow ---

class QueryEvent(Event):
    query: str

class RetrievalEvent(Event):
    query: str
    nodes: list[NodeWithScore]

class ValidationEvent(Event):
    query: str
    nodes: list[NodeWithScore]
    max_score: float
    confidence_threshold: float

class FailureEvent(Event):
    reason: str
    fallback_answer: str

class ResponseEvent(Event):
    answer: str
    used_context: bool
    metadata: dict[str, Any]

class RAGWorkflow(Workflow):
    def __init__(
        self,
        *,
        retriever: Any,
        response_synthesizer: Any,
        min_query_length: int = 3,
        min_score_threshold: float = 0.15,
        default_top_k: int = 4,
        timeout: int = 120,
    ) -> None:
        super().__init__(timeout=timeout)
        self._retriever = retriever
        self._response_synthesizer = response_synthesizer
        self._min_query_length = min_query_length
        self._min_score_threshold = min_score_threshold
        self._default_top_k = default_top_k

    @step
    async def validate_query(self, ctx: Context, ev: StartEvent) -> QueryEvent | FailureEvent:
        query = str(getattr(ev, "query", "")).strip()
        user_id = str(getattr(ev, "user_id", "anonymous"))
        raw_top_k = getattr(ev, "top_k", self._default_top_k)

        try:
            top_k = max(1, int(raw_top_k))
        except (TypeError, ValueError):
            top_k = self._default_top_k

        await ctx.store.set("user_id", user_id)
        await ctx.store.set("top_k", top_k)
        await ctx.store.set("confidence_threshold", self._min_score_threshold)

        if not query or len(query) < self._min_query_length:
            return FailureEvent(
                reason="short_query",
                fallback_answer="אנא הזיני שאלה מפורטת יותר."
            )

        return QueryEvent(query=query)

    @step
    async def retrieve_nodes(self, ctx: Context, ev: QueryEvent) -> RetrievalEvent | FailureEvent:
        try:
            top_k = int(await ctx.store.get("top_k"))
            self._retriever.similarity_top_k = top_k
            nodes = list(self._retriever.retrieve(ev.query))
            return RetrievalEvent(query=ev.query, nodes=nodes)
        except Exception:
            return FailureEvent(reason="retrieval_error", fallback_answer="אירעה שגיאה בשליפת המידע.")

    @step
    async def validate_retrieval(self, ctx: Context, ev: RetrievalEvent) -> ValidationEvent | FailureEvent:
        threshold = float(await ctx.store.get("confidence_threshold"))
        if not ev.nodes:
            return FailureEvent(reason="no_results", fallback_answer="לא נמצא מידע מתאים במסמכים.")

        max_score = max((node.score or 0.0) for node in ev.nodes)
        if max_score < threshold:
            return FailureEvent(reason="low_confidence", fallback_answer="אני לא יודע.")

        return ValidationEvent(
            query=ev.query,
            nodes=ev.nodes,
            max_score=max_score,
            confidence_threshold=threshold,
        )

    @step
    async def synthesize_response(self, ctx: Context, ev: ValidationEvent) -> ResponseEvent:
        try:
            response = self._response_synthesizer.synthesize(ev.query, nodes=ev.nodes)
            return ResponseEvent(answer=str(response), used_context=True, metadata={})
        except Exception:
            return ResponseEvent(answer="שגיאה ביצירת התשובה.", used_context=False, metadata={})

    @step
    async def failure_to_response(self, ev: FailureEvent) -> ResponseEvent:
        return ResponseEvent(answer=ev.fallback_answer, used_context=False, metadata={})

    @step
    async def finish(self, ev: ResponseEvent) -> StopEvent:
        return StopEvent(result=ev.answer)


# --- 2. מנוע שליפה מתוך JSON (החילוץ המובנה) ---

class StructuredJSONQueryEngine(CustomQueryEngine):
    json_path: str = "extracted_data.json"
    llm: OpenAI = None

    def custom_query(self, query_str: str):
        if not os.path.exists(self.json_path):
            return "קובץ הנתונים המובנים extracted_data.json לא נמצא. מומלץ להריץ קודם את extract_data.py."
            
        with open(self.json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        prompt = (
            f"You are given structured data extracted from project documentation in JSON format.\n"
            f"JSON Data:\n{json.dumps(data, indent=2, ensure_ascii=False)}\n\n"
            f"User Question: {query_str}\n"
            f"Answer the question thoroughly and accurately in Hebrew based ONLY on the provided JSON data."
        )
        response = self.llm.complete(prompt)
        return str(response)


# --- 3. איתחול הכלים וה-Router ---

pc = Pinecone(api_key=PINECONE_API_KEY)
pinecone_index = pc.Index("kiro-steering")
vector_store = PineconeVectorStore(pinecone_index=pinecone_index, namespace="kiro-steering")

embed_model = CohereEmbedding(
    api_key=COHERE_API_KEY, 
    model_name="embed-english-v3.0", 
    input_type="search_query"
)
vector_index = VectorStoreIndex.from_vector_store(vector_store=vector_store, embed_model=embed_model)

llm = OpenAI(api_key=OPENAI_API_KEY, model="gpt-4o-mini", temperature=0.1)

# כלי 1: החיפוש הוקטורי (מיועד לשאלות ספציפיות/קטעי קוד)
vector_tool = QueryEngineTool(
    query_engine=vector_index.as_query_engine(),
    metadata=ToolMetadata(
        name="vector_search",
        description="Useful ONLY for specific sentence lookups, code snippets, or narrow questions."
    )
)

# כלי 2: החיפוש המובנה (מיועד לרשימות מלאות, כל ההחלטות, כל הכללים וכו')
structured_tool = QueryEngineTool(
    query_engine=StructuredJSONQueryEngine(llm=llm),
    metadata=ToolMetadata(
        name="structured_extraction_search",
        description="MUST be used for questions asking for full lists, all technical decisions, all rules, all warnings, or broad architecture summaries."
    )
)

# הגדרת מנוע ה-Router
router_engine = RouterQueryEngine(
    selector=LLMSingleSelector.from_defaults(llm=llm),
    query_engine_tools=[vector_tool, structured_tool]
)


# --- 4. ממשק Gradio והפקת דיאגרמת הגרף ---

async def chat(message: str, history: list[dict[str, Any]] | list[tuple[str, str]]) -> str:
    del history
    try:
        clean_message = message.strip('"\'')
        response = router_engine.query(clean_message)
        return str(response)
    except Exception as e:
        return f"שגיאה בעיבוד הבקשה: {str(e)}"

demo = gr.ChatInterface(
    fn=chat,
    title="RAG & Structured Agent Chat",
    description="שאל שאלות נקודתיות או בקש רשימות מלאות מתוך התיעוד.",
)

if __name__ == "__main__":
    # יצירת קובץ הדיאגרמה workflow_graph.html
    draw_all_possible_flows(RAGWorkflow, filename="workflow_graph.html")
    print("✅ workflow_graph.html נוצר בהצלחה!")
    
    # הפעלת ממשק הצ'אט
    demo.launch()