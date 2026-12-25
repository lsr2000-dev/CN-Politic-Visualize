import test from "node:test";
import assert from "node:assert/strict";
import { chartIndex } from "../src/utils/chartNavigation.ts";
import { careerAxis } from "../src/utils/careerChart.ts";

test("键盘操作保留系统快捷键，单点、空图和两端均不会越界",()=>{
  for (const [key,at,n,want] of [
    ["ArrowLeft",0,4,0],["ArrowRight",3,4,3],["ArrowRight",1,4,2],["Home",2,4,0],
    ["End",1,4,3],["ArrowLeft",0,1,0],["End",0,0,undefined],["Enter",0,3,undefined],
  ]) assert.equal(chartIndex({key},at,n),want);
  for (const mod of ["altKey","ctrlKey","metaKey","shiftKey"])
    assert.equal(chartIndex({key:"ArrowLeft",[mod]:true},1,3),undefined);
  assert.equal(chartIndex({key:"ArrowDown"},1,3),undefined);
  assert.equal(chartIndex({key:"ArrowDown"},1,3,true),2);
  assert.equal(chartIndex({key:"ArrowUp"},1,3,true),0);
});

const span=(start_date,end_date)=>({start_date,end_date});
test("含末日，同日交接分行，次日交接共用同一行",()=>{
  const {place}=careerAxis("2024-02-28","2024-03-02");
  const a=span("2024-02-28","2024-02-29");
  const b=span("2024-02-29","2024-03-01");
  const c=span("2024-03-01",null);
  const {positioned,rows}=place([c,b,a]);
  assert.equal(rows,2);
  assert.deepEqual(positioned.map(p=>[p.left,p.width,p.row]),[[0,50,0],[25,50,1],[50,50,0]]);
  assert.equal(positioned[2].span,c);
});

test("只裁切绘制区间，保留原始日期，单日窗口不丢失当日任职",()=>{
  const axis=careerAxis("2023-01-01","2023-01-01");
  const a=span("2020-01-01","2024-01-01");
  const {positioned}=axis.place([a,span("2024-01-01",null),span("2019-01-01","2022-12-31")]);
  assert.deepEqual(positioned,[{span:a,left:0,width:100,row:0}]);
  assert.equal(a.start_date,"2020-01-01");
  assert.equal(a.end_date,"2024-01-01");
  assert.equal(axis.cutoff("2023-01-01"),100);
  assert.equal(axis.cutoff("2022-12-31"),0);
  assert.equal(axis.place([]).rows,0);
});
