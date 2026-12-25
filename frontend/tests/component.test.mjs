import test from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";
import { createSSRApp } from "vue";
import { renderToString } from "vue/server-renderer";

const root = fileURLToPath(new URL("..", import.meta.url));

function sampleCareer() {
  return {
    officer: { id: 1, name: "测试人物" },
    range: { from: "2012-11-08", to: "2026-10-24", coverage_end: "2026-10-24", requested_to: null },
    lanes: [
      {
        key: "1",
        label: "地方",
        full_label: "地方",
        order: 1,
        spans: [
          { tenure_id: 1, region_code: "310000", region_name: "上海市", start_date: "2018-01-01", end_date: "2020-12-31", title: "上海市市长" },
        ],
      },
    ],
    events: [],
    context: null,
    summary: { span_count: 1, province_count: 1, acting_count: 0, total_days: 1000 },
    coverage: { as_of: "2026-10-24", coverage_start: "2012-11-08", coverage_end: "2026-10-24" },
  };
}

test("TrajectoryStrip component renders trajectory summary and empty state", async () => {
  const server = await createServer({
    root,
    appType: "custom",
    logLevel: "silent",
    server: { middlewareMode: true },
  });
  try {
    const { default: TrajectoryStrip } = await server.ssrLoadModule("/src/components/TrajectoryStrip.vue");
    const rendered = await renderToString(createSSRApp(TrajectoryStrip, { career: sampleCareer() }));
    assert.match(rendered, /地理迁移轨迹/);
    assert.match(rendered, /上海市/);
    assert.match(rendered, /节点 1/);
    const empty = await renderToString(createSSRApp(TrajectoryStrip, {
      career: { ...sampleCareer(), lanes: [], summary: { ...sampleCareer().summary, span_count: 0 } },
    }));
    assert.match(empty, /暂无跨地区任职记录/);
  } finally {
    await server.close();
  }
});

test("IdentityBands renders one segmented strip per identity track", async () => {
  const server = await createServer({
    root,
    appType: "custom",
    logLevel: "silent",
    server: { middlewareMode: true },
  });
  try {
    const { default: IdentityBands } = await server.ssrLoadModule("/src/components/IdentityBands.vue");
    const band = (role, role_label, organization_id, start_date, end_date, track = "central_party") => ({
      source: "membership", kind: "membership", band_id: `${role}:${start_date}`,
      record_id: start_date, record_ids: [start_date], label: role_label, title: role_label,
      role, role_label, base_label: role_label, organization_id, term_labels: [], terms: [],
      start_date, end_date, start_precision: "day", end_precision: null,
      bounds: [start_date, start_date, end_date, end_date], end_state: end_date ? "bounded" : "open",
      status: "active", status_label: "在任", track, track_label: "中央党内身份", refs: [], fields: {},
    });
    const rendered = await renderToString(createSSRApp(IdentityBands, {
      bands: [
        band("member", "中央委员", "party:central_committee", "2012-11-15", null),
        band("politburo_standing", "中央政治局常委", "party:politburo_standing", "2017-10-25", null),
      ],
      range: { coverage_start: "2012-01-01", coverage_end: "2026-10-24" },
      asOf: "2026-10-24",
    }));
    assert.match(rendered, /党内身份/);
    assert.match(rendered, /非职务/);
    assert.match(rendered, /中央党内身份/);
    assert.match(rendered, /中央委员/);
    assert.match(rendered, /中央政治局常委/);
    assert.match(rendered, /2012-11-15 — 2017-10-24/);
    assert.match(rendered, /2017-10-25 — 至今/);
    assert.match(rendered, /identity-year/);
    assert.match(rendered, />2012</);
    assert.equal((rendered.match(/identity-track"/g) ?? []).length, 1);
  } finally {
    await server.close();
  }
});

test("Source citations render as collapsed annotations instead of primary content", async () => {
  const server = await createServer({
    root,
    appType: "custom",
    logLevel: "silent",
    server: { middlewareMode: true },
  });
  try {
    const { default: OrganizationCitation } = await server.ssrLoadModule("/src/components/OrganizationCitation.vue");
    const source = {
      id: 22, title: "中国共产党第十八届中央委员会候补委员名单",
      publisher: "浙江政协", url: "https://example.com/list", published_at: "2012-11-15",
    };
    const rendered = await renderToString(createSSRApp(OrganizationCitation, {
      source, day: "2012-11-15", locator: "22:78",
    }));
    assert.match(rendered, /<details class="source-note">/);
    assert.doesNotMatch(rendered, /<details[^>]*\bopen\b/);
    assert.match(rendered, /source-note-link/);
    assert.match(rendered, /22:78/);
    const inline = await renderToString(createSSRApp(OrganizationCitation, {
      source, day: "2012-11-15", inline: true,
    }));
    assert.match(inline, /source-note-inline/);
    assert.doesNotMatch(inline, /<details/);
  } finally {
    await server.close();
  }
});

test("TeamSection distinguishes vacancy from uncollected records", async () => {
  const server = await createServer({
    root,
    appType: "custom",
    logLevel: "silent",
    server: { middlewareMode: true },
  });
  try {
    const { default: TeamSection } = await server.ssrLoadModule("/src/components/panel/TeamSection.vue");
    const vacant = await renderToString(createSSRApp(TeamSection, {
      team: { key: "government", label: "政府", members: [], vacant: true },
    }));
    assert.match(vacant, /空缺（当前无在任政府主官）/);
    assert.match(vacant, /可查看历任记录/);
    assert.match(vacant, /历任/);
    const uncollected = await renderToString(createSSRApp(TeamSection, {
      team: { key: "government", label: "政府", members: [], vacant: false },
    }));
    assert.match(uncollected, /暂未收录政府主官记录/);
    assert.match(uncollected, /未收录<\/span>/);
  } finally {
    await server.close();
  }
});
