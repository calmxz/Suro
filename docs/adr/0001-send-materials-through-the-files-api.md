---
status: accepted
---

# Send each material to the model through the Files API on every turn

Suro uploads each material once to the Anthropic Files API. Every tutoring request then refers to the material by its `file_id`, with prompt caching. Suro does not extract the text of a material into its own storage first. We chose this because the model sees the real pages, including diagrams, and because the build needs no extraction step.

The decision was made on 2026-11-29 in [Which materials does v1 accept, and with what limits?](https://github.com/calmxz/Suro/issues/11). That ticket holds the cost figures and the sources.

## Considered options

- **Extract the text once, then send only the text.** This is about 40% cheaper for each turn. We rejected it because it adds a build step, and because a diagram becomes a description. With prompt caching, the saving is a few cents for each session.
- **Send the material as base64 in each request.** We rejected it because every request would carry the whole file, which is slow on a small host.

## Consequences

- Reading a material works only on Anthropic's own API. A different provider means a new reading design.
- A `file_id` saves the upload, not the cost. Every request pays for the material as input tokens, at the cache price when the cache is warm.
- The cache lasts 5 minutes. After a longer pause, the next request pays the full cache write price again.
- A file belongs to the workspace, not to a learner. The backend must keep the link between a learner and a `file_id`, and must never accept a `file_id` from the browser.
- A file stays at Anthropic until Suro deletes it or it expires. The deletion duty to learners covers these files too.
- Suro holds no extracted text of a material. Work that needs the text, such as splitting a material into concepts, must ask the model.
