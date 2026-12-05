# Free English to Kiswahili translation

The app defaults to the free OpenRouter model using the existing OpenRouter key. No Google account or Google API key is required.

In `server/.env`:

```dotenv
TRANSLATION_PROVIDER=openrouter
TRANSLATION_MODEL=openrouter/free
```

Restart Flask after changing configuration. Open **Translate**, or click **Kiswahili** under an AI reply. Translations support copy, Kiswahili read-aloud, and MP3 export.

This option needs internet access and sends translation text to OpenRouter. The service may impose free-tier rate limits; translation quality may vary. The app rejects paid translation model IDs.

Google is optional; see `GOOGLE_TRANSLATE.md` for its setup.
