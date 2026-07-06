## ADDED Requirements

### Requirement: Default Cross-Stack Reference Strength
The CDK project MUST be configured to use "weak" cross-stack references by default to reduce coupling between CloudFormation stacks.

#### Scenario: Configuration check
- **WHEN** `cdk synth` is executed
- **THEN** no warning regarding "No cross-stack-reference strength configured" is emitted.
