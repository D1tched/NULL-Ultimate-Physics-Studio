# Security and privacy

This project runs locally and launches installed Blender/FFmpeg programs. Use trusted executables and trusted project, audio and video inputs. Configuration can select executable paths: do not load configuration files from strangers. Python and Blender worker scripts are executable code; inspect changes before running. The GUI validates bounded JSON plans and Ollama responses, but is not a security sandbox for malicious media or project inputs. Approval is a workflow control, not an authorization/security boundary. Keep dependencies updated, do not expose Ollama publicly, and run as a normal user, not administrator.

Please report vulnerabilities privately to the repository maintainer through GitHub's private vulnerability reporting if enabled. Otherwise open a minimal issue requesting a private reporting channel; don't publish exploit details or secrets. No dedicated security team or response-time guarantee is implied.

No telemetry or cloud APIs are required by the source. Optional prompt generation sends text to the local Ollama server. Output, local state and imported Foley remain on the machine. Redact logs before sharing. The static secret scan is a packaging check, not a comprehensive security assessment.
