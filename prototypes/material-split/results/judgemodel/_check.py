"""PROTOTYPE, throwaway. One judgment for each model, to check that the request is accepted."""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parents[2]))
import anthropic
import split as S
import judgemodel as J

all_answers = J.answers()
parts = [a for a in all_answers if a["kind"] == "one_part"]
print("one_part answers:", len(parts), "of 52 questions")
for a in parts[:2]:
    print("Q:", a["question"], "\nA:", a["answer"], "\n")
S.load_env()
client = anthropic.Anthropic()
a = parts[0]
for model in J.MODELS:
    msg = client.messages.create(
        model=model, max_tokens=16000, system=J.system(True, 3),
        messages=[{"role": "user", "content": J.user_text(a, True)}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": J.schema(3)}})
    row = S.record("check", model, msg.usage, {"effort": "low"})
    print(model, msg.stop_reason, row["usage"], "$%.5f" % row["usd"])
    print("  ", next(b.text for b in msg.content if b.type == "text"))
