import os
import json
from pathlib import Path
from dotenv import load_dotenv

from llama_index.core import SimpleDirectoryReader, PromptTemplate
from llama_index.llms.openai import OpenAI
from schemas import ExtractedDataSchema

load_dotenv()

def extract_with_llm(input_dir: str = "kiro-steering", output_file: str = "extracted_data.json"):
    input_path = Path(input_dir)
    if not input_path.exists():
        raise FileNotFoundError(f"Directory {input_dir} does not exist.")

    # טעינת קבצי ה-Markdown
    reader = SimpleDirectoryReader(input_dir=str(input_path), recursive=True)
    documents = reader.load_data()
    
    combined_docs_text = ""
    for doc in documents:
        file_name = doc.metadata.get("file_name", "unknown")
        combined_docs_text += f"\n\n--- FILE: {file_name} ---\n{doc.text}"

    # הגדרת ה-LLM לחילוץ
    llm = OpenAI(model="gpt-4o-mini", temperature=0.0)

    prompt_template = PromptTemplate(
        "You are an expert technical documentation analyzer. "
        "Read the following project documentation carefully. Extract ALL technical decisions, "
        "coding rules/guidelines, and warnings/sensitive areas.\n"
        "Do NOT skip any technical detail or decision mentioned in the text.\n\n"
        "DOCUMENTATION:\n{docs_text}"
    )

    print("⏳ Running LLM extraction across all documentation...")
    
    extracted_data = llm.structured_predict(
        ExtractedDataSchema, 
        prompt_template,
        docs_text=combined_docs_text
    )

    # שמירת הקובץ המובנה
    output_path = Path(output_file)
    output_path.write_text(
        extracted_data.model_dump_json(indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    
    print(f"✅ Extraction complete! Saved to {output_path}")

if __name__ == "__main__":
    extract_with_llm()