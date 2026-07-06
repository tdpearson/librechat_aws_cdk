## ADDED Requirements

### Requirement: Writer Instance Performance Insights
The RDS Writer instance MUST have Performance Insights explicitly enabled to ensure monitoring is active regardless of cluster-level settings.

#### Scenario: Writer PI enabled
- **WHEN** `cdk synth` is executed
- **THEN** no warning regarding "Performance Insights is enabled on cluster... but disabled for instance 'writer'" is emitted.
