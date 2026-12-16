# Security policy

BRAIN runs on your own computer and listens on `127.0.0.1` by default. Remote access from phones or other PCs is disabled in this version.

## Reporting a vulnerability

Please do **not** open a public issue for a security problem. Use GitHub's private "Report a vulnerability" button on the Security tab of this repository, and include:

- what you found and how to reproduce it,
- the BRAIN version (see the top of the web interface or `CHANGELOG.md`),
- whether the affected computer was reachable from another device on its network.

You will get a first answer within a few days. Fixes are released as patch versions and credited in the changelog unless you prefer otherwise.

## Things worth knowing

- The Home Assistant token and Tuya project credentials are stored locally and are never sent back to the web interface.
- Tuya device commands and status requests go to Tuya Cloud when that integration is configured.
- Phone access is disabled in this version.
- The language model runs locally through Ollama.
