const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const code=fs.readFileSync("Start.html","utf8").split("<script>")[1].split("const el=id")[0];
const make=vm.runInNewContext(code+"\ncreatePackage");
const devices=[["D9N29T","assist_satellite.study"],["B7W64E","assist_satellite.kitchen"],["C2N6L4","assist_satellite.bedroom"]];
const agent="conversation.claude";
assert.throws(()=>make([],agent));
assert.throws(()=>make([devices[0],devices[0]],agent));
assert.throws(()=>make(devices,"conversation.home_assistant"));
assert.throws(()=>make([["D9N29T","assist_satellite.wrong!"]],agent));
for(let subset=1;subset<8;subset++){
 const selected=devices.filter((_,idx)=>subset & (1<<idx));
 const config=make(selected,agent);
 console.log(JSON.stringify([selected,config]));
}
const linked=devices.map(([m,e],i)=>[m,e,"calendar.room_"+i,"media_player.room_"+i]);
for(const pair of [["calendar.x","light.bad"],["switch.x","media_player.x"]]){
 assert.throws(()=>make([[...devices[0],...pair]],agent));
}
assert.throws(()=>make([["D9N29T","","calendar.study",""]],agent));
console.log(JSON.stringify([linked,make(linked,agent)]));
