"""
Gemini LLM Client with automated fallback cascade across Gemini Hydrogen & Flash models.
Prioritizes gemini-4-hydrogen and cascades down through 3.8-flash, 3.7-flash, and 3.1-flash-lite.
Supports Bring-Your-Own-Key (BYOK) per-request API keys as well as environment config.
Provides high-fidelity verbose tracing, transient socket recovery, and live execution logging.
"""

import time
from datetime import datetime
from typing import List, Optional, Dict, Any, Callable
import logging
from src.config import GEMINI_API_KEY, GEMINI_MODELS, ALLOW_SERVER_GEMINI_KEY

logger = logging.getLogger(__name__)


class GeminiClient:
    """
    Unified client for Google GenAI models with robust fallback cascade
    and transparent verbose execution logging.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        models: Optional[List[str]] = None,
        allow_env_key: Optional[bool] = None,
    ):
        env_allowed = ALLOW_SERVER_GEMINI_KEY if allow_env_key is None else allow_env_key
        cleaned_user_key = api_key.strip() if isinstance(api_key, str) else ""
        self.api_key = cleaned_user_key or (GEMINI_API_KEY if env_allowed else "")
        self.models = models or GEMINI_MODELS
        self.client = None
        self._active_model: Optional[str] = None
        self.traces: List[Dict[str, Any]] = []
        self.log_callbacks: List[Callable[[str], None]] = []

        if self.api_key:
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
                key_source = "user BYOK key" if cleaned_user_key else "server environment key"
                self._log(f"Initialized Google GenAI unified client ({key_source}).")
            except Exception as e:
                self._log(f"Could not initialize google-genai client: {e}", "WARNING")

    def add_log_callback(self, callback: Callable[[str], None]) -> None:
        """Register a callback for live log streaming."""
        self.log_callbacks.append(callback)

    def _log(self, message: str, level: str = "INFO") -> None:
        """Verbose logger outputting to console and recording trace history."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] [Gemini AI] {message}"
        try:
            print(formatted)
        except Exception:
            try:
                print(formatted.encode("ascii", "replace").decode("ascii"))
            except Exception:
                pass
        
        self.traces.append({
            "timestamp": timestamp,
            "message": message,
            "level": level
        })
        
        for cb in self.log_callbacks:
            try:
                cb(formatted)
            except Exception:
                pass

    @property
    def is_available(self) -> bool:
        return self.client is not None and bool(self.api_key)

    def generate(self, prompt: str, system_instruction: Optional[str] = None) -> Optional[str]:
        """
        Attempt generation cascading through candidate Flash models with full verbosity.
        """
        if not self.is_available:
            self._log("Gemini client not configured or API key missing.", "WARNING")
            return None

        from google.genai import types

        config = types.GenerateContentConfig(
            temperature=0.2,
            system_instruction=system_instruction or "You are an expert construction document QA/QC engineer.",
        )

        prompt_preview = (prompt[:140] + "...") if len(prompt) > 140 else prompt
        self._log(f"Inference Request started. Target cascade: {' -> '.join(self.models)}")
        self._log(f"Prompt snippet: \"{prompt_preview.strip()}\"")

        for idx, model_name in enumerate(self.models, start=1):
            attempt_label = f"[Attempt {idx}/{len(self.models)}]"
            self._log(f"{attempt_label} Calling '{model_name}' (temp={config.temperature})...")
            start_time = time.time()

            try:
                response = self.client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )
                
                if response and response.text:
                    elapsed = time.time() - start_time
                    word_count = len(response.text.split())
                    self._active_model = model_name
                    self._log(f"SUCCESS: '{model_name}' answered in {elapsed:.2f}s ({word_count} words).")
                    snippet = (response.text[:120] + "...") if len(response.text) > 120 else response.text
                    self._log(f"Response snippet: \"{snippet.strip()}\"")
                    return response.text.strip()
                else:
                    self._log(f"WARNING: '{model_name}' returned empty response text. Cascading...", "WARNING")

            except Exception as e:
                elapsed = time.time() - start_time
                err_str = str(e)
                
                # Check for transient network or host connection aborts (e.g. WinError 10053 or DNS 11001)
                is_socket_issue = any(k in err_str for k in ["10053", "11001", "getaddrinfo", "ConnectionResetError", "RemoteDisconnected"])
                is_demand_spike = "503" in err_str or "UNAVAILABLE" in err_str
                is_rate_limit = "429" in err_str or "RESOURCE_EXHAUSTED" in err_str

                if is_socket_issue:
                    self._log(f"WARNING: {attempt_label} Host network socket interrupted on '{model_name}' ({err_str}).", "WARNING")
                    self._log("Pausing 1.5s for local socket/DNS recovery before cascading...", "INFO")
                    time.sleep(1.5)
                elif is_demand_spike:
                    self._log(f"WARNING: {attempt_label} High demand spike (503) on '{model_name}'. Cascading to next model...", "WARNING")
                elif is_rate_limit:
                    self._log(f"WARNING: {attempt_label} Rate limit (429) on '{model_name}'. Cascading to next model...", "WARNING")
                else:
                    self._log(f"WARNING: {attempt_label} Model '{model_name}' failed after {elapsed:.2f}s with: {err_str}. Cascading...", "WARNING")
                
                continue

        self._log("ERROR: All Gemini models in the fallback cascade failed.", "ERROR")
        return None

    def disambiguate_callout(self, raw_callout: str, candidate_sheets: List[str]) -> Optional[Dict[str, str]]:
        """
        Use Gemini reasoning to parse non-standard or fuzzy callouts (e.g. 'SIMILAR TO 4 / A501-A').
        """
        self._log(f"Reasoning over ambiguous callout: '{raw_callout}' against {len(candidate_sheets)} candidate sheets...")
        prompt = f"""
Given the construction callout text: "{raw_callout}"
And available sheets in drawing set: {candidate_sheets}

Extract the target detail number and the most likely matching target sheet number.
Return ONLY a valid JSON object in this format:
{{"target_detail": "<detail_number>", "target_sheet": "<sheet_number>"}}
"""
        response_text = self.generate(prompt)
        if not response_text:
            return None

        import json
        import re
        try:
            match = re.search(r"\{.*\}", response_text, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                self._log(f"SUCCESS: Ambiguity resolved: Detail={parsed.get('target_detail')}, Sheet={parsed.get('target_sheet')}")
                return parsed
        except Exception as e:
            self._log(f"Failed to parse JSON reasoning: {e}", "WARNING")
        return None
