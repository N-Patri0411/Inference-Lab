# Distributed Inference Lab

A two-machine llama.cpp inference lab focused on the relationship between inference and network behavior. The initial milestone is a reproducible unmodified distributed baseline. The required custom TCP component will carry actual intermediate inference data in the inference path.

The PC agent coordinates architecture, integration and the root STATUS.md. The laptop agent writes separate handoffs under docs/handoffs and works on its own branch. Both agents exchange commits through this repository. Each chat is started separately by the user.

Read STATUS.md for current operational state, docs/hld for the authoritative design, docs/lld for the low-level design, and docs/reference for experiment procedures. Addresses and configurations are observations that must be rechecked.

Keep model files, credentials, build products and potentially sensitive raw captures out of the repository. Record experiment metadata and share sanitized evidence as appropriate.
