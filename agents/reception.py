"""1. Reception: understands what the customer wants and passes it on."""
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage

MODEL = "claude-haiku-5-5"
INSTRUCTIONS = ("You are the router of a bank. You never answer the customer. Look at the LAST customer message and reply "
                "with one word only: operations if they want their balance or movements or want to send money or a Bizum "
                "(also follow-ups giving a phone or an amount for it); advisor for product conditions, loans or anything else.")


async def route(conversation: list) -> str:
    model = ChatAnthropic(model=MODEL, max_tokens=100)
    reply = await model.ainvoke([SystemMessage(INSTRUCTIONS), *conversation])
    return "operations" if "operations" in reply.text.lower() else "advisor"
