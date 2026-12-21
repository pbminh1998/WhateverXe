"""Execute the actual JADHTH02 initialization, wake and reset ordering under synthetic MMIO."""
import re, subprocess, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=(root/'WhateverXe/kern_xe.cpp').read_text()
helper=s[s.index('enum class JADPhase'):s.index('static bool jadSerialize')]
init=s[s.index('void tglCSBInitialize('):s.index('bool tglCSBModeSerialize(')]
wake=s[s.index('void XE::wrapTGLCSBWake('):s.index('void XE::wrapTGLCSBProcess(')]
gate=re.search(r'__atomic_store_n\(&jadBoard,.*?__ATOMIC_RELEASE\);',s,re.S)[0]
code=r"""
#include <cstdint>
#include <cassert>
#include <cstring>
#include <vector>
#include <utility>
static bool jadBoard, tglCSB12Enabled=true;
struct Board {bool hdmiBWake=true;unsigned hdmi=2,dsi=0,panel=0,dp=0;} board;
bool renderRequested=true, displayRequested=true, adlpDisplaySelected=true;
namespace XELP{enum class Family {AlderLakeP,Other};}
struct {XELP::Family family=XELP::Family::AlderLakeP;} xeProfile;
// The board predicate must work without any OS version input.
void configure(){GATE}
alignas(64) uint8_t ownerMem[0x1500],buf[0x2000],barMem[0x20000];
struct {void *owner=ownerMem;uint64_t barSize=0x1000000;} tglHost;
struct Engine {
 void *streamer=buf;struct State {unsigned head=0;}state;
 uint32_t modeAtInit=0;bool hardwareReady=false;unsigned resets=0;
} tglCSBEngines[6];
unsigned engine=0,ack=2,extra=0,acquires=0,releases=0,native=0,inits=0;
bool disabled=false,stuck=false,finished=false;
std::vector<std::pair<unsigned,unsigned>> writes;
uint32_t &reg(unsigned r){return *reinterpret_cast<uint32_t *>(barMem+r);}
struct TGLCSBIO {
 uint8_t *owner=ownerMem,*streamer,*bar=barMem;
 unsigned engine=::engine,wakeVariant,modeReg,pointerReg,entryReg;
 bool held=false;
 TGLCSBIO(void *s,unsigned flags):streamer((uint8_t*)s),wakeVariant(!!(flags&64)){
  unsigned base=engine==0?0x2000:engine==1?0x1a000:0x12000;
  modeReg=base+0x29c+extra;pointerReg=base+0x3a0;entryReg=base+0x370;finished=false;
 }
 void acquire(){if(!held){++acquires;held=true;}}
 ~TGLCSBIO(){if(held)++releases;}
 uint32_t jadRead(unsigned r){
  assert(!finished && held);assert(r==0xd84 || r==modeReg || (engine==0 && r==0x2050));
  return r==0xd84?ack:reg(r);
 }
 void jadWrite(unsigned r,unsigned v){
  assert(!finished && held && !disabled);writes.emplace_back(r,v);
  if(!stuck)reg(r)=(reg(r)&~(v>>16))|(v&0xffff);
 }
};
namespace TGLCSB{void initialize(Engine::State &s,TGLCSBIO &io){
 io.acquire();assert(!finished);finished=true;s.head=11;++inits;
}}
struct XE{static void wrapTGLCSBWake(void*);static void wrapTGLCSBReset(void*);};
void replay(void *s){assert(s==buf && finished && inits && acquires==releases);++native;}
#define FunctionCast(x,y) replay
HELPER
INIT
WAKE
void run(unsigned phase=2,unsigned flags=0){
 writes.clear();unsigned n=native,i=inits,a=acquires;
 if(!phase)tglCSBInitialize(buf,flags);
 else if(phase==1)XE::wrapTGLCSBWake(buf);
 else XE::wrapTGLCSBReset(buf);
 assert(inits==i+1 && native==n+(phase==2) && a+1==acquires && releases==acquires);
 assert(*reinterpret_cast<uint32_t*>(buf+0x1c04)==11);
}
int main(){
 ownerMem[0x1191]=8;configure();assert(jadBoard);jadDonor=true;
 reg(0x229c)=0x8008;reg(0x2050)=0x1480;run(0);
 assert(writes.empty() && jadStats[0][0]==1 && jadStats[0][7]==1);
 reg(0x229c)=0x8000;reg(0x2050)=0x400;run();
 assert(writes.size()==2 && writes[0]==std::make_pair(0x229cu,0x80008u));
 assert(writes[1]==std::make_pair(0x2050u,0x10801080u));
 assert(reg(0x229c)==0x8008 && reg(0x2050)==0x1480 && tglCSBEngines[0].modeAtInit==0x8008);
 assert(jadStats[0][2]==1 && jadStats[0][3]==1 && jadStats[0][4]==1);
 reg(0x2050)=0x1000;run(1);assert(writes.size()==1 && writes[0].second==0x800080 && jadStats[0][1]==1);
 reg(0x2050)=0x80;run(0);assert(writes.size()==1 && writes[0].second==0x10001000);
 engine=1;reg(0x1a29c)=0;run();assert(writes.size()==1 && writes[0]==std::make_pair(0x1a29cu,0x80008u));
 run(1);assert(writes.empty());engine=0;reg(0x229c)=0;reg(0x2050)=0;
 stuck=true;run();assert(writes.size()==1 && jadStats[0][6]==1);stuck=false;
 disabled=true;
 for(auto bad:{0u,1u,4u,UINT32_MAX}){ack=bad;run();}
 assert(jadStats[0][5]==4);
 ack=2;run(0,64);ownerMem[0x1191]=0x18;run();ownerMem[0x1191]=8;
 reg(0x2050)=UINT32_MAX;run();reg(0x2050)=0;reg(0x229c)=UINT32_MAX;run();reg(0x229c)=0;
 assert(jadStats[0][6]==3);
 engine=2;run();engine=0;extra=4;run();extra=0;
 tglHost.barSize=0;run();tglHost.barSize=0x1000000;
 tglHost.owner=buf;run();tglHost.owner=ownerMem;
 tglCSBEngines[0].streamer=nullptr;run();
 tglCSB12Enabled=false;run();tglCSB12Enabled=true;
 jadDonor=false;run();jadDonor=true;
 for(auto p:{&renderRequested,&displayRequested,&adlpDisplaySelected,&board.hdmiBWake}){
  *p=false;configure();assert(!jadBoard);run();*p=true;
 }
 board.panel=1;configure();run();board.panel=0;board.dp=16;configure();run();board.dp=0;
 board.dsi=1;configure();run();board.dsi=0;board.hdmi=1;configure();run();board.hdmi=2;
 xeProfile.family=XELP::Family::Other;configure();run();xeProfile.family=XELP::Family::AlderLakeP;
 configure();disabled=false;ack=4;run(0,64);assert(writes.size()==2);
}
""".replace('GATE',gate).replace('HELPER',helper).replace('INIT',init).replace('WAKE',wake)
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.cpp';p.write_text(code)
 subprocess.run(['clang++','-std=c++17','-fsanitize=undefined','-fno-sanitize-recover=all',str(p),'-o',d+'/test'],check=True)
 subprocess.run([d+'/test'],check=True)
