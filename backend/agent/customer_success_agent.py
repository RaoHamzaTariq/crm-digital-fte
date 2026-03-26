"""
Customer Success Digital FTE - Core Agent Definition

This module instantiates the main AI agent using the OpenAI Agents SDK.
The agent is equipped with tools, system instructions, and configured for
omnichannel customer support.
"""

import logging
import os
from dotenv import load_dotenv
from openai import AsyncOpenAI
from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled

load_dotenv()

client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

from agent.prompts import CUSTOMER_SUCCESS_SYSTEM_PROMPT
from agent.tools import (
    search_knowledge_base,
    create_ticket,
    get_customer_history,
    escalate_to_human,
    send_response,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Agent Configuration
# =============================================================================

# List of all tools available to the agent
CUSTOM_SUCCESS_TOOLS = [
    search_knowledge_base,
    create_ticket,
    get_customer_history,
    escalate_to_human,
    send_response,
]


# =============================================================================
# Main Agent Instance
# =============================================================================

customer_success_agent = Agent(
    name="Customer Success FTE",
    model=OpenAIChatCompletionsModel(model=os.getenv("OPENAI_MODEL"), openai_client=client),  # Or use environment-configured model
    instructions=CUSTOMER_SUCCESS_SYSTEM_PROMPT,
    tools=CUSTOM_SUCCESS_TOOLS,
    description="Autonomous AI Customer Support Employee handling omnichannel support (Email, WhatsApp, Web Form).",
)


# =============================================================================
# Agent Runner Helper
# =============================================================================

async def run_agent(
    user_message: str,
    context: dict | None = None,
    conversation_history: list | None = None,
) -> dict:
    """
    Run the Customer Success Agent with the given input.

    This is a convenience wrapper around Runner.run() that handles
    context injection and result parsing.

    Args:
        user_message: The customer's message
        context: Optional context dict (customer_id, conversation_id, channel, etc.)
        conversation_history: Optional list of prior messages for context

    Returns:
        dict with:
        - response: The agent's response text
        - tool_calls: List of tools that were called
        - conversation_id: Updated conversation ID
        - requires_escalation: Boolean indicating if human handoff needed
    """
    try:
        # Build input with context
        if context:
            # Prepend context as system-like information
            context_str = f"""
[Context]
Customer ID: {context.get('customer_id', 'unknown')}
Conversation ID: {context.get('conversation_id', 'new')}
Channel: {context.get('channel', 'unknown')}
VIP Status: {context.get('vip_status', False)}
Churn Risk: {context.get('churn_risk_score', 0.0)}
"""
            full_input = f"{context_str}\n\n[Customer Message]\n{user_message}"
        else:
            full_input = user_message

        # Run the agent
        result = await Runner.run(
            customer_success_agent,
            input=full_input,
            # session=session  # Can add SQLiteSession for persistence
        )

        # Parse the result
        response_data = {
            "response": result.final_output,
            "tool_calls": result.tool_calls if hasattr(result, "tool_calls") else [],
            "conversation_id": context.get("conversation_id") if context else None,
            "requires_escalation": False,  # Would check result for escalation signals
        }

        logger.info(
            f"Agent processed message: {len(response_data['tool_calls'])} tool calls made"
        )

        return response_data

    except Exception as error:
        logger.exception(f"Agent execution failed: {error}")
        raise


def get_agent_info() -> dict:
    """
    Get information about the configured agent.
    Useful for debugging and health checks.
    """
    return {
        "name": customer_success_agent.name,
        "model": customer_success_agent.model,
        "tools": [tool.name for tool in CUSTOM_SUCCESS_TOOLS],
        "description": customer_success_agent.description,
    }
