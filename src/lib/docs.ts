/**
 * Where a property's long-form doc page lives -- a routing convention the
 * frontend owns, not something the backend emits. The backend's job is
 * "what is true about this field" (the description text, via the schema
 * endpoints); this is "how it's presented," which has nothing to do with
 * physics and doesn't belong in shamash-server's `schemas.py`.
 *
 * docsify (served from `public/docs/`) resolves the hash portion
 * client-side, and its `alias` rewrites `properties/<Type>/<name>.md` to
 * `/v1/docs/properties/...` -- the pages ship inside shamash-core and the
 * server hands them out, so they match the engine it runs.
 */
export function docsUrl(type: string, name: string): string {
  return `/docs/#/properties/${type}/${name}`;
}

export function configDocsUrl(name: string): string {
  return `/docs/#/properties/Settings/${name}`;
}
