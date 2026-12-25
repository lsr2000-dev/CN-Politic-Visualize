import type { Scope, Source } from "./dossier.ts";
import type { WindowStatus } from "./organizationHistory.ts";

export const styles = {
  administrative_parent: { color: "#66c9b6", dash: "" },
  leadership: { color: "#dfb56e", dash: "" },
  guidance: { color: "#80b3ec", dash: "6 4" },
  supervision: { color: "#f08676", dash: "5 4" },
  hosted_by: { color: "#9dcf82", dash: "7 3 1 3" },
  navigation: { color: "#a2aab6", dash: "2 4" },
};
export type Kind = keyof typeof styles;
export type Filter = Kind | "all";
export interface Node {
  id: string; name: string; short_name?: string; aliases: string[];
  status: WindowStatus | null; directory_only: boolean; verification_status?: string;
  team?: string | null;
  assignments: { tenure_id: number; officer_id: number; officer_name: string; title: string;
    position_uid: string; is_acting: boolean; is_concurrent: boolean; verified: boolean }[];
}
interface Connection {
  from_org: string; to_org: string; start_date: string; end_date: string | null;
}
interface Relation extends Connection {
  id: string; kind: Exclude<Kind, "navigation">; scope: string; source_id: number;
  locator?: string; verified?: boolean; start_basis?: string;
}
export interface GraphSnapshot {
  entry_points: Record<string, string>;
  scope: Scope; as_of: string; dataset_version: string;
  nodes: Node[]; relations: Relation[]; navigation: Connection[]; sources: Source[];
}
export type Edge = Relation | Connection & { kind: "navigation" };
export type Direction = "incoming" | "outgoing";
export interface Link {
  key: string; edge: Edge; neighbor: Node; direction: Direction;
}
export function edgeKey(edge: Edge) {
  return edge.kind === "navigation"
    ? JSON.stringify(["navigation", edge.from_org, edge.to_org, edge.start_date])
    : JSON.stringify(["relation", edge.id]);
}
export function neighborhood(snapshot: GraphSnapshot, id: string) {
  const nodes = new Map(snapshot.nodes.map(n => [n.id, n]));
  const links: Link[] = [];
  function add(edge: Edge) {
    if (edge.from_org !== id && edge.to_org !== id) return;
    const inbound = edge.to_org === id;
    const neighbor = nodes.get(inbound ? edge.from_org : edge.to_org);
    if (!neighbor) return;
    links.push({ key: edgeKey(edge), edge, neighbor, direction: inbound ? "incoming" : "outgoing" });
  }
  for (const edge of snapshot.relations) add(edge);
  for (const edge of snapshot.navigation) add({ ...edge, kind: "navigation" });
  return { focus: nodes.get(id), links };
}

export function matches(link: Link, filter: Filter) {
  return filter === "all" ? link.edge.kind !== "navigation" : link.edge.kind === filter;
}
export function searchNodes(nodes: Node[], text: string) {
  const needle = text.trim().toLowerCase();
  if (!needle) return [];
  return nodes.flatMap(n => {
    const fields = [n.id, n.name, n.short_name ?? "", ...n.aliases].map(f => f.toLowerCase());
    if (!fields.some(f => f.includes(needle))) return [];
    return [{ node: n, order: fields.includes(needle) ? 0 : fields.some(f => f.startsWith(needle)) ? 1 : 2 }];
  }).sort((a,b) => a.order - b.order).map(r => r.node);
}

export const authorities = (Object.keys(styles) as Kind[]).filter(k => k !== "navigation");
export function defaultLayers(snapshot: GraphSnapshot, root: string): Kind[] {
  const { links } = neighborhood(snapshot, root);
  return links.length && links.every(l => l.edge.kind === "navigation") ? ["navigation"] : [...authorities];
}

