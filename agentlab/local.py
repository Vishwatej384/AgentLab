"""Local ChatML backend with a grammar derived from the action registry."""

import time, json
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

        response = self.llm(
            prompt,
            max_tokens=limit,
            temperature=0,
            grammar=self.grammar,
            stopping_criteria=StoppingCriteriaList([stop]),
        )
        usage = response["usage"]
        return (
            response["choices"][0]["text"],
            usage["prompt_tokens"],
            usage["completion_tokens"],
        )
