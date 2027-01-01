# QueryFlight licensing and third-party notices

Aditya Panda confirmed the rights to distribute the original work and approved [Apache License 2.0](../LICENSE) for QueryFlight. See [NOTICE](../NOTICE). The project license covers original code, documentation and presentation material. Third-party components retain their own copyright and license terms.

Preserve required notices and attribution when distributing the source or presentation. The [upstream license](https://www.apache.org/licenses/LICENSE-2.0) describes redistribution in section 4. This inventory covers the reviewed source candidate. It does not clear prebuilt container images or separately bundled third-party binaries.

## Scope of the inventory

[Inventory](notices/inventory.txt) uses the [npm lock](https://github.com/panda-510/QueryFlight/blob/d47b2994f404d99741083681e00bf29b5bcdeb59/frontend/package-lock.json) for runtime packages plus Tailwind and Swagger UI and the [Python lock](https://github.com/panda-510/QueryFlight/blob/d47b2994f404d99741083681e00bf29b5bcdeb59/backend/uv.lock) with locally installed distribution metadata. Refresh after dependency changes.

- Preserve [frontend license texts](notices/frontend.txt), including the Apache-licensed class-variance-authority. The two MIT @uiw editors use the [upstream license](notices/uiw.txt) from [v4.25.14](https://github.com/uiwjs/react-codemirror/blob/v4.25.14/LICENSE). The README reuses the application's Plane mark. Keep [Lucide and Feather notices](notices/lucide.txt).
- [The docs build](https://github.com/panda-510/QueryFlight/blob/d47b2994f404d99741083681e00bf29b5bcdeb59/frontend/scripts/copy-docs.mjs) copies Swagger UI assets. Preserve its [Apache license](notices/LICENSE), [NOTICE](notices/NOTICE) and [bundle notices](notices/swagger-ui-bundle.js.LICENSE.txt). Include relevant notices in any redistributed build. Their presence in source alone does not establish inclusion in an image.
- Python includes MIT and BSD packages, MPL-2.0 certifi and LGPL-3.0-only psycopg and psycopg-binary. Preserve installed notices. Before binary redistribution review corresponding source, relinking, bundled native libraries and any modified files. Confirm conditional dependencies absent from this installation (colorama, greenlet and tzdata) on the actual target platform.
- Review the actual [image layers](https://github.com/panda-510/QueryFlight/blob/d47b2994f404d99741083681e00bf29b5bcdeb59/Dockerfile), including Python, Debian, uv, PostgreSQL services, executable tools and transitive assets before publishing binaries. This source inventory excludes a full container SBOM. The [independent template](https://github.com/panda-510/QueryFlight/blob/d47b2994f404d99741083681e00bf29b5bcdeb59/examples/day-15/README.md) is a separate upstream project.
