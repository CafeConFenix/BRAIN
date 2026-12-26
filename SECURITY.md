# Security policy

BRAIN's web interface is intended for local use. Remote access from phones or other PCs is disabled in this release.

## Network exposure

The Docker Compose setup publishes port 8765 on host loopback only (`127.0.0.1`). The server also checks the actual TCP peer address before trusting the HTTP `Host` header. It accepts loopback clients and the explicitly configured Docker bridge gateway used by Compose.

Do not change the port mapping to `8765:8765` or expose the container port directly to an untrusted network. The remote-access flow is not enabled. Do not rely on a spoofable `Host` header as an authentication mechanism.

If the Docker subnet conflicts with another network on your machine, change the subnet, gateway, and `BRAIN_TRUSTED_CLIENTS` value together. Keep the host port binding on `127.0.0.1`.

## Reporting a vulnerability

Please do **not** open a public issue for a security problem. Use GitHub's private "Report a vulnerability" button on the Security tab of this repository. Include the affected version, reproduction steps, and whether the machine was reachable from another device on its network.

## Things worth knowing

- Home Assistant credentials are stored locally.
- Device commands and status requests go through Home Assistant when that integration is configured.
- The language model runs locally, either through BRAIN's own bundled engine or through Ollama.