export interface Branch {
  key: string; direction: Direction; count: number; open: boolean;
}
export interface TreeNode {
  org: Node; level: number; x: number; y: number; branches: Branch[];
}
export interface Wire {
  key: string; edge: Edge; path: string; from: Node; to: Node;
}
export const cardWidth = 164, cardHeight = 52;

// The first path determines placement only. Preserve other parents, cycles and
// each separately sourced relation, even when both endpoints coincide.
export function buildTree(snapshot: GraphSnapshot, root: string, kinds: Kind[], horizontal: boolean,
  depth: number, overrides: ReadonlyMap<string, boolean> = new Map()) {
  const orgs = new Map(snapshot.nodes.map(n => [n.id, n]));
  const adjacency = { incoming: new Map<string, Edge[]>(), outgoing: new Map<string, Edge[]>() };
  const active: Edge[] = kinds.includes("navigation")
    ? snapshot.navigation.map(e => ({ ...e, kind: "navigation" }))
    : snapshot.relations.filter(e => kinds.includes(e.kind));
  for (const e of active) {
    if (!orgs.has(e.from_org) || !orgs.has(e.to_org)) continue;
    const { incoming, outgoing } = adjacency;
    if (!incoming.has(e.to_org)) incoming.set(e.to_org, []);
    if (!outgoing.has(e.from_org)) outgoing.set(e.from_org, []);
    incoming.get(e.to_org)!.push(e);
    outgoing.get(e.from_org)!.push(e);
  }

  const seen = new Map<string, TreeNode>();
  const edges = new Map<string, Edge>();
  const descendants = new Map<string, TreeNode[]>();
  const incomingKind = new Map<string, Kind>();
  const stacked = new Set<string>();
  function insert(id: string, level: number) {
    const n: TreeNode = { org: orgs.get(id)!, level, x: 0, y: 0, branches: [] };
    seen.set(id, n);
    return n;
  }
  const start = insert(root, 0);
  const directions = ["outgoing", "incoming"] as const;
  const keyFor = (n: TreeNode, dir: Direction) => dir + ":" + n.org.id;
  // Each side follows only its own direction. A shared ancestor is traversed once.
  for (const node of seen.values()) {
    for (const dir of directions) {
      const out = dir === "outgoing";
      if ((out && node.level < 0) || (!out && node.level > 0)) continue;
      const links = adjacency[dir].get(node.org.id);
      if (!links?.length) continue;
      const key = keyFor(node, dir);
      const open = overrides.get(key) ?? Math.abs(node.level) < depth;
      node.branches.push({ key, direction: dir, count: links.length, open });
      if (!open) continue;
      const children: TreeNode[] = [];
      for (const e of links) {
        edges.set(edgeKey(e), e);
        const id = out ? e.to_org : e.from_org;
        if (!seen.has(id)) {
          incomingKind.set(id,e.kind);
          children.push(insert(id, node.level + (out ? 1 : -1)));
        }
      }
      descendants.set(key, children);
    }
  }
  const pitch = horizontal ? 74 : 202;
  const step = horizontal ? 260 : 128;
  for (const dir of directions) {
    const sign = dir === "outgoing" ? 1 : -1;
    let cursor = 0;
    function move(n: TreeNode, breadth: number, distance: number) {
      n.x = horizontal ? distance : breadth;
      n.y = horizontal ? breadth : distance;
    }
    function place(n: TreeNode) {
      const first = cursor;
      const children = descendants.get(keyFor(n, dir)) ?? [];
      const terminals = children.filter(c => !descendants.get(keyFor(c, dir))?.length);
      if (!horizontal && terminals.length > 5) {
        // Pack sibling leaves along vertical rails. Never invent grouping institutions.
        const leaves = new Set(terminals);
        children.filter(c => !leaves.has(c)).forEach(place);
        const byKind = new Map<Kind, TreeNode[]>();
        for (const child of terminals) {
          const kind = incomingKind.get(child.org.id)!;
          if (!byKind.has(kind)) byKind.set(kind,[]);
          byKind.get(kind)!.push(child);
        }
        const columns = Math.ceil(Math.sqrt(terminals.length));
        for (const group of byKind.values()) {
          const share = Math.max(1,Math.round(columns*group.length/terminals.length));
          const rows = Math.floor(group.length/share);
          const longer = group.length % share;
          let col = 0, row = 0;
          for (const child of group) {
            if (!row) cursor += pitch;
            move(child, cursor - pitch / 2, child.level * step + sign * row * 76);
            stacked.add(child.org.id);
            row++;
            if (row === rows + Number(col < longer)) { row = 0; col++; }
          }
        }
      } else children.forEach(place);
      if (!children.length) cursor += pitch;
      move(n, (cursor + first) / 2, n.level * step);
    }
    place(start);
    const mid = horizontal ? start.y : start.x;
    for (const n of seen.values()) {
      if (sign * n.level < 0) continue;
      if (horizontal) n.y -= mid;
      else n.x -= mid;
    }
  }
  const nodes = [...seen.values()];
  const bound = (values: number[], pad: number) => {
    const min = Math.min(...values) - pad;
    return { min, size: Math.max(...values) + pad - min };
  };
  const bx = bound(nodes.map(n => n.x), cardWidth / 2 + 34);
  const by = bound(nodes.map(n => n.y), cardHeight / 2 + 34);
  for (const n of nodes) { n.x -= bx.min; n.y -= by.min; }
  const bundles = new Map<string, Edge[]>();
  for (const e of edges.values()) {
    const key = JSON.stringify([e.from_org, e.to_org]);
    if (!bundles.has(key)) bundles.set(key, []);
    bundles.get(key)!.push(e);
  }
  const wires: Wire[] = [];
  for (const bundle of bundles.values()) {
    bundle.forEach((edge, i) => {
      const a = seen.get(edge.from_org)!, b = seen.get(edge.to_org)!;
      const off = (i - (bundle.length - 1) / 2) * Math.min(11, 32 / bundle.length);
      const path = route(a, b, horizontal, stacked, off);
      wires.push({ key: edgeKey(edge), edge, path, from: a.org, to: b.org });
    });
  }
  return { nodes, wires, width: bx.size, height: by.size, root: start };
}
export type Tree = ReturnType<typeof buildTree>;

