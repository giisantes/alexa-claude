const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const code=fs.readFileSync("Start.html","utf8").split("<script>")[1].split("const el=id")[0];
const make=vm.runInNewContext(code+"\ncreatePackage");
const configFor=vm.runInNewContext(code+"\nprojectConfig");
assert.throws(()=>configFor("demo","example/repo","assist_satellite.study","not-a-routine"));
assert.throws(()=>configFor("demo","../repo","assist_satellite.study",""));
assert.throws(()=>configFor("demo","example/repo","invalid",""));
const demo=configFor("demo","example/repo","assist_satellite.study","trig_demo");
assert.equal(demo.projects.demo.routine_token,"");
assert.equal(demo.rooms[0],demo.devices[0]);
assert.throws(()=>configFor("demo","example/repo","0123456789abcdef01234567",""));
assert(!configFor("demo","example/repo","assist_satellite.study","").projects.demo.routine_id);
const devices=[["D9N29T","assist_satellite.study"],["B7W64E","assist_satellite.kitchen"],["C2N6L4","assist_satellite.bedroom"],["RS03QR","assist_satellite.living_room"]];
const agent="conversation.claude";
assert.equal(make(devices,"laptop").automation.at(-1).actions[0].variables.agent,"laptop");
assert.throws(()=>make([],agent));
assert.throws(()=>make([devices[0],devices[0]],agent));
assert.throws(()=>make(devices,"conversation.home_assistant"));
assert.throws(()=>make([["D9N29T","assist_satellite.wrong!"]],agent));
const wake=vm.runInNewContext(code+"\nwakeSettings");
assert.throws(()=>wake([]));
assert.throws(()=>wake([devices[0],devices[0]]));
assert.throws(()=>wake([["X","assist_satellite.study"]]));
for(let subset=1;subset<16;subset++){
 const selected=devices.filter((_,idx)=>subset & (1<<idx));
 const paired=wake(selected);
 assert.equal(paired.devices.length,0);
 assert.equal(paired.continuous.length,selected.length);
 for(const row of paired.continuous)assert.equal(row.port,10430+devices.findIndex(([m])=>m===row.model));
 const config=make(selected,agent);
 console.log(JSON.stringify([selected,config]));
}
const linked=devices.map(([m,e],i)=>[m,e,"calendar.room_"+i,"media_player.room_"+i]);
for(const pair of [["calendar.x","light.bad"],["switch.x","media_player.x"]]){
 assert.throws(()=>make([[...devices[0],...pair]],agent));
}
assert.throws(()=>make([["D9N29T","","calendar.study",""]],agent));
console.log(JSON.stringify([linked,make(linked,agent)]));
