from __future__ import annotations

from app.modules.agents.domain.entities import Agent
from app.shared.clients.llm_client import LLMRequest, LLMResponse, get_llm_client


class LLMGateway:
    """Translates an assembled prompt + agent settings into an LLM response.

    Responsibilities:
    - Select the correct provider client based on agent.provider
    - Map agent settings (model, temperature, max_tokens) into LLMRequest
    - Delegate the actual HTTP call to shared/clients/llm_client.py
    - Return the raw LLMResponse for the service layer to interpret

    Does NOT contain business logic or guardrail checks — those live in
    ResponseGenerator.
    """

    async def generate(self, *, agent: Agent, system: str, messages: list[dict[str, str]]) -> LLMResponse:
        client = get_llm_client(agent.provider.value)
        request = LLMRequest(
            system=system,
            messages=messages,
            model=agent.model,
            temperature=agent.temperature,
            max_tokens=agent.max_tokens,
        )
        return await client.complete(request)
