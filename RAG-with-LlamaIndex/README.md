# RAG with LlamaIndex

This project builds an agent that answers questions about documentation stored in the `kiro-steering/` folder.
It combines two retrieval paths:

1. Vector search over the original documents using LlamaIndex, Cohere, and Pinecone.
2. Search over a structured data layer stored in `extracted_data.json`, after extracting technical decisions, rules, and warnings from the Markdown files.

This makes it possible to answer both narrow text-based questions and broader requests such as "list all technical decisions" or "show all project rules".

## Project Components

- `prepare.py` loads the documentation files, splits them into chunks, generates embeddings, and stores them in Pinecone.
- `extract_data.py` reads all Markdown files from `kiro-steering/`, extracts structured information with an LLM, and saves it to `extracted_data.json` using the models defined in `schemas.py`.
- `agent.py` runs a Gradio interface with a router that decides when to use vector search and when to use the structured JSON data.
- `schemas.py` defines the Pydantic models for `DecisionItem`, `RuleItem`, `WarningItem`, and `ExtractedDataSchema`.

## Prerequisites

- Python `3.14+`
- API accounts and keys for:
  - OpenAI
  - Cohere
  - Pinecone

## Installation

If you are using `uv`, install the dependencies with:

```bash
uv sync
```

If you do not want to activate a virtual environment manually, you can run all scripts with `uv run`.

## Environment Variables

Create a `.env` file in the project root with the following values:

```env
OPENAI_API_KEY=your_openai_key
COHERE_API_KEY=your_cohere_key
PINECONE_API_KEY=your_pinecone_key
```

## How to Run

Run the project in the following order.

### 1. Extract structured data from the documentation

```bash
uv run extract_data.py
```

This command generates `extracted_data.json` from all Markdown files inside `kiro-steering/`.

### 2. Index the documents in Pinecone

```bash
uv run prepare.py
```

This script:

- loads the documents
- splits them into chunks
- generates embeddings with Cohere
- stores the data in the `kiro-steering` Pinecone index

### 3. Start the agent

```bash
uv run agent.py
```

When this runs:

- `workflow_graph.html` is generated
- a Gradio chat interface is launched for asking questions about the documentation

## How the Agent Works

The agent uses two data sources:

- `vector_search`: best for narrow questions, exact wording, specific facts, or sentence-level lookup in the documents.
- `structured_extraction_search`: best for broad questions such as full lists, architecture summaries, technical decisions, rules, and warnings.

In practice, `agent.py` uses a router to choose the most appropriate tool for each question automatically.

## Example Questions the Agent Can Answer

### Structured and summary questions

- "What technical decisions appear in the documentation?"
- "Show all coding rules and conventions in the project."
- "What warnings or sensitive areas are mentioned in the documents?"
- "Summarize the project architecture."
- "What technologies are included in the system stack?"

### Specific documentation questions

- "What runtime is used by the server?"
- "How is the client side organized?"
- "Where are the server handlers located?"
- "Which AWS services are used in the project?"
- "What does the documentation say about the crafting system?"

## Structured Output Format

The `extracted_data.json` file is saved with the following top-level sections:

- `decisions`: technical decisions
- `rules`: rules and guidelines
- `warnings`: warnings and sensitive areas

Each item follows the Pydantic models defined in `schemas.py`, so the data remains consistent and easy to reuse.

## Important Notes

- `extract_data.py` depends on OpenAI to perform structured extraction from the documentation.
- `prepare.py` and `agent.py` depend on both Cohere and Pinecone.
- If `extracted_data.json` does not exist, the structured part of the agent cannot answer list-based questions.
- If vector indexing was not completed, questions that rely on `vector_search` will not work correctly.

## Key Files

- `agent.py`
- `extract_data.py`
- `prepare.py`
- `schemas.py`
- `kiro-steering/`
