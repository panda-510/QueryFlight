# Licensing review for the owner

**Pending decision.** No project license has been granted here. The repository was private at inspection. Before inviting public reuse, confirm authorship, employer permissions, customer confidentiality, screenshot rights and contributor consent. A scan cannot establish title. See [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).

Consider [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) for broad commercial adoption with an express contributor patent grant (`3) and established redistribution and notice terms (`4). [MIT](https://opensource.org/license/mit) is a shorter alternative. The owner must decide, identify the copyright holder and authorize any project license file. This is a packaging checklist, not legal clearance.

## Scope of the inventory

[Inventory](notices/inventory.txt) uses the [npm lock](../frontend/package-lock.json) for runtime packages plus Tailwind and Swagger UI and the [Python lock](../backend/uv.lock) with locally installed distribution metadata. Refresh after dependency changes.

- Preserve [frontend license texts](notices/frontend.txt), including the Apache-licensed class-variance-authority. The two MIT @uiw editors use the [upstream license](notices/uiw.txt) from [v4.25.14](https://github.com/uiwjs/react-codemirror/blob/v4.25.14/LICENSE). The README reuses the application's Plane mark. Keep [Lucide and Feather notices](notices/lucide.txt).
- [The docs build](../frontend/scripts/copy-docs.mjs) copies Swagger UI assets. Preserve its [Apache license](notices/LICENSE), [NOTICE](notices/NOTICE) and [bundle notices](notices/swagger-ui-bundle.js.LICENSE.txt). Include relevant notices in any redistributed build. Their presence in source alone does not establish inclusion in an image.
- Python includes MIT and BSD packages, MPL-2.0 certifi and LGPL-3.0-only psycopg and psycopg-binary. Preserve installed notices. Before binary redistribution review corresponding source, relinking, bundled native libraries and any modified files. Confirm conditional dependencies absent from this installation (colorama, greenlet and tzdata) on the actual target platform.
- Review the actual [image layers](../Dockerfile), including Python, Debian, uv, PostgreSQL services, executable tools and transitive assets before publishing binaries. This source inventory excludes a full container SBOM. The [independent template](../examples/day-15/README.md) is a separate upstream project.
