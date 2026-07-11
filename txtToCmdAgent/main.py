from __future__ import annotations

import os
from pathlib import Path

import gradio as gr
from openai import OpenAI


ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"
PROMPT_FILE = ROOT / "Prompt" / "prompt2.md"


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def build_prompt(text: str) -> str:
    default_template = "{{USER_TEXT}}"
    template = default_template

    if PROMPT_FILE.exists():
        template = PROMPT_FILE.read_text(encoding="utf-8")

    return template.replace("{{USER_TEXT}}", text)


def get_llm_raw_output(text: str) -> str:
    user_text = text.strip()
    if not user_text:
        return ""

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return "חסר OPENAI_API_KEY בקובץ .env"

    # תיקון שם המודל ל-gpt-4o-mini
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    try:
        client = OpenAI(api_key=api_key)
        
        # תיקון מבנה הקריאה הרשמי של OpenAI
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": build_prompt(user_text)}
            ]
        )
        return response.choices[0].message.content or ""
    except Exception as exc:
        return f"שגיאת API: {exc}"


def main() -> None:
    load_env_file(ENV_FILE)


    css = """
    .gradio-container {
        background: linear-gradient(135deg, #0f172a 0%, #111827 45%, #1f2937 100%);
    }
    .app-shell {
        max-width: 1080px;
        margin: 0 auto;
        padding: 24px;
        color: #f8fafc;
        font-family: Inter, ui-sans-serif, system-ui, sans-serif;
    }
    .hero {
        padding: 28px;
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 24px;
        background: rgba(15, 23, 42, 0.7);
        box-shadow: 0 24px 80px rgba(2, 6, 23, 0.45);
        margin-bottom: 18px;
    }
    .hero h1 {
        margin: 0 0 8px;
        font-size: 38px;
        line-height: 1.1;
    }
    .hero p {
        margin: 0;
        color: #cbd5e1;
        font-size: 16px;
    }
    .hint {
        margin-top: 14px;
        color: #93c5fd;
        font-size: 14px;
    }
    """


    with gr.Blocks() as demo:
        gr.HTML(
            """
            <div class="app-shell">
              <div class="hero">
                <h1>Natural Language to CLI Agent</h1>
                <p>כתוב הוראה בשפה טבעית, וקבל פקודת CLI מתאימה ל-Windows עם הסבר קצר.</p>
                <div class="hint">המערכת מציגה פקודה בלבד. היא לא מריצה שום דבר בטרמינל.</div>
              </div>
            </div>
            """
        )

        with gr.Row():
            input_text = gr.Textbox(
                label="הוראה בשפה טבעית",
                placeholder="לדוגמה: איזה תהליכים רצים כרגע במערכת?",
                lines=4,
            )

        with gr.Row():
            output_box = gr.Textbox(label="תשובת LLM", lines=8, interactive=False)

        with gr.Row():
            translate_button = gr.Button("המר לפקודה", variant="primary")
            clear_button = gr.Button("נקה")

        def handle_translate(text: str) -> str:
            return get_llm_raw_output(text)

        translate_button.click(handle_translate, inputs=input_text, outputs=[output_box])
        input_text.submit(handle_translate, inputs=input_text, outputs=[output_box])
        clear_button.click(lambda: ("", ""), outputs=[input_text, output_box])

    demo.launch(css=css, theme=gr.themes.Soft())


if __name__ == "__main__":
    main()