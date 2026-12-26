"""Exercise the production CSB intake on the 10 -> 10 render completion."""
from pathlib import Path
import hashlib, subprocess, sys, tempfile
root=Path(__file__).resolve().parents[1]
src=(root/'WhateverXe/kern_xe.cpp').read_text()
def section(a,b):
 i=src.index(a)
 return src[i:src.index(b,i)]
decision=section('static bool jadRenderElement(', 'bool XE::installTGLCSB12(')
process=section('void XE::wrapTGLCSBProcess(', ' if (error!=TGLCSB::Error::None)')
enable=section('  const bool sameElement=checkKernelArgument(', '  if(auto stats=OSSerializer::forTarget(nullptr,jadElementSerialize)')
assert 'return false' in process and process.count('tglCSBMethods[handler](')==1
assert src.index('jadPreparePriority(patcher,index,address,size);')<src.index(enable)
assert '0x3C03C,0x3C1CC,0x3C5D8,0x3C854' in src
native=len(sys.argv)==2
if native:
 assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()=='6c8ab6cce50b9529679ee4fdf5b1c37d091677d945076f41cb4b7f8196c51449'
code=r"""
#include "kern_jad_element.hpp"
#include <cassert>
#include <cstdio>
#include <sys/mman.h>
using namespace TGLCSB;
alignas(64) uint8_t stream[0x2000],ctx[256],other[256],owner[0x1400],a[48],b[48],desc[64],sched[0x2000],queue[0x4010],tag[0x50];
template<class T>void put(uint8_t *p,unsigned off,T n){memcpy(p+off,&n,sizeof n);}
template<class T>T get(const uint8_t *p,unsigned off=0){T n;memcpy(&n,p+off,sizeof n);return n;}
uint64_t slots[12],mmio;
unsigned reads,failRead,alterRead,active,first,second,third;
bool jadElementReady, jadBoard, tglCSB12Enabled, jadDonor=true,requested=true;
uint32_t jadElementReturned;
struct {uintptr_t base;bool set;}jadPriority;
bool jadPriorityRead=true;
bool checkKernelArgument(const char *s){assert(!strcmp(s,"-wex-jad-v7"));return requested;}
void qualify(uintptr_t address,size_t size){
ENABLE
}
struct TGLPushImportRead {
 bool ok;
 bool operator()(uintptr_t p,void *out,size_t n)const{
  if(!ok || !p || ++reads==failRead)return false;
  memcpy(out,(void*)p,n);
  if(reads==alterRead)*(uint8_t*)out^=1;
  return true;
 }
};
struct TGLCSBIO{
 uint8_t *streamer,*owner;
 unsigned engine,modeReg=0x229c,pointerReg=0x23a0,entryReg=0x2370,mmioTail=0;
 uint8_t *hwsp=0;
 TGLCSBIO(void *s,uint32_t e):streamer((uint8_t*)s),owner(::owner),engine(e){}
 unsigned readTail(){return 6;}
 void readFence(){}
 uint64_t readEntry(unsigned n){return slots[n];}
 void writeEntry(unsigned n,uint64_t x){slots[n]=x;}
 uint64_t readMMIO64(unsigned){return mmio;}
 uint64_t nowNs(){return 1;}
 void delayUs(unsigned){}
};
struct {void *streamer;State state;uint64_t consumed,retries,fallback,lastRaw;}tglCSBEngines[2];
struct TGLHostRecord{uint64_t q[128]{};unsigned ready{};};
struct {void *owner;unsigned csbs;TGLHostRecord csb[1];} tglHost;
void tglHostClock(uint64_t*){}
void tglHostBanks(uint8_t*,uint64_t*){}
void tglHostCSBFatal(const char *,const uint32_t*){assert(false);}
#define arrsize(x) (sizeof(x)/sizeof((x)[0]))
#define PANIC(...) assert(false)
using Fn=void(*)(void*,const LegacyEntry*);
Fn nativeHandler;
void idle(void*,const LegacyEntry *e){assert(e->flags==1);++first;}
void element(void* s,const LegacyEntry *e){
 assert(e->flags==0x8010 && e->identity==320 && !second);
 assert(slots[5]==Sentinel && get<unsigned>(stream,0x1c04)==5);
 assert(!jadElementReturned);
 if(nativeHandler){
  nativeHandler(s,e);
  assert(get<uint64_t>(queue,0x4000)==0x2525);
 } else {
  put(stream,0x30+active*16,b);
  put(stream,0x38+active*16,uintptr_t(0));
 }
 ++second;
}
void finish(void*,const LegacyEntry *e){
 assert(e->flags==0x18 && e->identity==320 && second==1);
 assert(get<void*>(stream,0x30+active*16)==b && !get<void*>(stream,0x38+active*16));
 ++third;
}
Fn tglCSBMethods[]={idle,nullptr,element,finish};
DECISION
void *current_thread(){return nullptr;}
namespace XE {void wrapTGLCSBProcess(void*,uint32_t);}
PROCESS
}
// The byte-preserving value below is from the indexed engine-0 snapshot.
// HWSP slot 5 was already cleared by drain at the time of the panic.
const uint64_t rejected=0x0005000000050000ULL;
void reset(unsigned bank=0){
 active=bank;first=second=third=reads=failRead=alterRead=jadElementReturned=0;
 memset(stream,0,sizeof stream);memset(queue,0,sizeof queue);
 tglHost.owner=owner;tglHost.csbs=1;
 put(stream,0x10,owner);put(stream,0x20,sched);put(stream,0x28,desc);
 put(stream,0x30+bank*16,a);put(stream,0x38+bank*16,b);
 put(stream,0x50,bank);put(stream,0x1c04,3U);
 put(a,0,ctx);put(b,0,ctx);put(a,16,0x2525ULL);put(b,16,0x4141ULL);
 put(ctx,0x7c,10U);put(other,0x7c,10U);put(ctx,0xb8,tag);put(sched,0xaa0,queue);
 auto &engine=tglCSBEngines[0];engine={stream,{3,Error::None},157689,0,0,0};
 jadElementReady=jadBoard=tglCSB12Enabled=true;
 slots[4]=0x03ff800000050001ULL;slots[5]=mmio=rejected;slots[6]=0x0005000003ff8000ULL;
}
void replay(bool pass){
 XE::wrapTGLCSBProcess(stream,0);auto &e=tglCSBEngines[0];
 assert(first==1 && second==pass && third==pass && jadElementReturned==pass);
 assert(e.consumed==(pass?157692:157690) && e.state.head==(pass?6:5));
 assert(e.state.error==(pass?Error::None:Error::Rejected));
 assert(slots[4]==Sentinel && slots[5]==Sentinel);
 assert(slots[6]==(pass?Sentinel:0x0005000003ff8000ULL));
}
int main(int argc,char **argv){
 assert(classify(rejected).kind==Kind::Invalid);
 reset();jadElementReady=false;replay(false);
 reset();jadBoard=false;replay(false);
 reset();tglCSB12Enabled=false;replay(false);
 reset();tglHost.owner=other;replay(false);
 reset();slots[5]=Sentinel;replay(false);
 reset();put(stream,0x50,2U);replay(false);
 reset(1);put(stream,0x50,0U);replay(false);
 reset();put(stream,0x38,a);replay(false);
 reset();put(stream,0x38,uintptr_t(0));replay(false);
 reset();put(stream,0x30,uintptr_t(0));replay(false);
 reset();put(a,0,uintptr_t(0));replay(false);
 reset();put(b,0,other);replay(false);
 reset();put(ctx,0x7c,11U);replay(false);
 for(unsigned i=1;i<=9;i++){reset();failRead=i;replay(false);}
 for(unsigned i=7;i<=9;i++){reset();alterRead=i;replay(false);}
 reset();auto e=legacyEntry(classify(rejected));Sample s{rejected,5,0,Source::HWSP};
 TGLCSBIO io(stream,0);
 assert(jadRenderElement(io,s,e));
 for(auto p:{&io.engine,&io.pointerReg,&io.modeReg,&io.entryReg}){
  ++*p;assert(!jadRenderElement(io,s,e));--*p;
 }
 auto bad=s;
 for(unsigned bit=0;bit<64;bit++){bad.raw=rejected^(1ULL<<bit);assert(!jadRenderElement(io,bad,e));}
 for(uint64_t raw:{0ULL,0x0005000400050004ULL,0x0005000000050001ULL,0x0405000004050000ULL,0x03ff800003ff8000ULL}){
  bad.raw=raw;assert(!jadRenderElement(io,bad,legacyEntry(classify(raw))));
 }
 assert(!jadRenderElement(io,s,{0x14,320}));assert(!jadRenderElement(io,s,{0x8010,32}));
 for(unsigned i=0;i<2;i++){reset(i);replay(true);}
 if(argc!=2)return 0;
 // Replay the original element handler in private memory. Keep its whole
 // validator, slot reads, first completion store and item promotion. Replace
 // only external accounting, scheduler notification, atomics and clock calls.
 constexpr size_t size=0x14c000;
 auto p=(uint8_t*)mmap(nullptr,size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
 assert(p!=MAP_FAILED);
 auto f=fopen(argv[1],"rb");assert(f && fread(p,1,size,f)==size);fclose(f);
 const auto base=(uintptr_t)p;
 jadPriority={base,true};qualify(base,size);assert(jadElementReady);
 requested=false;qualify(base,size);assert(!jadElementReady);requested=true;
 jadDonor=false;qualify(base,size);assert(!jadElementReady);jadDonor=true;
 jadPriorityRead=false;qualify(base,size);assert(!jadElementReady);jadPriorityRead=true;
 jadPriority.base++;qualify(base,size);assert(!jadElementReady);jadPriority.base--;
 assert(!JADElement::supports(p,0x3c853));
 for(unsigned i:{0x3c3ea,0x3c401,0x3c5f9,0x3c60d,0x3c694,0x3c782,0x3c7be,0x3c7e0,0x3c815}){
  p[i]^=1;qualify(base,size);assert(!jadElementReady);p[i]^=1;
 }
 qualify(base,size);assert(jadElementReady);
 put(p,0x14a6b8,0U);
 for(unsigned at:{0x3c769,0x3c7b5,0x3c7f3,0x3c804,0x3c833,0x3c838}){
  assert(p[at]==0xe8);memset(p+at,0x90,5);
 }
 assert(JADElement::supports(p,size));
 assert(!mprotect(p,0xc8000,PROT_READ|PROT_EXEC));
 nativeHandler=(Fn)(p+0x3c5d8);
 for(unsigned i=0;i<2;i++){reset(i);replay(true);}
 munmap(p,size);
}
"""
code=code.replace('ENABLE',enable).replace('DECISION',decision).replace('PROCESS',process+'\n (void)error;')
code='#include <initializer_list>\n'+code
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);(d/'t.cpp').write_text(code)
 flags=['-arch','x86_64'] if native else ['-fsanitize=address,undefined','-fno-sanitize-recover=all']
 subprocess.run(['clang++','-std=c++17','-O1',*flags,'-I'+str(root/'WhateverXe'),d/'t.cpp','-o',d/'t'],check=True)
 subprocess.run([d/'t',*sys.argv[1:]],check=True)
