## 1. Specification Updates

- [x] 1.1 Update `openspec/specs/cognito-auth/spec.md` callback URL to `/oauth/openid/callback`

## 2. Implementation Updates

- [x] 2.1 Update `librechat_cdk/stacks/auth_stack.py` line 39 callback URL to `/oauth/openid/callback`

## 3. Verification

- [x] 3.1 Run `cdk synth` to verify no errors
- [x] 3.2 Verify callback URL in synthesized CloudFormation template