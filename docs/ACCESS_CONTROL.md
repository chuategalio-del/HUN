# HUN Access Control v1

## Authority model
- Founder: supreme platform authority, subject to authenticated server-side identity.
- HUN Core: coordination and task dispatch only.
- Specialist AI roles: least-privilege capabilities limited to their domain.
- Unknown roles and unknown actions are denied by default.
- AI roles cannot self-grant capabilities.

## Risk gates
- Low: allowed only when explicitly assigned to the role.
- Guarded: requires a Founder approval decision in this milestone.
- High / critical: denied to AI roles and marked as requiring explicit Founder approval.
- Approval is not an execution token. A future workflow must bind approval to exact action, resource, parameters, expiry, and a one-time nonce.

## Protected operations
Deployment, customer publishing, data export/deletion, user deletion, billing changes, secret access/rotation, access grants/revocations, and policy changes are gated.

## Current implementation boundary
The app/access_control.py module is a deterministic policy evaluator; it does not execute operations and does not authenticate a principal by itself. Callers must authenticate identity before evaluating policy. The 002_access_control.sql migration adds principal registry and append-only audit storage, but creates no active AI principals and no permission grants. Do not treat this milestone as a complete production authorization gateway.

## Next requirements
1. Bind every request to a verified service identity and short-lived credential.
2. Persist every decision in hun_access_audit from a trusted server-side gateway.
3. Implement Founder approval with action/parameter binding and replay protection.
4. Add tests, monitoring, key rotation, and deployment hardening before enabling AI execution.
