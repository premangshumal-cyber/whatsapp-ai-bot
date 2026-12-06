# Rill AI for Windows

Rill AI is a local desktop assistant for an existing Ollama installation with the model tag `deepseek-r1:7b`. It includes streaming chat, a searchable document collection, source-backed research, optional offline speech and a personal WhatsApp agent dashboard.

**[Get the Windows build](https://github.com/premangshumal-cyber/whatsapp-ai-bot/actions/workflows/windows.yml)**. Sign in to GitHub, open the latest successful run and download **Rill-AI-Windows-x64** under **Artifacts**. Extract the archive for the installer, portable edition, source and checksums.

1. Install Rill AI and open it from Start. The standard Windows build requires Microsoft Edge. Python and Node.js are unnecessary for basic use.
2. Wait for **Model ready**. Rill reuses the registered model. On a laptop with about 6 GB of RAM, start with **Ultra Lite** and send a short question.
3. To read a file, choose **PDF and Documents → Attach**. To try the WhatsApp dashboard offline, choose **WhatsApp Bot → Local practice**.
4. For an eligible personal WhatsApp agent, enable online tools in Settings and enter the agent key inside Rill. Sending stays off until a sender is approved and replies are enabled.

[Installation and building](INSTALLATION.md) · [User guide](USER-GUIDE.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Test report](TEST-REPORT.md) · [Feature tracker](FEATURE-TRACKER.md) · [Security and privacy](SECURITY.md) · [Engineering decisions](DECISIONS.md) · [Changelog](CHANGELOG.md)
