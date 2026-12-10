# ViOS Micro integration

Reference: Orange Pi Zero 3 4 GB / Armbian Debian ARM64 / Chromium.
ViOS launcher: http://127.0.0.1:8765/?profile=micro. ViStream runs as a separate unprivileged user service on 127.0.0.1:8766; no guest kernel, shell bridge, GPU, or model weights needed. Local studio at /studio/ serves packaged static assets same-origin; token manually entered, kept in tab only. No CORS wildcard or token in URL. Public Pages mode only uses public metadata APIs without credentials; provider CORS/rate limits may cause partial results. No guarantee of offline data availability.

Install: from checkout run bash scripts/install-vios.sh as desktop user. It installs python3-venv using sudo, creates user venv, installs package, generates token if missing, enables user service. The token is stored locally with mode 0600. Stop: systemctl --user disable --now vistream.service. Inspect: journalctl --user -u vistream.service. For HTTPS remote deployment use a TLS proxy and explicit access policies.

Compatibility contract: vios.stream/1; REST v1 unchanged. UTF-8 evidence, source URL, SHA256, revision where available. No changes to vios.trit/1 or CVNSS4.0. Physical ARM64 validation pending. Local integration tests are mocked; real HF/GitHub calls depend on network and provider access.
