"""Local ChatML backend with a grammar derived from the action registry."""

import json
import time
from pathlib import Path

from .tools import SCHEMAS


class GGUF:
    def __init__(self, path):
        from llama_cpp import Llama, LlamaGrammar

        self.model = Path(path).stem
        self.llm = Llama(
            model_path=str(path),
            n_ctx=4096,
            n_threads=2,
            n_threads_batch=2,
            verbose=False,
            seed=42,
        )
        variants = []
        self.actions = {}
        for name, fields in SCHEMAS.items():
            variants.append(
                dict(
                    type="object",
                    properties=dict(
                        tool={"const": name},
                        args=dict(
                            type="object",
                            properties={k: {"type": "string"} for k in fields},
                            required=list(fields),
                            additionalProperties=False,
                        ),
                    ),
                    required=["tool", "args"],
                    additionalProperties=False,
                )
            )
            self.actions[name] = LlamaGrammar.from_json_schema(
                json.dumps(variants[-1]), verbose=False
            )
        self.grammar = LlamaGrammar.from_json_schema(
            json.dumps({"oneOf": variants}), verbose=False
        )

    def price(self, inputs, outputs):
        return 0.0

    def __call__(self, messages, limit, timeout):
        prompt = (
            "".join(
                f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages
            )
            + "<|im_start|>assistant\n"
        )
        end = time.monotonic() + timeout

        def stop(*args):
            if time.monotonic() >= end:
                raise TimeoutError
            return False

        from llama_cpp import StoppingCriteriaList

        # Small models benefit from a restricted first read and post-edit test.
        system = messages[0]["content"]
        required = (
            system.split(" Required next action: ")[-1]
            if " Required next action: " in system
            else None
        )
        if not required:
            if len(messages) == 2:
                required = "read"
            elif messages[-1]["content"].startswith("Observation: edited."):
                required = "tests"
            elif "You have read " in messages[-1]["content"]:
                required = "edit"
            elif len(messages) > 2 and messages[-2]["content"].replace(
                " ", ""
            ).startswith('{"tool":"plan"'):
                required = "read"
        response = self.llm(
            prompt,
            max_tokens=limit,
            temperature=0,
            grammar=self.actions.get(required, self.grammar),
            stopping_criteria=StoppingCriteriaList([stop]),
        )
        usage = response["usage"]
        return (
            response["choices"][0]["text"],
            usage["prompt_tokens"],
            usage["completion_tokens"],
        )
