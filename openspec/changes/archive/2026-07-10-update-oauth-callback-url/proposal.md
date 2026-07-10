## Why

The OAuth callback URL currently uses `/api/auth/callback`, which is incorrect for LibreChat's OAuth2 and OpenID implementation. The correct callback URL should be `/oauth/openid/callback` to properly handle OAuth authentication flows.

## What Changes

- Update the Cognito App Client callback URL from `/api/auth/callback` to `/oauth/openid/callback`
- Update the cognito-auth specification to reflect the correct callback URL

## Capabilities

### New Capabilities
<!-- None - this is a correction to existing implementation -->

### Modified Capabilities
<!-- Existing capabilities whose REQUIREMENTS are changing -->
- `cognito-auth`: Update OIDC App Client callback URL requirement from `/api/auth/callback` to `/oauth/openid/callback`

## Impact

- **Code**: `librechat_cdk/stacks/auth_stack.py` - line 39 callback URL
- **Specs**: `openspec/specs/cognito-auth/spec.md` - requirement for callback URL
- **Infrastructure**: Cognito User Pool App Client will be updated on next deployment
- **LibreChat**: OAuth authentication will use the correct callback endpoint