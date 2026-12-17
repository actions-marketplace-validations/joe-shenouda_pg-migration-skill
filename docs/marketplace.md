# GitHub Marketplace listing

`pg-migration-skill` is published on the GitHub Marketplace: https://github.com/marketplace/actions/pg-migration-skill

## Listing details

- Latest Marketplace version: `v0.3.2`
- Type: composite GitHub Action at the repository root (`action.yml`)
- Categories: primary **Code quality**, secondary **Security**
- Branding: shield, blue
- Action steps and workflows are pinned to commit SHAs
- Install snippet:
  ```yaml
  - uses: joe-shenouda/pg-migration-skill@v0.3.2
  ```

## Release checklist for future versions

1. Ensure CI on `main` is green: skill spec, 40 evals, unit tests, MCP build/audit/test, live PostgreSQL 17 integration and composite Action self-test.
2. Confirm `action.yml` metadata is unchanged or valid, and pin any new actions to commit SHAs.
3. Create a release with a semantic version tag (for example `v0.3.3`).
4. Edit the release, tick **Publish this release to the GitHub Marketplace**, keep categories **Code quality** / **Security**, and click **Update release** with two-factor authentication.
5. Verify https://github.com/marketplace/actions/pg-migration-skill shows the new version and update the install snippet in README.
