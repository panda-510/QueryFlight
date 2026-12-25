export type Operation = {
  name: string;
  folder: string;
  method: string;
  unsupported?: string;
  base: string;
  path: string;
  params: Record<string, string>;
  query: Record<string, string>;
  headers: Record<string, string>;
  description: string;
  expected: string;
  body: string;
  content_type: string;
  kind: string;
  key: string;
};
export type Collection = {
  title: string;
  format: string;
  version: string;
  warnings: string[];
  items: Operation[];
};
// Public templates only. Navigation retains them until refresh, no browser storage.
export const library: {
  collections: Collection[];
  selection?: {
    index: number;
    op?: Operation;
    base: string;
    id: string;
    search: string;
    method: string;
  };
  pending?: { op: Operation; base: string; id: string };
} = { collections: [] };
