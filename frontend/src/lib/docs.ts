/**
 * Where a property's long-form doc page lives -- a routing convention the
 * frontend owns, not something the backend emits. The backend's job is
 * "what is true about this field" (the description text, via the schema
 * endpoints); this is "how it's presented," which has nothing to do with
 * physics and doesn't belong in `api/schemas.py`.
 *
 * docsify (served from `frontend/public/docs/`) resolves the hash portion
 * client-side and fetches `properties/<Type>/<name>.md` relative to
 * `docs/index.html` -- a plain static file, present only for the
 * properties this round seeded content for.
 */
export function docsUrl(type: string, name: string): string {
  return `/docs/#/properties/${type}/${name}`;
}

export function configDocsUrl(name: string): string {
  return `/docs/#/properties/Settings/${name}`;
}
