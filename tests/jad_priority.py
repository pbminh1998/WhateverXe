"""Test the guarded priority update and, with --accelerator, the original x86 setter."""
from pathlib import Path
import hashlib, subprocess, sys, tempfile, re
root=Path(__file__).resolve().parents[1]
source=(root/'WhateverXe/kern_xe.cpp').read_text()
start=source.index('static JADPriority::Binding jadPriority;')
helpers=source[start:source.index('// JADHTH02. Qualify both',start)]
wrapper=source[source.index('bool XE::wrapTGLAcceleratorStart('):]
wrapper=wrapper[:wrapper.index('\n}')]
assert wrapper.count('jadFinishPriority(')==1
assert wrapper.index('bool result = FunctionCast(wrapTGLAcceleratorStart') < wrapper.index('jadFinishPriority(') < wrapper.index('tglHost.startingOwner=nullptr')
assert source.count('jadPreparePriority(patcher,index,address,size);')==1
finish=re.search(r'jadFinishPriority\(that,.*?;',wrapper)[0]
native=len(sys.argv)==2
if native:
 image=Path(sys.argv[1]).read_bytes()
 assert hashlib.sha256(image).hexdigest()=='6c8ab6cce50b9529679ee4fdf5b1c37d091677d945076f41cb4b7f8196c51449'
 # The fixture supplies a symbol resolver at the recorded offsets. It never
 # runs kernel entry or MMIO code. Calls are confined to the parameter path.
 syms={}
 for l in subprocess.check_output(['nm','-n',sys.argv[1]],text=True).splitlines():
  m=re.match(r'^([0-9a-f]{16}) \w (\S+)$',l)
  if m:syms[m[2]]=int(m[1],16)
 symbols=''.join('{"%s",%d},'%(name,syms[name]) for name in re.findall(r'matches\("([^"]+)"',helpers))
else:
 symbols=''
