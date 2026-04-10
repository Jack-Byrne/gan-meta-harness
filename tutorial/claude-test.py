import asyncio
from dotenv import load_dotenv
load_dotenv()

from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, ResultMessage

async def main():
    async for message in query(
        prompt="Review buggy.py and fix the errors.",
        options=ClaudeAgentOptions(
            allowed_tools=[
                "Read", "Edit", "Glob"
            ],
            permission_mode="acceptEdits"
        ),
    ):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if hasattr(block, "text"):
                    print(block.text)  # Claude's reasoning
                elif hasattr(block, "name"):
                    print(f"Tool: {block.name}")  # Tool being called
        elif isinstance(message, ResultMessage):
            print(f"Done: {message.subtype}")  # Final result

if __name__ == "__main__":
    asyncio.run(main())