# GitHub Marketplace listing notes

`pg-migration-skill` is a composite GitHub Action at the repository root (`action.yml`).

## Metadata status

- Public repository: yes
- Single root `action.yml`: yes (`name`, `description`, `author`, branding icon `shield`, colour `blue`)
- Action name `pg-migration-skill`: no existing Marketplace listing found at https://github.com/marketplace/actions/pg-migration-skill
- Actions used by the composite action are pinned to commit SHAs
- Categories: primary **Code quality**, secondary **Security**

## Publishing steps (repository owner, GitHub web UI)

1. Open `action.yml` on GitHub and click **Draft a release** from the Marketplace banner (or edit an existing release).
2. Under **Release Action**, select **Publish this Action to the GitHub Marketplace**.
3. If the checkbox is disabled, accept the GitHub Marketplace Developer Agreement (repository owner only).
4. Select **Primary Category: Code quality** and **Secondary Category: Security**.
5. Confirm the tag (for example `v0.3.1` or a newer release tag) and title, then click **Publish release** with two-factor authentication.

GitHub does not expose Marketplace listing creation through the REST API; this final step needs the owner's browser session, agreement acceptance and 2FA.

## After publishing

- Add the Marketplace badge and install link to the README.
- Verify the listing at https://github.com/marketplace/actions/pg-migration-skill.

## Release checklist

- CI on `main` passes: skill spec, evals, unit tests, MCP build/test, live PostgreSQL 17 integration and composite Action self-test.
- `action.yml` metadata validates on the release form.
- Version tag matches the README Action snippet; npm package version stays documented in `CHANGELOG.md` and README.
