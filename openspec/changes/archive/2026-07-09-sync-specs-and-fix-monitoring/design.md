## Context

The project uses an `openspec` framework to maintain a source of truth for system requirements. A recent analysis revealed that the specifications in `openspec/specs/` have diverged from the actual implementation in the CDK codebase. Specifically, discrepancies exist in Cognito OIDC configuration, Aurora PostgreSQL versions and secret paths, and the Redis architectural pattern. Furthermore, the Monitoring spec requires `cdk-nag` and strict tagging, which are currently missing from the implementation.

## Goals / Non-Goals

**Goals:**
- Align `openspec/specs/` with the current production-like implementation.
- Introduce `cdk-nag` into the synthesis process to enforce AWS best practices.
- Implement mandatory resource tagging (`Project`, `Environment`, `ManagedBy`) across all stacks.

**Non-Goals:**
- Changing the current architectural decisions (e.g., moving back to Redis sidecars).
- Upgrading the Aurora DB version beyond 15.4 at this time.

## Decisions

- **cdk-nag Implementation**: Use `Aspects.of(app).add(AwsSolutionsChecks())` in `app.py`. This ensures that all stacks are validated against the same security baseline.
- **Tagging Strategy**: Use the global `cdk.Tags` API in `app.py` to apply tags to the entire app scope, ensuring complete coverage of all provisioned resources.
- **Spec Synchronization**: Treat the currently deployed code as the "source of truth" for this sync, as the current infrastructure is stable and functional.

## Risks / Trade-offs

- **cdk-nag Noise**: Enabling `AwsSolutionsChecks` may surface many warnings for existing resources.
  - Mitigation: Review findings during synth and implement fixes for `Error` level issues; use `nag.SuppressWarnings` for acceptable risks.
- **Tagging Overwrites**: Global tags may overwrite stack-specific tags if not handled carefully.
  - Mitigation: Use `cdk.Tags` at the app level as it is the recommended way for global metadata.
