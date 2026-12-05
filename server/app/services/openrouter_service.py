"""OpenRouter chat completions used by the chat routes."""
import os
import logging

import requests


class ProviderError(Exception):
    pass


class OpenRouterService:
    def complete(self, messages, model=None, reasoning=True):
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ProviderError("OPENROUTER_API_KEY is not configured.")
        payload = {"messages": messages, "reasoning": {"enabled": reasoning}}
        selected_model = (model or os.getenv("OPENROUTER_MODEL") or "openrouter/free").strip()
        if selected_model != "openrouter/free" and not selected_model.endswith(":free"):
            raise ProviderError(
                "Only free OpenRouter models are supported. Set OPENROUTER_MODEL "
                "to openrouter/free or a model ID ending in :free, then restart Flask."
            )
        payload["model"] = selected_model
        base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
        try:
            response = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
                timeout=(10, 120),
            )
            if not response.ok:
                raise ProviderError(
                    f"OpenRouter returned HTTP {response.status_code}. "
                    "Check the configured model, API key, and account credits."
                )
            result = response.json()
        except requests.Timeout as error:
            logging.getLogger(__name__).warning("OpenRouter request timed out")
            raise ProviderError("OpenRouter timed out. Please try again.") from error
        except requests.exceptions.SSLError as error:
            logging.getLogger(__name__).warning("OpenRouter TLS connection failed")
            raise ProviderError("Could not verify OpenRouter's TLS certificate. Check your system clock and CA certificates.") from error
        except requests.ConnectionError as error:
            logging.getLogger(__name__).warning("OpenRouter connection failed")
            raise ProviderError("Could not connect to OpenRouter. Check your internet connection, DNS, and proxy settings.") from error
        except requests.RequestException as error:
            logging.getLogger(__name__).warning("OpenRouter transport error: %s", type(error).__name__)
            raise ProviderError("Unable to send the OpenRouter request. Please try again.") from error
        except ValueError as error:
            raise ProviderError("OpenRouter returned an invalid JSON response. Please try again.") from error
        if not isinstance(result, dict):
            raise ProviderError("OpenRouter returned an invalid response.")
        choices = result.get("choices")
        if (not isinstance(choices, list) or not choices
                or not isinstance(choices[0], dict)
                or not isinstance(choices[0].get("message"), dict)):
            raise ProviderError("OpenRouter returned no assistant message.")
        return result
