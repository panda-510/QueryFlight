import { read, save } from "./vault";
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
// Runtime overrides stay in this document. Only reviewed templates are saved.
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

export function restoreLibrary() {
  library.collections = read("collections", []);
  const { index, position } = read("selection", { index: 0, position: -1 });
  const collection = library.collections[index];
  if (collection) {
    const op = collection.items[position];
    library.selection = {
      index,
      op,
      base: op?.base ?? "",
      id: "",
      search: "",
      method: "",
    };
  }
}
export function saveLibrary(items: Collection[]) {
  library.collections = items;
  // Runtime overrides and original documents never enter this projection.
  return save(
    "collections",
    items.map((c) => ({
      ...c,
      items: c.items.map((o) => ({
        ...o,
        headers: {},
        body: o.body ? "{{body}}" : "",
      })),
    })),
  );
}
