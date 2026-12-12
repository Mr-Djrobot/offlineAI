# Handoff

M1 is ready for review on feature/m1-portal. Follow README.md for a local demo. The dashboard starts empty and lists only owned projects. No shared memberships or public registration exist.

Before merge, record human security approval. Validate PostgreSQL separately and apply infrastructure default-deny egress before deployment. The local browser test intercepts page requests and the API test blocks socket connections. Neither proves host firewall policy. Review key custody, TLS, rate limits, retention and audit deletion protection before multi-user deployment.

Next milestone is M2 offline inference and orchestration. Model licensing, hardware sizing and independent security validation remain open.
