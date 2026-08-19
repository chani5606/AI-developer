import asyncio
from contextlib import AsyncExitStack
import json
import os
from typing import Any

import httpx
from client import MCPClient
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

SYSTEM_PROMPT = """
You are a tool-using weather assistant.

When the user asks for weather/forecast in Israel or names an Israeli city, you MUST use the weather-Israel MCP tools in this exact sequence:
1) weather_Israel__open_weather_forecast_israel
2) weather_Israel__enter_weather_forecast_city_israel with city_name in Hebrew
3) weather_Israel__select_weather_forecast_city_israel
4) weather_Israel__extract_weather_forecast_page_content_israel

Do not stop after opening the browser. Continue calling tools until city entry and selection are completed.
If city is provided in English, translate it to Hebrew before calling enter_weather_forecast_city_israel.
After extracting the page content, answer the user's question directly in chat using that cleaned page content as the source.
""".strip()


class ChatHost:
    def __init__(self):
        self.mcp_clients: list[MCPClient] = [
            MCPClient("./weather_USA.py"),
            MCPClient("./weather_Israel.py")
        ]
        self.tool_clients: dict[str, tuple[MCPClient, str]] = {}
        self.clients_connected = False
        self.exit_stack = AsyncExitStack()

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is missing. Add it to the project .env file before running host.py.")

        transport = httpx.HTTPTransport(verify=False)
        self.openai = OpenAI(
            api_key=api_key,
            http_client=httpx.Client(transport=transport)
        )

    async def connect_mcp_clients(self):
        """Connect all configured MCP clients once."""
        if self.clients_connected:
            return

        for client in self.mcp_clients:
            if client.session is None:
                await client.connect_to_server()

        if not self.mcp_clients:
            raise RuntimeError("No MCP clients are connected")

        self.clients_connected = True

    async def get_available_tools(self) -> list[dict[str, Any]]:
        """Collect tools from all MCP clients and format them for OpenAI tools schema."""
        await self.connect_mcp_clients()
        self.tool_clients = {}
        available_tools: list[dict[str, Any]] = []

        for client in self.mcp_clients:
            if client.session is None:
                print(f"Warning: MCP client {client.client_name} is not connected, skipping")
                continue

            try:
                response = await client.session.list_tools()
                for tool in response.tools:
                    exposed_name = f"{client.client_name}__{tool.name}"
                    if exposed_name in self.tool_clients:
                        raise RuntimeError(f"Duplicate tool name detected: {exposed_name}")

                    self.tool_clients[exposed_name] = (client, tool.name)
                    # התאמת המבנה ל-Function Calling של OpenAI
                    available_tools.append(
                        {
                            "type": "function",
                            "function": {
                                "name": exposed_name,
                                "description": f"[{client.client_name}] {tool.description}",
                                "parameters": tool.inputSchema,
                            }
                        }
                    )
            except Exception as e:
                print(f"Warning: Failed to get tools from {client.client_name}: {str(e)}")
                continue

        if not available_tools:
            raise RuntimeError("No tools available from any MCP client")

        return available_tools

    async def process_query(self, query: str) -> str:
        """Process a query using OpenAI and available tools"""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": query}
        ]
        available_tools = await self.get_available_tools()
        final_text = []

        while True:
            response = self.openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=available_tools if available_tools else None
            )

            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls

            # שמירת תשובת הטקסט מהמודל
            if response_message.content:
                final_text.append(response_message.content)

            # אם המודל לא ביקש להפעיל Tools, סיום הלולאה
            if not tool_calls:
                break

            # הוספת הודעת העוזר עם בקשות הפעלת ה-Tools להיסטוריה
            messages.append(response_message)

            # ביצוע הכלים שהתבקשו
            for tool_call in tool_calls:
                tool_name = tool_call.function.name
                tool_args = json.loads(tool_call.function.arguments)

                if tool_name not in self.tool_clients:
                    raise RuntimeError(f"Unknown tool requested by model: {tool_name}")

                client, original_tool_name = self.tool_clients[tool_name]
                if client.session is None:
                    raise RuntimeError(f"MCP client {client.client_name} is not connected")

                # הרצת ה-Tool
                result = await client.session.call_tool(original_tool_name, tool_args)

                # חילוץ תוכן הטקסט מתוך תשובת ה-MCP בצורה נקייה
                content_text = ""
                if hasattr(result, "content") and result.content:
                    content_text = "\n".join([item.text for item in result.content if hasattr(item, "text")])
                else:
                    content_text = str(result)

                print(f"-> Executed {original_tool_name} with {tool_args}: {content_text}")

                # החזרת התשובה ל-OpenAI כדי שימשיך לצעד הבא
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": content_text,
                    }
                )

        return "\n".join(final_text)

    async def chat_loop(self):
        """Run an interactive chat loop"""
        print("\nMCP Client Started!")
        print("Type your queries or 'quit' to exit.")

        while True:
            try:
                query = input("\nQuery: ").strip()

                if query.lower() == 'quit':
                    break

                if not query:
                    continue

                response = await self.process_query(query)
                print("\n" + response)

            except Exception as e:
                print(f"\nchat_loop Error: {str(e)}")

    async def cleanup(self):
        """Clean up resources"""
        for client in reversed(self.mcp_clients):
            await client.cleanup()
        await self.exit_stack.aclose()


async def main():
    host = ChatHost()
    try:
        await host.chat_loop()
    finally:
        await host.cleanup()


if __name__ == "__main__":
    asyncio.run(main())