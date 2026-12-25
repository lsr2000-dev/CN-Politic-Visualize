import test from "node:test";
import assert from "node:assert/strict";
import { detailKey, visitDetail, historyStep } from "../src/utils/navigation.ts";

const date="2026-10-29";
const person={kind:"officer",id:6,date};
const job={kind:"seat",context:{regionCode:"110000",seatKey:"test",title:"同名岗位"},date};
const home={directory:false,search:false,panel:null,graph:null,details:[]};

test("岗位使用地区和席位键，人员按 ID 和观察日区分，回访已有对象收回中间层",()=>{
  const stack=visitDetail([person],job);
  assert.notEqual(detailKey(job),detailKey({...job,context:{...job.context,regionCode:"310000"}}));
  assert.notEqual(detailKey(job),detailKey({...job,context:{...job.context,seatKey:"other"}}));
  assert.equal(detailKey(job),detailKey({...job,context:{...job.context,title:"新标题"}}));
  assert.deepEqual(visitDetail(stack,{...person}),[person]);
  assert.equal(visitDetail(stack,{...person,id:8}).length,3);
  assert.equal(visitDetail(stack,{...person,date:"2025-01-01"}).length,3);
  assert.equal(stack.length,2);
});

test("浏览器历史按名册、搜索、机构、档案和席位分层，删减层级不会新增相同页面",()=>{
  const list={...home,directory:true};
  const search={...list,search:true};
  const graph={...search,panel:"graph",graph:{root:"example:one"}};
  const profile={...graph,details:[person]};
  const seat={...graph,details:[person,job]};
  const pages=[home,list,search,graph,profile,seat];
  for (let i=0;i<pages.length-1;i++) {
    assert.equal(historyStep(pages,i,pages[i+1]),1);
    assert.equal(historyStep(pages,i+1,pages[i]),-1);
  }
  assert.equal(historyStep(pages,5,graph),-2);
  assert.equal(historyStep(pages,4,{...profile}),0);
  assert.equal(historyStep(pages,3,{...graph,graph:{root:"example:two"}}),1);
});

test("从分享链接直接打开详情，返回不会离开站点，也不会越过无关页面",()=>{
  const profile={...home,details:[person]};
  assert.equal(historyStep([profile],0,home),0);
  const graph={...home,panel:"graph",graph:{team:"party"}};
  assert.equal(historyStep([home,profile,graph],2,{...home,search:true}),1);
  assert.equal(historyStep([graph,profile,{...graph,details:[person]}],2,graph),0);
});
