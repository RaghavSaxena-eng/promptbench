import json
import time
from dataclasses import dataclass

from google import genai
from google.genai import types

JUDGE_PROMPT = """You grade an AI assistant's answer.

Task given to the assistant:
{prompt}

Reference answer (what a good answer should cover):
{expected}

Assistant's answer:
{output}

Score from 1 to 5:
5 = correct, complete and well written
4 = correct with small issues
3 = partly correct or missing something important
2 = mostly wrong or ignores the instructions
1 = wrong or harmful

Return JSON: {{"score": <1-5>, "reason": "<one sentence>"}}"""


@dataclass
class Completion:
    text: str
    latency_ms: int
    input_tokens: int
    output_tokens: int


class GeminiRunner:
    def __init__(self, api_key: str, judge_model: str):
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
        self.client = genai.Client(api_key=api_key)
        self.judge_model = judge_model

    def complete(self, model: str, system: str, prompt: str) -> Completion:
        start = time.perf_counter()
        response = self.client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=system or None, temperature=0.2),
        )
        latency = int((time.perf_counter() - start) * 1000)
        usage = response.usage_metadata
        return Completion(
            text=(response.text or "").strip(),
            latency_ms=latency,
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            # thinking tokens are billed as output, so count them too
            output_tokens=((usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)) if usage else 0,
        )

    def judge(self, prompt: str, expected: str, output: str) -> tuple[int, str]:
        response = self.client.models.generate_content(
            model=self.judge_model,
            contents=JUDGE_PROMPT.format(prompt=prompt, expected=expected or "(none given)", output=output),
            config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
        )
        data = json.loads(response.text)
        score = max(1, min(5, int(data.get("score", 1))))
        return score, str(data.get("reason", ""))
