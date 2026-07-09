# network-infra

## Modified Requirements
- Increase availability of outbound internet access for private subnets.
- Drive infrastructure lifecycle policies using an explicit environment marker.

## Specifications
- **NAT Gateways**: Set `nat_gateways=3` in the `Vpc` constructor to provide one NAT Gateway per Availability Zone.
- **Environment Flag**: Implement `Settings.ENVIRONMENT` (e.g., "DEV", "PROD").
- **Removal Policy**: Use `Settings.ENVIRONMENT` to determine `RemovalPolicy.DESTROY` vs `RemovalPolicy.RETAIN` for the logs bucket.