function route(a: TreeNode, b: TreeNode, horizontal: boolean, stacked: Set<string>, off: number) {
  const w = cardWidth / 2, h = cardHeight / 2;
  // Leave the arrowhead visible next to the upstream collapse control.
  const inset = b.branches.some(branch => branch.direction === "incoming") ? 13 : 0;
  if (a.level >= b.level) {
    // A return relation must not lie on top of its forward counterpart.
    const x = Math.max(a.x,b.x) + w + 24 + off;
    return "M"+(a.x+w)+" "+(a.y-12)+" C"+x+" "+(a.y-35)+" "+x+" "+(b.y+35)+" "+(b.x+w)+" "+(b.y+12);
  }
  if (horizontal) {
    const x = (a.x + b.x) / 2;
    return "M"+(a.x+w)+" "+(a.y+off)+" C"+x+" "+(a.y+off)+" "+x+" "+(b.y+off)+" "+(b.x-w-inset)+" "+(b.y+off);
  }
  if (stacked.has(b.org.id) && b.level > 0) {
    return "M"+(a.x+off)+" "+(a.y+h)+" V"+(a.y+63+off)+" H"+(b.x-w-17+off/3)+" V"+(b.y+off)+" H"+(b.x-w);
  }
  if (stacked.has(a.org.id) && a.level < 0) {
    return "M"+(a.x-w)+" "+(a.y+off)+" H"+(a.x-w-17+off/3)+" V"+(b.y-63+off)+" H"+(b.x+off)+" V"+(b.y-h-inset);
  }
  return "M"+(a.x+off)+" "+(a.y+h)+" V"+((a.y+b.y)/2+off)+" H"+(b.x+off)+" V"+(b.y-h-inset);
}
