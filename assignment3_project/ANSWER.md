# Assignment 3: A project I'm proud of

**Project:** RedSim, a MITRE ATT&CK adversary simulation platform
**Link:** https://github.com/Pzycokid/redsim

RedSim runs scripted attack scenarios (APT29, ransomware, insider threat, supply chain and 9 more) against an isolated lab. It produces the telemetry a real intrusion would leave behind, so a SOC can check whether its SIEM rules and playbooks actually fire.

## Why it was hard

1. **Realistic but safe.** Every one of the 9 ATT&CK modules (T1082 → T1070) had to produce believable attacker telemetry for Wazuh/Suricata to detect, while containing no exploit or malware at all. That meant a `SAFE_MODE` executor and benign simulation primitives, not real offensive code.
2. **A scenario engine, not a script.** Thirteen JSON scenarios are validated against a schema, ordered along the kill chain, and *augmented* automatically when a tactic is missing. A cumulative risk score and ATT&CK mapping are produced for every run.
3. **Closing the loop end to end.** The output (JSON-Lines logs, JSON and PDF reports) had to be consumed by my blue-team projects (wazuh-soc-lab, suricata-ids-lab, blueshield). CI runs flake8, a Bandit security scan and scenario-schema checks on every push.
