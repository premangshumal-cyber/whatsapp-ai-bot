# Using Rill AI

## Chat on a low-memory laptop

Open **AI Chat** and send a short question. **Ultra Lite** starts with a 1,024-token context and a 256-token output target. **Fast**, **Balanced** and **Deep Research** target 2,048, 4,096 and 8,192 tokens. Available memory can reduce the effective context. On a 5.84 GB laptop, the operating system and the 7B model compete for RAM even with the smallest profile. **System Performance** shows available RAM, model allocation, queue depth, first-token time and generation rate after a completed request.

Press **Enter** to send or **Shift + Enter** for a new line. **Stop** or **Esc** cancels a response. Use **Ctrl + K** to search conversations. Open a saved conversation to rename, pin, export or regenerate it. Editing an earlier message removes later turns after confirmation. **Read aloud** uses an available local voice.

## Read a PDF or spreadsheet

1. In **PDF and Documents**, attach or drop a file. Use an unlocked PDF, DOCX, XLSX or UTF-8 text file. Each file may be up to 25 MB. Text PDFs may have up to 300 pages.
2. Ask a question, for example, “What data did the authors use to calculate SPI?” Choose a page or worksheet number if needed. Up to four documents can be selected for one question.
3. Expand **Retrieved evidence** under the reply and inspect the excerpts and page numbers. The model sees only the excerpts that fit its context. It may omit relevant passages.
4. Use **Knowledge Base** to manage collections, select documents for the next conversation, view indexed text or save personal notes. Rill indexes extracted text. Retain your original files separately.

For scans, install Tesseract and Poppler with their executables on PATH, enable local OCR in Settings and reattach the PDF. Split scanned documents into sections of 20 pages or fewer.

## Search and literature

Enable **Settings → Enable internet search and WhatsApp connections**. In **Web Search**, **Academic Literature** or **Deep Research**, review and approve the exact public queries. Enter up to three, one per line. You can filter by year or source domain. Attached file contents and earlier chat turns stay on the computer unless you explicitly copy them into a query.

Web search uses DDGS or your configured SearXNG instance. A Wikipedia search can provide fallback snippets. Literature discovery uses Crossref, Europe PMC and arXiv. Source cards show the available metadata, abstract or snippet. Use the source link to read the publication and check the interpretation. The references menu exports APA-style text, Harvard-style text, BibTeX and RIS. Inspect author names and missing fields before submission.

## Voice

For the optional local speech pack, install standard Python 3.12 if needed. Enable online tools, then open **Voice Assistant → Set up offline speech**. Approving this installs Faster Whisper and a multilingual Tiny speech model of about 75 MB, plus Python packages. You can also select an existing Faster Whisper installation and local model folder in Settings.

Enable microphone recording, choose the input device and press **Record / finish**, or choose an audio file. Review the transcript before sending it. Recognition and conversational inference share a device lock. The recogniser runs in a separate process and exits after transcription. Quality depends on the recording and language. Read-aloud availability depends on installed Windows voices.

## WhatsApp personal agent

**Practise without an account.** Select **WhatsApp Bot → Local practice → Connect**. Add `user:1001` under **Allowed sender IDs**, save permissions and choose **Enable replies**. Simulate `/help`. The result appears in Activity. Try **Review before sending** to approve one draft, or **Emergency stop** to disable replies. No messages leave the computer in practice mode.

**Connect an eligible account.** On your phone, open **WhatsApp → Settings → Agents**, create an agent and copy its API key. Enable Rill's online tools, select **WhatsApp Agent Platform** in the dashboard, enter the key and click **Connect**. Once connected, send a message to the agent on your phone, then click **Refresh status**. Add your observed sender ID to the allowlist, save permissions and enable replies. Send a new message such as `/ai Explain stream power in two sentences`. Messages received before approval are ignored. The key stays in memory and must be entered again after restart.

This connector serves the agent's conversation with its creator. An agent's sender ID is different from a telephone number. If **Agents** is absent on the phone, local practice and desktop chat remain available. The earlier experimental QR connector is excluded from this build. [WhatsApp Agent Platform developer manual](https://www.whatsapp.com/developer/WhatsApp-Agent-Platform-Developer-Manual.pdf) · [WhatsApp agent terms](https://www.whatsapp.com/legal/third-party-agents-terms)

| Command | Result |
|---|---|
| `/ai`, `/think`, `/summary`, `/translate` followed by text | Generate a reply with the local model |
| `/search`, `/research` followed by a query | Search public sources when both internet and sender search permissions are enabled |
| PDF, text document or voice attachment | Use local extraction or transcription when media access is enabled |
| `/help` | Show available commands |
| `/reset` | Clear the current sender's local conversation |
| `/off`, `/on` | Pause or resume the sender within the current dashboard permissions |

## Backup

**Settings → Export desktop data** downloads a JSON copy of desktop chats and indexed passages. **Restore desktop export** adds entries to the current workspace. Restoring twice creates two copies. The restore limit is 25 MB. The export contains readable private text. Store it accordingly.
