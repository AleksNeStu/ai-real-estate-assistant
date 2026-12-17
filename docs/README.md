# Documentation Index

Welcome to the documentation for the AI Real Estate Assistant.

## Architecture
- **[Architecture](architecture/ARCHITECTURE.md)**: System design, components, and data flow.
- **[Agent System](architecture/agent-system.md)**: Query analysis, agent routing, and the tools
  behind the assistant.
- **[Design System](design-system/)**: the palette in both themes, the type scale, the three
  measures and the 23 primitives — built from the code, so drift is visible.
  Open [the artifact](design-system/index.html) in a browser.
- **[Reasoning log](reasoning/)**: the derivation behind the decisions that changed how the
  product behaves — starting with
  [the interface ships in nine languages and is maintained in two of them](reasoning/2026-11-09-maintained-locales.md),
  and continuing with
  [the Russian catalogue joins the maintained set](reasoning/2026-11-24-maintained-locales-ru.md).

## User
- **[User Guide](user/USER_GUIDE.md)**: How to use the application.
- **[Tools Guide](user/USER_GUIDE_TOOLS.md)**: How to use Tools.
- **[Pricing from notarial deeds](guides/pricing-from-notarial-deeds.md)**: how a place is
  valued against the official register of notarial prices — the comparable set, the period,
  the comparison area, and where the register stops.

## Development
- **[Developer Guides](guides/)**: Comprehensive guides for setup, testing, and deployment.
  - [Local Development](guides/local-development.md) - Set up your dev environment
  - [Environment Setup](guides/environment-setup.md) - Configure environment variables
  - [Testing](guides/testing.md) - Run tests and coverage
  - [Deployment](guides/deployment.md) - Deploy to production
  - [CI/CD](guides/ci-cd.md) - Understanding the pipeline
  - [Troubleshooting](guides/troubleshooting.md) - Common issues and solutions
- **[Quickstart](development/QUICKSTART.md)**: Run locally fast.
- **[Developer Notes](development/DEVELOPER_NOTES.md)**: Practical dev notes and CI parity.
- **[Project Structure](development/PROJECT_STRUCTURE.md)**: Directory layout explanation.
- **[Contributing](development/CONTRIBUTING.md)**: Development setup and guidelines.
- **[Troubleshooting](development/TROUBLESHOOTING.md)**: Common issues and fixes.
- **[Testing](testing/TESTING_GUIDE.md)**: Testing strategy and commands.

## Deployment
- **[Deployment](deployment/DEPLOYMENT.md)**: Production deployment guide.

## Process
- **[Community issue drafts](../.github/ISSUE_DRAFTS/)**: the "good first issue" drafts that are
  still open — an iCal export for saved searches, an email MCP connector, and a Telegram
  connector for saved searches.

## API
- **[API Reference](api/API_REFERENCE.md)**: Backend API documentation.
- `api/openapi.json`: Snapshotted OpenAPI schema.

## Operations
- **[Accepted Security Risks](operations/security/accepted-risks.md)**: The canonical register of consciously accepted dependency risks.

## Security
- **[Security Policy](../SECURITY.md)**: Reporting a vulnerability.
- **[Security Architecture](security/SECURITY.md)**: Layers, auth, and hardening details.

## Reviews
- **[Project Review (2026-11-06)](reviews/2026-11-06-ai-real-estate-assistant.md)**: Full repo audit — findings and status.

## Scripts
- **[Local Development Scripts](scripts/LOCAL_DEVELOPMENT.md)**: One-command start helpers.
