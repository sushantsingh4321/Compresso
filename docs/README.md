# Compresso documentation

Compresso shows how many tokens a text costs with each model's own tokenizer, and suggests
edits that make it shorter without changing what it says. Every edit is shown, checked and
yours to accept or reject.

## Using Compresso

- [Product overview](product/overview.md): what Compresso does, and what it does not do.
- [Getting started](guides/getting-started.md): count, optimize, review, save.
- [Optimization levels and modes](guides/optimization-levels.md): Conservative, Balanced,
  Aggressive; text and prompt mode.
- [Meaning checks](guides/verification.md): what verification catches and what it can't.
- [Models and token counts](guides/models.md): which tokenizers run, and how exact each count is.
- [Sign-in and accounts](guides/authentication.md): password, Google, GitHub, sessions.
- [Troubleshooting](guides/troubleshooting.md): every error code and what to do about it.

## Building with the API

- [API tutorial](guides/api-tutorial.md): curl, Python and JavaScript.
- [Public API (API keys)](api/public-api.md): what a key can do, limits, what is recorded.
- [API reference](api/README.md): every endpoint. The live schema is at `/api/docs`.

## Running a Compresso server

- [Development setup](development/setup.md)
- [Environment variables](reference/environment.md) (generated from the code)
- [Database](reference/database.md) (generated from the models)
- [Deployment on AWS](deployment/README.md) and [security and load testing](deployment/testing.md)
- [Administration](guides/administration.md): users, plans, invitations, feedback, errors.
- [Support runbook](operations/support.md) and [launch checklist](operations/launch-checklist.md)
- [Provider keys](security/provider-keys.md) and [security notes](security/phase-0.md)

## How it works

- [Architecture overview](architecture/overview.md) and its decision records
- [Tokenizer support](architecture/tokenizer-support.md)
- [Optimization and verification](architecture/optimization.md)
- [Comparison, cost and history](architecture/comparison-and-history.md)
- [Documents, projects, privacy and sign-in](architecture/workspace-data.md)
- [Plans and administration](architecture/plans-and-admin.md)
- [Private beta](architecture/private-beta.md)
