# Privacy and security

**Desktop API.** The service binds to IPv4 loopback. Each launch creates a random token. The app passes it through a URL fragment, removes it from the address after opening and sends it on authenticated requests. The backend validates Host and browser Origin, disables HTTP access logs, serves a fixed asset list and sends a restrictive content security policy. Local chat uses Ollama on the same computer.

**Files and generated output.** Document upload has a 25 MB limit, PDF page and extracted-text limits, and caps on expanded Office archives. SQLite stores text and metadata. Uploaded source code is read as text. Rendered messages use DOM text nodes and the local maths renderer. Rill has no model-callable command executor. Windows file permissions and disk encryption determine at-rest protection.

**Public searches.** Public search sends the query approved by the desktop user, or an explicit permitted search command from the personal agent. The normal discovery path sends neither private chat history nor attached documents. Review any personal data included when wording a query. External links open through the operating system.

**WhatsApp.** Connection is opt-in, and replies start disabled. The allowlist uses exact sender IDs. Blocking takes precedence. Unknown, repeated, stale and self-originated messages are filtered. Conversation history is scoped to account and sender, and administrative changes happen in the desktop dashboard. Media downloads require an approved HTTPS host, size and integrity checks. A send with an unknown outcome is recorded without an automatic retry. Emergency stop cancels queued work and discards pending approvals. It cannot recall a message already accepted by WhatsApp.

**Credentials and backups.** Disconnect removes the personal-agent key from active use. Use **Forget local session** to clear saved connector preferences and its cursor. Revoke a compromised key from WhatsApp. Agent conversations travel through Meta. Desktop JSON exports and the SQLite workspace contain readable private text, so choose a private folder. The portable executable and uninstall process use the same per-user data policy.

**Build verification.** The Windows workflow checks dependency consistency, tests the service and UI, runs an executable self-test and verifies silent installation and uninstall. SHA-256 hashes identify release assets. These checks do not constitute code signing or an independent penetration test.
