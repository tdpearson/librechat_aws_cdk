## 1. Configuration Update

- [x] 1.1 Add `NAT_GATEWAYS` setting to `librechat_cdk/config/settings.py` with a default of 3.
- [x] 1.2 Add `ECS_MIN_CAPACITY` setting to `librechat_cdk/config/settings.py` with a default of 2.

## 2. Network Infrastructure Update

- [x] 2.1 Update `librechat_cdk/stacks/network_stack.py` to use `Settings.NAT_GATEWAYS` for the VPC NAT Gateway count.

## 3. Application Infrastructure Update

- [x] 3.1 Update `librechat_cdk/stacks/application_stack.py` to use `Settings.ECS_MIN_CAPACITY` for the ECS service minimum capacity.

## 4. Verification

- [x] 4.1 Verify that `cdk synth` runs without errors.
- [x] 4.2 Verify that environment variables correctly override the new settings.
