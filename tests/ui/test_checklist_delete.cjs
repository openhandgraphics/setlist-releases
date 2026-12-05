const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const nodes = new Map(), calls = [];
function $(id) {
  if (!nodes.has(id)) nodes.set(id, {hidden:true, disabled:false, value:'', textContent:'',
    classList:{toggle(){}}, addEventListener(){}, before(){}, after(){}, append(){},
    contains(){return false}, focus(){}, showModal(){this.open=true}, close(){this.open=false}});
  return nodes.get(id);
}
const list = id => ({id,name:'Checklist '+id,createdAt:'2026-01-01',entries:[]});
let data = {lists:[list('a'),list('b')],job:{state:'idle'}};
async function api(name,args) {
  calls.push([name,args]);
  if(name==='deleteMusicToFind') {
    const item=data.lists.find(x=>x.id===args.id);
    data.lists=data.lists.filter(x=>x.id!==args.id);data.deletedList=item;return item;
  }
  if(name==='restoreMusicToFind') {
    const item=data.deletedList;data.lists.push(item);delete data.deletedList;return item;
  }
  return data;
}
vm.runInNewContext(fs.readFileSync(require.resolve('../../setlist/ui/music-to-find.js'),'utf8'), {
  $,api,document:{createComment:()=>({after(){}})},notice(){},esc:s=>s,
  youtubeSearchUrl:()=>'',setActiveNavigation(){},currentScreen:'create',
  SetlistFindIntake:{install:()=>({focus(){},cancelRead(){}})},setTimeout:()=>1,clearTimeout(){}
});
const tick=()=>new Promise(r=>setImmediate(r));
(async()=>{
  $('navFind').onclick();await tick();
  $('findDelete').onclick();
  assert.match($('findDeleteMessage').textContent,/Checklist b/);
  assert.match($('findDeleteMessage').textContent,/music files and exported VirtualDJ playlists will not change/);
  assert(!calls.some(x=>x[0]==='deleteMusicToFind'));
  $('findDeleteCancel').onclick();await $('findDeleteYes').onclick();
  assert.equal(data.lists.length,2);
  $('findDelete').onclick();$('findListPicker').value='a';$('findListPicker').onchange();await tick();
  await $('findDeleteYes').onclick();assert.equal(data.lists.length,2);
  $('findDelete').onclick();await $('findDeleteYes').onclick();
  assert.deepEqual(data.lists.map(x=>x.id),['b']);
  assert.equal($('findListPicker').value,'b');
  assert.equal($('findDeleteUndo').hidden,false);
  await $('findUndoDelete').onclick();assert.equal($('findListPicker').value,'a');
  data.job.state='running';$('navFind').onclick();await tick();
  assert.equal($('findDelete').disabled,true);assert.equal($('findUndoDelete').disabled,true);
  data.job.state='idle';data.lists=[list('only')];$('navFind').onclick();await tick();
  $('findDelete').onclick();await $('findDeleteYes').onclick();
  assert.equal($('findEmpty').hidden,false);assert.equal($('findSaved').hidden,true);
  assert.equal($('findDeleteUndo').hidden,false);
  await $('findUndoDelete').onclick();assert.equal($('findListPicker').value,'only');
  console.log('Checklist deletion: confirmation, cancel, changed selection, next selection, Undo, running check, and empty state passed.');
})().catch(e=>{console.error(e);process.exitCode=1});
