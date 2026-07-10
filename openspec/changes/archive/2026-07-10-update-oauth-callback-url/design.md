## Context

The LibreChat application uses AWS Cognito for OAuth2 and OpenID Connect authentication. The current implementation has an incorrect callback URL configured in the Cognito App Client. The callback URL is set to `/api/auth/callback`, but LibreChat expects OAuth callbacks at `/oauth/openid/callback`.

This mismatch prevents proper OAuth authentication flow completion.

## Goals / Non-Goals

**Goals:**
- Update the Cognito App Client callback URL to the correct LibreChat OAuth endpoint
- Update the cognito-auth specification to reflect the correct callback URL
- Ensure consistency between infrastructure code and specifications

**Non-Goals:**
- No changes to authentication logic or flow
- No changes to other Cognito configuration (user pool, SAML provider, Lambda triggers)
- No changes to logout URL or other endpoints

## Decisions

**Decision: Update callback URL from `/api/auth/callback` to `/oauth/openid/callback`**

Rationale:
- `/oauth/openid/callback` is the standard callback endpoint for LibreChat's OAuth2/OpenID implementation
- This aligns with LibreChat's documented OAuth configuration requirements
- The change is minimal and focused, reducing risk of introducing new issues

**Decision: Update both implementation and specification**

Rationale:
- Ensures infrastructure code matches the documented requirements
- Prevents future confusion or accidental reversion to incorrect URL
- Maintains spec-driven development workflow integrity

## Risks / Trade-offs

**Risk: Existing OAuth sessions may be affected during deployment**
- Mitigation: Deploy during low-traffic period; users will need to re-authenticate, which is acceptable for a security-related fix

**Risk: Callback URL mismatch if LibreChat configuration is also incorrect**
- Mitigation: Verify LibreChat's OAuth configuration expects `/oauth/openid/callback` before deployment (confirmed by user)

**Trade-off: Requires Cognito User Pool update**
- The Cognito App Client will be recreated/updated, which is a standard CloudFormation operation with minimal downtime