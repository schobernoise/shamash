export function docsUrl(type: string, name: string): string {
  return `/docs/#/properties/${type}/${name}`;
}

export function configDocsUrl(name: string): string {
  return `/docs/#/properties/Settings/${name}`;
}
