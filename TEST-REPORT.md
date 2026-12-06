# Verification for the Windows 0.3.0 preview

The Windows workflow has three build gates. It runs the service suite, exercises the interface in installed Microsoft Edge, and builds and tests the Windows packages. The artifact verification job downloads the build archive and checks all three SHA-256 hashes. The successful run associated with a build identifies its exact source commit. [Windows build runs](https://github.com/premangshumal-cyber/whatsapp-ai-bot/actions/workflows/windows.yml)

| Check | Environment and verification scope |
|---|---|
| Model detection and import | Unit tests cover exact Ollama tag matching, reuse without prompting, local GGUF validation, import cancellation and errors. No model weights were installed on the test runners. |
| Chat and scheduling | An HTTP server emulates Ollama's registry and streaming endpoints. Tests cover partial tokens, completion, persistent chat history, a blocked stream, queue cancellation, reconnect after an unavailable service and a single active inference across desktop and two senders. |
| Documents and citations | Genuine generated PDF, DOCX and XLSX files were parsed. Retrieval preserved page numbers. A simulated public source tested separation of private uploads from the approved query and the mapping of source IDs to retrieved records. |
| Scanned PDF | A locally generated image-only PDF was rasterised and processed with real Poppler and Tesseract. It recovered “Rainfall at the station was 250 mm.” Windows OCR depends on the installed helper programs. |
| Privacy and agent handling | Tests reject requests with missing tokens or a foreign Origin, block unapproved sender IDs, ignore duplicate events, isolate contact histories and exercise manual approval. Transport tests inspect the outbound request format and media-host restrictions. |
| Backup and data drive | A JSON export restored citations, warnings and indexed records. A malformed document rolled back the import. The data-drive test copied a live SQLite workspace, reopened it at the new location and checked a stored conversation. |
| Speech handoff | A substituted transcription process returned a Bengali transcript and the temporary audio file was removed. Actual microphone quality and speech-model recognition were not measured. |
| UI | The Windows Edge workflow opens the local interface, sends a chat to the simulated model, uploads a document, changes profile, configures a practice agent, sends an authorised practice command, stops replies, opens diagnostics and checks maths and safe text rendering. |
| Distribution | The Windows build runs PyInstaller and Inno Setup. It opens the portable executable in self-test mode, performs a separate silent installation, runs the installed executable self-test and uninstalls it. These operations do not touch a user's existing Ollama model. |

There are 19 deterministic service tests. They passed on the development host and in the Windows test job. The workflow separately queries Crossref for a public scholarly record and reports its outcome; provider availability can vary. Runtime and package versions are recorded in the portable edition.

## Tests that require the target device

- Real inference speed, working set, paging and answer quality on the Lenovo with 5.84 GB RAM.
- Live WhatsApp account eligibility, pairing, reply delivery, inbound audio and attachment delivery through Meta.
- Microphone permissions, installed English/Bengali voices and local transcription accuracy.

For a short acceptance check, send a two-sentence question offline, inspect the measured first-token time and token rate, then ask about one identifiable passage on a known PDF page. For WhatsApp, first exercise Local practice and then send a new command from your approved personal-agent chat. Only a reply visible on the phone verifies live delivery.
