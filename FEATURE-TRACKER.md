# Rill AI implementation tracker

Initial audit: both supplied archives and their launchers, tests and dependencies reviewed. The desktop server used an 8,192-token default, browser-only history and process-lifetime document and speech caches. The separate WhatsApp worker could call Ollama concurrently with desktop chat. Terminal QR pairing required an additional Chromium process.

Priorities: share one cancellable inference engine, persist records, build the desktop shell, implement personal agent pairing, exercise all three together and verify packaging. Windows hardware and account acceptance require a real device.
