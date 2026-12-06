# Engineering decisions

| Decision | Reason and consequence |
|---|---|
| Reuse the existing Ollama tag and local-GGUF import helper | The target laptop already has the model. Startup checks the local registry, and the import control requires an explicit local path. |
| Use a windowed Python executable with installed Edge in app mode | This reuses the Windows browser installation and avoids bundling Electron or launching a second browser for WhatsApp. Edge still consumes RAM. The Performance screen reports backend RSS separately from Ollama allocation. End-to-end peak RAM on the user's Lenovo remains to be measured. |
| Start at 1,024 context tokens | The reported model allocation is 5.5 GB on a 5.84 GB machine. Bounded input, output and history reduce added context pressure. They cannot eliminate the cost of the model weights. |
| Use a single inference worker | Desktop and personal-agent requests enter one bounded queue. Interruptible HTTP reads allow Stop to take effect while tokens are outstanding. Speech transcription also holds the device lock. |
| Persist working data in SQLite | Short transactions keep chat messages, indexed passages, preferences and message deduplication records local. The model and document originals stay separate from the workspace. |
| Keep the personal-agent key in memory | The creator supplies their key for each session. Contact permissions and cursor position are scoped to a fingerprint of that key. |
| Use direct personal-agent polling for eligible WhatsApp accounts | The supplied experimental connector drove WhatsApp Web through a second browser. Personal-agent polling supports the creator's own agent chat and removes the QR browser and Node.js from the release. Desktop practice covers the permission workflow offline. |
| Keep public retrieval separate from inference | Users approve the exact query before discovery. Source cards expose the excerpts available to DeepSeek. Keyword retrieval and conservative context budgeting keep the document path lightweight. |
| Install speech recognition on demand | A separate process releases its memory on exit. Its Python packages and speech weights are optional downloads. |

## WhatsApp eligibility and cost

The implementation targets personal agents created under WhatsApp Settings. Availability depends on the account. Rill charges no fee for local inference. The project does not assume an India-wide entitlement, a WhatsApp delivery guarantee or a business messaging allowance. [Personal-agent terms](https://www.whatsapp.com/legal/third-party-agents-terms) · [Personal-agent API manual](https://www.whatsapp.com/developer/WhatsApp-Agent-Platform-Developer-Manual.pdf)

Business Cloud API has separate onboarding, policy and message pricing. Meta lists rates by recipient market and message category. Its terms restrict general-purpose AI offerings, with jurisdiction-specific exceptions. This release does not enable a business-number deployment or business billing. [Business Solution Terms](https://www.whatsapp.com/legal/business-solution-terms/) · [Business Platform pricing](https://business.whatsapp.com/products/platform-pricing)
