#!/usr/bin/env python3
"""Use the actual resume helper and IRQ bank implementation on synthetic IO.
The before image comes from N97FBIRQEnableCheck in the 22:16 v2 log. The
HPD level is an input in these tests. There is no simulated connected result.
"""
from pathlib import Path
import re,subprocess,tempfile
root=Path(__file__).resolve().parents[1]
src=(root/'WhateverXe/kern_xe.cpp').read_text()
arm=re.search(r'static void display13HDMIBWakeArm\(.*?\n\}',src,re.S)[0]
seq=src[src.index('bool XE::restoreDisplay13ResourcesLocked('):src.index('bool XE::restoreDisplay13Ports(')]
assert seq.index('enableDisplay13EngineLocked(power)') < seq.index('display13HDMIBWakeArm(') < seq.index('c.restorePending=false;')
probe=re.search(r'uint32_t XE::wrapAlderLakeNPortState\(.*?\n\}',src,re.S)[0]
assert probe.index('display13HDMIBWakeArm(') < probe.index('s->orgAlderLakeNPortState')
io=(root/'tests/display13_fb_irq.cpp').read_text().split('int main()')[0]
code=io+r"""
#include <cstring>
struct IOService{} owner,other;
bool locked=false;
struct {
 IO *base;void *lock=(void*)1;State state;
 bool powerLost=true,quiescing=false;
 unsigned blockedPipes=0;
 struct {unsigned display=0;} scopes;
 uint32_t admittedPipes=1;
}display13FBIRQ;
struct Display13FBIRQIO {
 IO *p;
 bool readable(uint32_t r){assert(locked);return p->readable(r);}
 uint32_t read(uint32_t r){assert(locked);return p->read(r);}
 void write(uint32_t r,uint32_t v){assert(locked);p->write(r,v);}
};
unsigned IOSimpleLockLockDisableInterrupt(void*){assert(!locked);locked=true;return 1;}
void IOSimpleLockUnlockEnableInterrupt(void*,unsigned flags){assert(locked && flags==1);locked=false;}
bool adlnIRQOwner(IOService *p){return p==&owner;}
uint32_t values[16];unsigned events=0;
struct IORegistryEntry{
 static IORegistryEntry *getRegistryRoot(){static IORegistryEntry r;return &r;}
 void setProperty(const char *key,const uint32_t *v,size_t n) {
   assert(!locked && (!strcmp(key,"WEXHDMIWakeDetect") || !strcmp(key,"WEXHDMIWakeAtProbe")));
   assert(n==sizeof(values));memcpy(values,v,n);++events;
 }
};
FUNCTION
constexpr uint32_t pin=1U<<17;
void init(IO &io){
 auto &c=display13FBIRQ;c={};c.base=&io;
 assert(enable(io,c.state,0x3f050000,NativeGT,1,2,0)==Status::Complete);
 assert(disable(io,c.state)==Status::Complete);
 io=IO{};io.wells=0x3c0f;io.r[0x70008]=0;io.r[DDIControl]=0;
 io.r[0xC4000]=0;io.r[0xC400C]=0;io.r[0xC4004]=0x3f873f07;
 io.r[PipeIIR(0)-4]=io.r[PipeIIR(1)-4]=0xfff9ffff;
 assert(restoreAfterPowerLoss(io,c.state,1)==Status::Topology);
 assert(deferRearm(io,c.state,1) && io.writes.empty());
}
int main(){
 auto &c=display13FBIRQ;
 for(unsigned level:{0U,pin})for(unsigned pending:{0U,0x20U,0x3333U}) {
  IO io;init(io);io.r[0xC4000]=level;io.r[DDIControl]=pending|0x4;io.r[0xC4008]=pin;
  auto initial=io.r;
  display13HDMIBWakeArm(&owner,1,false);
  assert(!locked && values[2]==unsigned(Status::Complete) && values[13]==7);
  assert((io.writes==std::vector<uint32_t>{DDIControl,0xC400C,0xC4004}));
  assert(io.r[0xC4004]==0x3f853f07 && io.r[0xC400C]==pin && io.r[DDIControl]==(pending|0x84));
  assert(!c.state.enabled && c.powerLost && c.state.active==1 && !c.state.faulted);
  for(auto [reg,value]:initial)if(reg!=DDIControl && reg!=0xC4004 && reg!=0xC400C)assert(io.r[reg]==value);
  io.writes.clear();display13HDMIBWakeArm(&owner,3,true);
  assert(values[2]==unsigned(Status::Complete) && values[13]==0 && io.writes.empty() && values[12]==level);
  assert(io.r[0xC4008]==pin && io.r[0xC4000]==level);
  // If no pipe starts, the existing idle-HPD readback now succeeds.
  auto idle=io;auto copy=c.state;
  assert(hotplugOnly(idle,copy)==Status::Complete && copy.enabled && !copy.active);
  // Only a real pipe start admits full rearm.
  io.r[0x70008]=0xc0000000;
  assert(restoreAfterPowerLoss(io,c.state,1)==Status::Complete && c.state.enabled);
  assert((io.r[Master]&Enable) && (io.r[GfxMaster]&Enable));
 }
 for(unsigned bad=0;bad<17;++bad){
  IO io;init(io);auto &s=c.state;IOService *ctl=&owner;
  switch(bad){
  case 0:io.wells=0;break;case 1:io.wells=~0U;break;
  case 2:io.r[Master]=Enable;break;case 3:io.r[0x70008]=0xc0000000;break;
  case 4:io.r[DDIControl]=~0U;break;case 5:io.r[0xC400C]=~0U;break;
  case 6:s.ports=1;break;case 7:s.faulted=true;break;case 8:s.enabled=true;break;
  case 9:c.blockedPipes=1;break;case 10:c.quiescing=true;break;case 11:c.scopes.display=1;break;
  case 12:c.powerLost=false;break;case 13:ctl=&other;break;
  case 14:io.r[0xC400C]=1<<12;io.r[0xC4004]&=~(1<<12);break;
  case 15:io.r[0xC4000]=~0U;break;case 16:s.excludedPCH|=pin;break;
  }
  display13HDMIBWakeArm(ctl,2,false);assert(!locked && io.writes.empty());
 }
 for(unsigned bad:{DDIControl,0xC400CU,0xC4004U}){
  IO io;init(io);io.rejectRegister=bad;
  display13HDMIBWakeArm(&owner,2,false);
  assert(values[2]==unsigned(Status::Readback) && io.writes.back()==bad);
  assert(!io.r[Master] && !io.r[GfxMaster] && !c.state.enabled);
 }
 puts("PASS v2 cold register state, HDMI B detection before pipe, live/absent input, preserved status, full rearm, 17 exclusions and 3 readback failures");
}
"""
with tempfile.TemporaryDirectory(prefix='hdmib-') as td:
 p=Path(td)
 (p/'test.cpp').write_text(code.replace('FUNCTION',arm))
 subprocess.run(['clang++','-std=c++17','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(root/'WhateverXe'),str(p/'test.cpp'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True)
