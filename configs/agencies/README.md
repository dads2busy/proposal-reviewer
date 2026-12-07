# Sponsor bases

A base is a config that holds what one sponsor applies to every solicitation: its
standing criteria (each with an `id`), keywords, required elements and context. A
config for a single opportunity names it with `extends: agencies/<name>.yaml` and
lists only what that solicitation adds, overrides or drops. A person reviews each
base once against the sponsor's published review criteria; after that, drafting
for the sponsor needs only a check of the differences. To add one, write
`configs/agencies/<name>.yaml` (no `extends`, every criterion with a unique `id`),
add a row to `SPONSORS` in `draft_config.py` with patterns that detect the
sponsor, and add tests that load it. Do not commit the sponsor's PDFs.
