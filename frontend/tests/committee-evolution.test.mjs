import test from "node:test";
import assert from "node:assert/strict";
import { chronology, focusDays, movementSummary, roster, searchMandates, stepSeries, transfers, waterfall } from "../src/utils/committeeEvolution.ts";
import { clusterMarks, dateScale, zoomAround } from "../src/utils/eventTimeline.ts";

const rows = [
  { name:"同名", officer_id:9, mandate_id:"seat:A", status:"active",
    roles:{ initial:"alternate", current:"member", actual:"member" },
    history:[{ kind:"elect", after:"alternate", date:"2022-10-23", refs:[{ ordinal:2 }] },
      { kind:"promote", after:"member", date:"2024-07-18" }] },
  { name:"同名", officer_id:90, mandate_id:"seat:B", status:"suspension",
    roles:{ initial:"member", current:"member" },
    history:[{ kind:"elect", after:"member", date:"2022-10-23", refs:[{ ordinal:1 }] },
      { kind:"suspend", date:"2024-07-18" }] },
  { name:null, officer_id:null, mandate_id:"seat:C", status:"terminated",
    roles:{ initial:"alternate", departed:"alternate", pending:"alternate" },
    history:[{ kind:"elect", after:"alternate", date:"2022-10-23", refs:[{ ordinal:1 }] },
      { kind:"leave", date:"2024-07-18" }] },
];

test("递补保留原资格，首日按原身份与原文序号排列，履职与在册分别筛选",()=>{
  assert.deepEqual(roster(rows,"initial","alternate"),[rows[2],rows[0]]);
  assert.deepEqual(roster(rows,"current","member"),[rows[1],rows[0]]);
  assert.deepEqual(roster(rows,"current","alternate"),[]);
  assert.deepEqual(roster(rows,"actual",""),[rows[0]]);
  assert.deepEqual(roster(rows,"current","","suspension"),[rows[1]]);
  assert.deepEqual(roster(rows,"pending",""),roster(rows,"departed",""));
});
test("搜索不合并同名档案，无绑定记录可按资格编号找到",()=>{
  assert.deepEqual(searchMandates(rows,"同名"),rows.slice(0,2));
  assert.deepEqual(searchMandates(rows,"9"),[rows[0]]);
  assert.deepEqual(searchMandates(rows," seat:c "),[rows[2]]);
  const longer = { ...rows[2], mandate_id:"seat:C1" };
  assert.deepEqual(searchMandates([...rows,longer],"seat:C"),[rows[2]]);
});
test("按日归集并保留原变动序号，筛选不改写历史",()=>{
  const all=chronology(rows);
  assert.deepEqual(all.map(d=>d.date),["2024-07-18","2022-10-23"]);
  assert.deepEqual(all[0].counts,[["promote",1],["suspend",1],["leave",1]]);
  assert.deepEqual(all[1].counts,[["elect",3]]);
  const promotion=chronology(rows,"promote");
  assert.equal(promotion.length,1);
  assert.equal(promotion[0].entries[0].index,1);
  assert.equal(promotion[0].entries[0].row,rows[0]);
  assert.equal(rows[0].history.length,2);
});

const initial={ date:"2022-10-23", after:{member:205,alternate:171}, changes:[{kind:"elect"}] };
const duty={ date:"2023-05-01",after:initial.after,changes:[{kind:"suspend",count:1}] };
const third={
  date:"2024-07-18",before:initial.after,after:{member:205,alternate:167},
  changes:[
    {kind:"leave",before:"member",after:null,count:3},
    {kind:"promote",before:"alternate",after:"member",count:3},
    {kind:"leave",before:"alternate",after:null,count:1},
  ],
};
const points=[initial,duty,third];

test("时间段沿用左边界的有效人数，不补造缺失的基线，单纯履职变动不产生跳点",()=>{
  assert.deepEqual(stepSeries(points,"2022-10-01","2022-10-20","total"),[]);
  assert.deepEqual(stepSeries(points,"2022-10-01","2024-07-18","total"),[
    {day:initial.date,value:376},{day:third.date,value:372},
  ]);
  assert.deepEqual(stepSeries(points,"2023-01-01","2024-07-19","alternate"),[
    {day:"2023-01-01",value:171},{day:third.date,value:167},{day:"2024-07-19",value:167},
  ]);
  assert.deepEqual(stepSeries(points,third.date,third.date,"member"),[{day:third.date,value:205}]);
});
test("履职轨道按需显示，递补和离任可同时命中同一天",()=>{
  assert.deepEqual(focusDays(points,"all",false),[initial,third]);
  assert.deepEqual(focusDays(points,"all",true),points);
  assert.deepEqual(focusDays(points,"duty",false),[duty]);
  for(const kind of ["leave","promote"]) assert.deepEqual(focusDays(points,kind,false),[third]);
  assert.deepEqual(chronology(rows,"duty")[0].counts,[["suspend",1]]);
  assert.deepEqual(transfers(duty),[]);
});
test("三中全会七次变动净减四，递补对总数贡献为零，身份增减分别对账",()=>{
  assert.equal(movementSummary(third).total,7);
  assert.deepEqual(waterfall(third,"total").map(c=>c.delta),[-4,0]);
  assert.deepEqual(waterfall(third,"member").map(c=>c.delta),[-3,3]);
  for(const role of ["member","alternate"]) assert.equal(waterfall(third,role).at(-1).end,third.after[role]);
  const mixed={...third,changes:[...third.changes,{...third.changes[0],count:1,pending:true}]};
  assert.equal(movementSummary(mixed).pending,1);
  assert.equal(transfers(mixed)[0].count,4);
  assert.equal(transfers(mixed)[0].pending,true);
  assert.equal(third.changes[0].count,3);
});
test("同日同类流向按前后身份精确筛选，届满保留原日期并按次日归集",()=>{
  const sample=third.changes.map(event=>({history:[{...event,date:third.date}]}));
  const day=chronology(sample,"leave",third.changes[2])[0];
  assert.deepEqual(day.counts,[["leave",1]]);
  assert.equal(day.entries[0].row,sample[2]);
  const end={kind:"term_ended",date:"2025-12-31",effective_on:"2026-01-01"};
  const [next]=chronology([{history:[end]}]);
  assert.equal(next.date,end.effective_on);
  assert.equal(next.entries[0].event.date,end.date);
});
test("日期比例尺可逆，边界钳制，密集点聚合及相邻区间放大",()=>{
  const days=["2024-02-28","2024-02-29","2024-03-01","2024-04-30"];
  const {x,day}=dateScale(days[0],days.at(-1),390);
  for(const d of days) assert.equal(day(x(d)),d);
  assert.equal(day(-100),days[0]);
  assert.equal(day(800),days.at(-1));
  assert.equal(dateScale(days[0],days[0],320).x(days[0]),160);
  assert.deepEqual(clusterMarks(days.map(date=>({date})),x,44).map(g=>g.length),[3,1]);
  assert.deepEqual(zoomAround(days,days[1]),[days[0],days[2]]);
  assert.deepEqual(zoomAround(days,days[3]),days.slice(2));
  assert.equal(zoomAround([days[0]],days[0]),undefined);
});
