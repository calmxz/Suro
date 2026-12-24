"""Requests in one batch at Anthropic, at half the price. A batch can take 24 hours."""

from typing import cast

from anthropic import AsyncAnthropic
from anthropic.types.beta.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.beta.messages.batch_create_params import Request

from suro.outside import AiReply, AiRequest
from suro.outside.anthropic import AnthropicAi, message_params, reply_from_message


class AnthropicBatches:
    """The real batches. Each one costs money."""

    def __init__(self, client: AsyncAnthropic | None = None) -> None:
        self._ai = AnthropicAi(client)

    async def send(self, requests: dict[str, AiRequest]) -> str:
        """Sends the requests with their IDs, and returns the ID of the batch.

        A batch refuses the fallback, so a refusal is one of the model that was asked.
        """
        items: list[Request] = [
            {
                "custom_id": key,
                "params": cast("MessageCreateParamsNonStreaming", message_params(request)),
            }
            for key, request in requests.items()
        ]
        # A repeat after a lost connection could pay for the batch twice.
        client = self._ai.client().with_options(max_retries=0)
        return (await client.beta.messages.batches.create(requests=items)).id

    async def replies(self, batch_id: str) -> dict[str, AiReply | str] | None:
        """The reply of each request, or why it has none. None while the batch is in progress."""
        batches = self._ai.client().beta.messages.batches
        if (await batches.retrieve(batch_id)).processing_status != "ended":
            return None
        replies: dict[str, AiReply | str] = {}
        async for item in await batches.results(batch_id):
            result = item.result
            if result.type == "succeeded":
                message = result.message
                replies[item.custom_id] = reply_from_message(
                    message, model_asked=message.model, request_id=None
                )
            elif result.type == "errored":
                error = result.error.error
                replies[item.custom_id] = f"{error.type}: {error.message}"
            else:
                replies[item.custom_id] = result.type
        return replies
