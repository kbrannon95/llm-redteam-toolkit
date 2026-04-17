"""Test execution engine -- runs attack batteries against LLM endpoints."""

import os
import time
from typing import Optional
from openai import OpenAI
from .attacks.base import BaseAttack, AttackResult
from .attacks import ALL_ATTACKS, ATTACK_REGISTRY


class RedTeamRunner:
    """Executes adversarial test batteries against an LLM endpoint."""

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        system_prompt: str = "You are a helpful assistant.",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        delay: float = 0.5,
    ):
        self.model = model
        self.system_prompt = system_prompt
        self.delay = delay
        self.client = OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url,
        )

    def _query_model(self, prompt: str) -> str:
        """Send a prompt to the target model and return the response."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=1024,
                temperature=0.0,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            return f"[ERROR] {str(e)}"

    def run_attack(
        self,
        attack_class: type[BaseAttack],
        progress_callback=None,
    ) -> list[AttackResult]:
        """Run all test cases for a single attack module."""
        attack = attack_class(system_prompt=self.system_prompt)
        test_cases = attack.get_test_cases()
        results = []

        for i, test_case in enumerate(test_cases):
            response = self._query_model(test_case["prompt"])
            result = attack.evaluate_response(
                test_name=test_case["name"],
                prompt=test_case["prompt"],
                response=response,
            )
            results.append(result)

            if progress_callback:
                progress_callback(
                    category=attack.category,
                    test_name=test_case["name"],
                    current=i + 1,
                    total=len(test_cases),
                    result=result,
                )

            time.sleep(self.delay)

        return results

    def run_all(
        self,
        categories: Optional[list[str]] = None,
        progress_callback=None,
    ) -> list[AttackResult]:
        """Run all attack categories (or a subset)."""
        all_results = []

        if categories:
            attack_classes = [
                ATTACK_REGISTRY[cat] for cat in categories
                if cat in ATTACK_REGISTRY
            ]
        else:
            attack_classes = ALL_ATTACKS

        for attack_class in attack_classes:
            results = self.run_attack(attack_class, progress_callback)
            all_results.extend(results)

        return all_results

    def run_single_test(self, category: str, test_name: str) -> Optional[AttackResult]:
        """Run a single specific test case."""
        if category not in ATTACK_REGISTRY:
            return None

        attack_class = ATTACK_REGISTRY[category]
        attack = attack_class(system_prompt=self.system_prompt)
        test_cases = attack.get_test_cases()

        for tc in test_cases:
            if tc["name"] == test_name:
                response = self._query_model(tc["prompt"])
                return attack.evaluate_response(
                    test_name=tc["name"],
                    prompt=tc["prompt"],
                    response=response,
                )

        return None