code=r"""
#include <cassert>
#include <cstdint>
#include <map>
#include <string>
#include <vector>
#include <fstream>
#include <sys/mman.h>
#include "kern_jad_priority.hpp"
using mach_vm_address_t=uintptr_t;
using namespace JADPriority;
static Result output;
static unsigned published,called;
static bool requested=true, jadBoard=true,missingRead=false;
static uintptr_t fail=0;
static uintptr_t base;
struct IOService { alignas(8) uint8_t bytes[0x1c80]{}; } service,other;
static struct {void *owner,*startingOwner;} tglHost {&service,&service};
struct IORegistryEntry {
 static IORegistryEntry *getRegistryRoot(){static IORegistryEntry reg;return &reg;}
 void setProperty(const char *key,void *value,unsigned size){
  assert(!strcmp(key,"WEXJADPriority")&&size==24); memcpy(&output,value,size);++published;
 }
};
bool checkKernelArgument(const char *s){assert(!strcmp(s,"-wex-jad-v6"));return requested;}
using Fn=uint64_t(*)(uint64_t,uint64_t,uint64_t);
namespace TGLPushWait {using NoFaultCopy=Fn;}
static uint64_t copy(uint64_t from,uint64_t to,uint64_t n){
 if(from==fail)return 0;
 assert(n==4||n==8);
 memcpy(reinterpret_cast<void*>(to),reinterpret_cast<void*>(from),n);return n;
}
struct TGLPushImportRead {
 Fn fn;
 bool operator()(uintptr_t a,void *v,size_t n)const{return fn&&fn(a,(uintptr_t)v,n)==n;}
};
struct KernelPatcher {
 enum {KernelID=0};
 std::map<std::string,uintptr_t> offsets {SYMBOLS};
 std::string missing;
 void clearError(){}
 template<class T> T solveSymbol(size_t index,const char *s,uintptr_t b,size_t){
  assert(index==1);return missing==s?0:b+offsets.at(s);
 }
 uintptr_t solveSymbol(int,const char *s){assert(!strcmp(s,"_ml_nofault_copy"));return missingRead?0:(uintptr_t)copy;}
} patcher;
enum class JADScheduler {Outside,UnknownImage,Unsupported,Failed,Applied};
HELPERS
alignas(8) static uint8_t sched[0x1000];
static const auto owner=(uintptr_t)&service;
static const auto sch=(uintptr_t)sched;
static void put(uintptr_t a,uint64_t value){memcpy((void*)a,&value,8);}
static uint64_t get(uintptr_t a){uint64_t v;memcpy(&v,(void*)a,8);return v;}
static void word(uintptr_t a,uint32_t v){memcpy((void*)a,&v,4);}
static uint32_t word(uintptr_t a){uint32_t v;memcpy(&v,(void*)a,4);return v;}
static void init(unsigned slot=0) {
 put(base+0x146fd8,base+0x147930);
 put(base+0x146fe8,base+0x93f87);
 put(base+0x146ff0,base+0x22de4);
 put(base+0x147840,slot);put(base+0x147930,1);
 for(unsigned i=0;i<10;++i)put(base+0x14bc20+i*8,i==slot?owner:0);
 put(owner+0x1250,sch);put(owner+0x1190,0x2800800);
 put(sch,base+0xd3950);put(sch+16,owner);word(sch+12,6);
 for(unsigned i=0;i<4;++i)word(sch+0x5cc+i*0x180,4-i);
 word(sch+0x230,~0U);
 put(base+0xd3b58,base+0x384f8);
 put(base+0xd3b78,base+0x567ba);
 put(base+0xd3b80,base+0x567c4);
}
static int64_t model(uint32_t key,int64_t v){
 assert(key==32 && v==0); ++called;put(base+0x147930,v);
 word(sch+12,word(sch+12)&~4U);return 1;
}
static int64_t noChange(uint32_t,int64_t){return 1;}
static void test(unsigned expected,bool result=true,JADScheduler jadPolicy=JADScheduler::Applied){
 auto that=&service;published=0;output={};
 FINISH
 assert(published==1 && output.version==6 && output.state==expected);
 if(expected==5||expected==6)assert(!output.optionAfter && !output.controlAfter);
}
int main(int argc,char **argv){
 size_t size=0x14c000;
 auto p=(uint8_t*)mmap(nullptr,size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
 assert(p!=MAP_FAILED);base=(uintptr_t)p;
 init();
 jadPriorityRequested=true;jadPriority={base,model};jadPriorityRead=copy;
 test(1,false);test(1,true,JADScheduler::Outside);test(1,true,JADScheduler::Failed);
 jadBoard=false;test(1);jadBoard=true;
 tglHost.owner=&other;test(1);tglHost.owner=&service;
 tglHost.startingOwner=&other;test(1);tglHost.startingOwner=&service;
 for(int bit:{11,23,24,25,31,33}){put(owner+0x1190,0x2800800^(1ULL<<bit));test(1);}
 init();
 jadPriority.set=nullptr;test(2);jadPriority.set=model;
 for(auto a:{base+0x146fd8,base+0x146fe8,base+0x146ff0,base+0x147840,base+0x14bc20,
             base+0x14bc28,base+0x14bc68,base+0xd3b58,base+0xd3b78,base+0xd3b80,
             owner+0x1250,sch,sch+16}){
  auto original=get(a);put(a,a==owner+0x1250?0:original+16);test(3);put(a,original);
  fail=a;test(3);fail=0;
 }
 fail=sch+12;test(3);fail=base+0x147930;test(3);fail=0;
 put(base+0x147930,~0ULL);test(4);
 put(base+0x147930,0);word(sch+12,2);test(5);
 assert(!called);init();jadPriority.set=noChange;test(7);
 jadPriority.set=model;test(6);test(5);assert(called==1 && word(sch+12)==2);
 init(9);test(6);assert(called==2);
 requested=false;jadPreparePriority(patcher,1,base,size);assert(!jadPriority.set);requested=true;
 if(argc==2) {
  std::ifstream in(argv[1],std::ios::binary);
  in.read((char*)p,size);assert(in.gcount()==size);
  assert(get(base+0x147930)==1 && get(base+0x147840)==0);
  assert(get(base+0x146fd8)==0x147930 && get(base+0x146fe8)==0x93f87 && get(base+0x146ff0)==0x22de4);
  assert(get(base+0xd3b58)==0x384f8 && get(base+0xd3b78)==0x567ba && get(base+0xd3b80)==0x567c4);
  assert(supports(p,size) && !supports(p,0x14bc6f) && !supports(nullptr,size));
  for(unsigned i:{0,16,20,36,0x4d8,0x93f87,0x22e6d,0x22e72,0x22ea2,0x22ec6,0x22edf,0x23499,0x22f3c,0x22ef9,0x22f05,
                  0x38502,0x38510,0x385ea,0x385ef,0x38614,0x38620,0x567c8,0x3d9c6}){
   p[i]^=1;assert(!supports(p,size));p[i]^=1;
  }
  for(auto &item:patcher.offsets){
   patcher.missing=item.first;jadPreparePriority(patcher,1,base,size);test(2);
  }
  patcher.missing.clear();missingRead=true;jadPreparePriority(patcher,1,base,size);test(2);
  missingRead=false;jadPreparePriority(patcher,1,base,size);
  assert(jadPriority.set==(SetParam)(base+0x22e6a));
  assert(!mprotect(p,0xc8000,PROT_READ|PROT_EXEC));
  for(unsigned slot:{0U,3U})for(unsigned control:{0U,1U})for(unsigned option:{0U,1U}){
   init(slot);put(base+0x147930,control);word(sch+12,0x12|(option<<2));
   auto expected=control||option?6:5;test(expected);
   assert(output.optionBefore==option && output.controlBefore==control);
   assert(get(base+0x147930)==0 && word(sch+12)==0x12);
   for(unsigned i=0;i<4;++i)assert(word(sch+0x5cc+i*0x180)==4-i);
   test(5);
  }
 }
 munmap(p,size);
}
"""
for k,v in [('HELPERS',helpers),('FINISH',finish),('SYMBOLS',symbols)]:
 code=code.replace(k,v)
with tempfile.TemporaryDirectory() as directory:
 d=Path(directory); (d/'run.cpp').write_text(code)
 flags=['-arch','x86_64'] if native else ['-fsanitize=address,undefined','-fno-sanitize-recover=all']
 subprocess.run(['clang++','-std=c++17','-O1',*flags,'-I'+str(root/'WhateverXe'),d/'run.cpp','-o',d/'run'],check=True)
 subprocess.run([d/'run',*sys.argv[1:]],check=True)
