import test from "node:test";
import assert from "node:assert/strict";
import { matches, neighborhood, buildTree, defaultLayers, authorities, searchNodes } from "../src/utils/organizationGraph.ts";

const nodes = [
  { id: "org:a", name: "同名机构", aliases: ["曾用名"] },
  { id: "org:b", name: "同名机构", short_name: "乙", aliases: [] },
  { id: "group:a", name: "目录", aliases: [], directory_only: true },
];
const edge = { from_org: "org:a", to_org: "org:b", start_date: "2023-01-01", end_date: null };
const snapshot = {
  nodes,
  relations: [
    { ...edge, kind: "administrative_parent", id: "one" },
    { ...edge, kind: "guidance", id: "two" },
    { ...edge, kind: "hosted_by", id: "three" },
    { ...edge, kind: "hosted_by", id: "four" },
    { ...edge, from_org: "org:b", to_org: "org:a", id: "five", kind: "supervision" },
  ],
  navigation: [{ ...edge }, { ...edge, from_org: "group:a" }],
};

test("同名机构、简称和别名搜索保留独立 ID", () => {
  assert.deepEqual(searchNodes(nodes, "同名机构").map(n => n.id), ["org:a","org:b"]);
  assert.equal(searchNodes(nodes, " 曾用名 ")[0].id, "org:a");
  assert.equal(searchNodes(nodes, "乙")[0].id, "org:b");
  assert.equal(searchNodes(nodes, "ORG:B")[0].id, "org:b");
  assert.deepEqual(searchNodes(nodes, " "), []);
});

test("切换中心保留原方向，平行关系独立，目录不计入权责", () => {
  const a = neighborhood(snapshot, "org:a"), b = neighborhood(snapshot, "org:b");
  assert.equal(b.focus.id, "org:b");
  assert.equal(new Set(b.links.map(l => l.key)).size, 7);
  assert.equal(b.links.filter(l => matches(l, "all")).length, 5);
  assert.equal(b.links.filter(l => matches(l, "navigation")).length, 2);
  assert.equal(b.links.filter(l => l.direction === "incoming" && matches(l, "hosted_by")).length, 2);
  assert.equal(b.links.filter(l => l.direction === "outgoing" && matches(l, "supervision")).length, 1);
  for (const link of a.links) {
    const reverse = b.links.find(r => r.key === link.key);
    assert.notEqual(reverse.direction, link.direction);
    assert.equal(reverse.neighbor.id, a.focus.id);
    assert.deepEqual(reverse.edge, link.edge);
  }
  const group = neighborhood(snapshot, "group:a");
  assert.equal(group.links.filter(l => matches(l, "all")).length, 0);
});

test("同级 81 个机构分列展示，无重复、分页或丢失", () => {
  const children = Array.from({ length:81 }, (_,i) => ({id:"child:"+i}));
  const relations = children.map(n => ({...edge, id:n.id, to_org:n.id, kind:"leadership"}));
  const graph = {...snapshot, nodes:[...nodes,...children], relations};
  const tree = buildTree(graph, "org:a", authorities, false, 1);
  assert.equal(tree.nodes.length,82);
  assert.equal(tree.wires.length,81);
  assert.equal(new Set(tree.nodes.map(n=>[n.x,n.y].join())).size,82);
  assert.ok(tree.width < 2000);
  assert.equal(buildTree(graph, "org:a", authorities, false, 0).nodes.length,1);
});

test("多选权责保留双向、平行和成环的连线，目录始终隔离", () => {
  const tree = buildTree(snapshot, "org:a", ["hosted_by","guidance","supervision"], true, 10);
  assert.equal(tree.nodes.length,2);
  assert.equal(new Set(tree.wires.map(w=>w.path)).size,4);
  assert.deepEqual(tree.wires.map(w=>w.edge.id),["two","three","four","five"]);
  assert.deepEqual(defaultLayers(snapshot,"group:a"),["navigation"]);
  const directory = buildTree(snapshot,"org:b",["navigation","guidance"],false,5);
  assert.equal(directory.wires.length,2);
  assert.ok(directory.wires.every(w=>w.edge.kind==="navigation"));
});

test("多条路径共用一个机构，收起其中一支保留其余依据", () => {
  const graph = { nodes:[..."abcd"].map(id=>({id})), navigation:[],
    relations:["ab","ac","bd","cd"].map(id=>({id,from_org:id[0],to_org:id[1],kind:"leadership"})) };
  for (const horizontal of [true,false]) {
    const one = buildTree(graph,"a",authorities,horizontal,1);
    assert.equal(one.nodes.length,3);
    const all = buildTree(graph,"a",authorities,horizontal,2);
    assert.equal(all.nodes.length,4);
    assert.equal(all.wires.length,4);
    const folded = buildTree(graph,"a",authorities,horizontal,2,new Map([["outgoing:b",false]]));
    assert.deepEqual(folded.wires.map(w=>w.edge.id),["ab","ac","cd"]);
    assert.equal(folded.nodes.length,4);
    const reverse = buildTree(graph,"d",authorities,horizontal,2);
    assert.equal(reverse.wires.length,4);
    assert.equal(reverse.nodes.find(n=>n.org.id==="a").level,-2);
  }
});
