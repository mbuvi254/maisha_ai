# Google Translation setup

The translator defaults to a free OpenRouter model. To optionally use Google, set `TRANSLATION_PROVIDER=google` in `server/.env`. That integration uses Google Cloud Translation Basic v2 (English `en` to Kiswahili `sw`). Chat continues to use OpenRouter. The API key is used only by Flask and is never sent to the browser.

1. In a Google Cloud project, enable the Cloud Translation API and complete Google's billing setup.
2. Create an API key restricted to the Cloud Translation API.
3. Set `GOOGLE_TRANSLATE_API_KEY=your_key` in `server/.env`.
4. Restart the server with `python3 server/run.py` from the repository root.
5. Open **Translate**, enter English text, and submit. You can also use the **Kiswahili** button under an AI response. Translations retain copy, read-aloud, and MP3 controls.

The standard NMT free allowance is 500,000 characters per month, after which usage is billable. Configure project quotas in Google Cloud if you want to limit usage. There is no automatic fallback to OpenRouter when Google rejects a request.

- Setup: https://docs.cloud.google.com/translate/docs/setup
- API keys: https://docs.cloud.google.com/translate/docs/authentication
- Pricing: https://cloud.google.com/products/translate/pricing
