"""Requests in one batch at Anthropic, at half the price. A batch can take 24 hours."""

from typing import cast

from anthropic import APIStatusError, AsyncAnthropic
from anthropic.types.beta.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.beta.messages.batch_create_params import Request

from suro.database import refuse_inside_a_transaction
from suro.outside import AiReply, AiRequest, NotSent
from suro.outside.anthropic import AnthropicAi, message_params, reply_from_message

# The errors that prove that Anthropic took nothing. After any other, nobody knows.
TURNED_DOWN = {400, 401, 402, 403, 404, 413, 422, 429}


class AnthropicBatches:
    """The real batches. Each one costs money."""

    def __init__(self, client: AsyncAnthropic | None = None) -> None:
        self._ai = AnthropicAi(client)

    async def send(self, requests: dict[str, AiRequest]) -> str:
        # A batch refuses the fallback, so a refusal is one of the model that was asked.
        refuse_inside_a_transaction()
        items: list[Request] = [
            {
                "custom_id": key,
                "params": cast("MessageCreateParamsNonStreaming", message_params(request)),
            }
            for key, request in requests.items()
        ]
        try:
            client = await self._ai.client()
        except RuntimeError as error:
            raise NotSent(str(error)) from error
        try:
            # A repeat after a lost connection could pay for the batch twice.
            batches = client.with_options(max_retries=0).beta.messages.batches
            return (await batches.create(requests=items)).id
        except APIStatusError as error:
            if error.status_code not in TURNED_DOWN:
                raise
            raise NotSent(error.message) from error

    async def replies(self, batch_id: str) -> dict[str, AiReply | str] | None:
        refuse_inside_a_transaction()
        batches = (await self._ai.client()).beta.messages.batches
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
