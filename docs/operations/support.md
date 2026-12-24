# Support runbook

For the people who answer Compresso's users. There is no ticketing system: requests
arrive by the support email (when `COMPRESSO_SUPPORT_EMAIL` is set, it is shown on the
Support and Privacy pages) and as in-app feedback (Administration → Beta → Feedback).

During the beta there is no committed response time, and the Support page says so. Aim to
acknowledge within two working days.

## Before you answer

- **Never ask for a password or an API key**, and if someone sends one, tell them to
  revoke or change it.
- Confirm that the requester owns the account: reply only to the account's email address.
- Administrators can't see saved results. Don't ask users to send texts unless they need to
  for the problem, and say how the text will be handled.

## Common requests

| Request | What to do |
|---|---|
| "I got an error" with a reference | Administration → Operations → Errors shows recent groups. Search the logs for the request id (CloudWatch Logs Insights: `filter request_id like "<reference>"`). |
| Can't sign in | Check the account in Administration → Users: suspended? Signed up with Google/GitHub, not a password? Password reset by email is not built: an operator can't set a password either, so a password-only user who forgot it needs a new account, or to link a provider while still signed in somewhere. |
| Provider sign-in fails | Ask for the `oauth_error` code shown and use [troubleshooting](../guides/troubleshooting.md#google-and-github-sign-in). |
| Needs an invitation | Administration → Beta → Invitations → create one for their email. |
| Reached a monthly limit | Decide whether to assign Pro or Unlimited in Administration → Users. Payments are not set up, so plans are not sold. |
| Delete my account / my data | Point them to Settings → Privacy → Delete account, which deletes everything immediately. If they can't sign in, verify ownership by email, then delete the account directly; there is no admin button for deletion, so this needs an operator with database access, running the same code path (`app/modules/account/service.py::delete_account`). |
| Export my data | Settings → Privacy → Export. |
| A result changed my meaning | Thank them, ask which rule (the rating form records it), and file it against the rule library. Flagged rules are listed under Meaning accuracy. |
| Count doesn't match my bill | See [troubleshooting → something else](../guides/troubleshooting.md#something-else). |

## Incidents

When many users are affected (the Errors view shows one group rising, or health shows a
failing check):

1. Check Administration → Operations → Health and the error groups.
2. Check the deployment: AWS ECS service events and CloudWatch alarms
   ([deployment](../deployment/README.md#operations)).
3. Roll back by redeploying the previous image tags if a release caused it.
4. Tell affected users what happened, and what (if anything) they need to do.

If personal data may have been exposed, stop and escalate to whoever is responsible for
the service's data protection before replying to anyone.
