# Troubleshooting

| Symptom | What to check |
|---|---|
| Rill opens with “Ollama offline” | Open Settings and use **Check / start Ollama**. Rill looks for the installed Ollama server on loopback port 11434. |
| “Model missing” | Make sure you are using the Windows account that registered `deepseek-r1:7b`. Use **Import existing GGUF** only when that tag is actually missing. |
| Responses are very slow or stop early | Check **System Performance** for available RAM, first-token time and generation rate. Choose **Optimise for low RAM**, retry a shorter question and reduce the number of selected documents. A 7B model can still page heavily on a 6 GB machine. |
| Research returned few or no sources | Check internet permissions and the approved public query. Remove a restrictive domain or year filter. A provider can be offline or rate-limited. Try again later or configure an accessible SearXNG instance with JSON search enabled. |
| A scanned PDF has no readable text | Install Poppler and Tesseract, enable local OCR and reattach the file. Split large scans into sections of up to 20 pages. |
| Microphone or speech pack is unavailable | Check microphone permission in Rill and Windows. The optional installer needs a standard Python installation and internet access. Select an existing local model folder and speech Python if you already have them. |
| The Agents menu is absent on the phone | Account rollout determines eligibility. Use **Local practice** to try Rill's permission workflow. |
| WhatsApp connects but does not answer | Send an initial message, refresh observed sender IDs and approve your exact ID. Save permissions, enable replies, then send a fresh `/ai` command. Check blocked IDs, cooldown, selected commands and pending approvals. |
| HTTP 401, 403 or 409 from WhatsApp | Verify the key came from the agent chat, and check for another poller using the same key. Resolve the account or session issue, then reconnect from Rill. |
| A selected data drive is unavailable | Reconnect the drive before opening Rill. Use the exported JSON backup to recover into another workspace if needed. |
| The installed app and the portable edition show the same chats | Both use the same default Windows user workspace. **Settings → Choose workspace folder** controls the data location. |

For a bug report, use **System Performance → Export diagnostics** and review the file before sharing. Include the release version and the smallest sequence of actions that reproduces the issue. Omit chat contents, access keys and private attachments.
