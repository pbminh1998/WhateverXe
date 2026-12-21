"""Replay the scheduler change at the WEX Development property boundary."""
from pathlib import Path
import subprocess, tempfile, re, os, hashlib

root=Path(__file__).resolve().parents[1]
s=(root/'WhateverXe/kern_xe.cpp').read_text()
entry=s.index('bool XE::wrapTGLAcceleratorStart(')
helpers=s[s.index('static bool jadCheckSchedulerABI('):entry]
wrapper=s[entry:s.index('\n}',entry)]
before=wrapper.index('auto dev=OSDynamicCast(OSDictionary,that->getProperty("Development"));')
after=wrapper.index('pci->setProperty("N97NativeStartAllowed"',before)
call=wrapper.index('bool result = FunctionCast(wrapTGLAcceleratorStart')
report=wrapper.index('jadReportScheduler(that,jadPolicy,result);')
assert before<after<call<report and wrapper.count('jadConfigureScheduler(')==1
initial=re.search('JADScheduler jadPolicy=.*?;',wrapper)[0]
startup=wrapper[before:after]
publish=wrapper[report:wrapper.index(';',report)+1]
qualify=re.search(r'__atomic_store_n\(&jadSchedulerABI,.*?__ATOMIC_RELEASE\);',s,re.S)[0]
# Minimal independent instruction fixtures from the shared accelerator image. Optional
# local original image replay does not distribute the binary.
image=bytearray(0x94bdb)
for address,pattern in [
 (0x27488,'488d3537d606004c89e731d2e80d0c000021d848c1e021'),
 (0x276c4,'488d35ffd406004c89e7ba01000000e8ce090000c1e01f498b8c2490110000'),
 (0x37cc1,'8b8690110000c1e81f8d348502000000')]:
 data=bytes.fromhex(pattern)
 image[address:address+len(data)]=data
for address,key in [(0x94ac6,b'EnableMultiContext'),(0x94bca,b'EnablePreemption')]:
 image[address:address+len(key)]=key
if os.getenv('JAD_TGL_IMAGE'):
 image=Path(os.environ['JAD_TGL_IMAGE']).read_bytes()
 assert hashlib.sha256(image).hexdigest()=='6c8ab6cce50b9529679ee4fdf5b1c37d091677d945076f41cb4b7f8196c51449'
code=r"""
#include <cstdint>
#include <cstring>
#include <cassert>
#include <map>
#include <string>
#include <fstream>
#include <vector>
static bool jadBoard,jadSchedulerABI;
static int failure, live, attempts, calls, reports;
static uint32_t output[7];
#define OSDynamicCast(T, x) dynamic_cast<T *>(x)
struct Object {
 int refs=1;
 Object(){++live;}
 virtual ~Object(){--live;}
 void release(){if (!--refs) delete this;}
};
struct OSNumber:Object {
 uint64_t n;
 explicit OSNumber(uint64_t a):n(a){}
 uint64_t unsigned64BitValue(){return n;}
 static OSNumber *withNumber(uint64_t n,unsigned w){
  assert(w==32);return failure==2 && !n?nullptr:new OSNumber(n);
 }
};
struct OSDictionary:Object {
 std::map<std::string,Object*> m;
 static OSDictionary *withDictionary(OSDictionary *d){
  if (++attempts==2 && failure==1) return nullptr;
  auto c=new OSDictionary;
  for(auto &kv:d->m){c->m[kv.first]=kv.second;++kv.second->refs;}
  return c;
 }
 bool setObject(const char *key,Object *v){
  if(attempts==2 && ((failure==3 && !strcmp(key,"EnableMultiContext")) ||
     (failure==4 && !strcmp(key,"EnablePreemption"))))return false;
  auto &old=m[key];++v->refs;if(old)old->release();old=v;return true;
 }
 void add(const char *key,uint64_t n){auto p=new OSNumber(n);assert(setObject(key,p));p->release();}
 Object *getObject(const char *key){return m.count(key)?m.at(key):nullptr;}
 uint64_t num(const char *key){return dynamic_cast<OSNumber*>(m.at(key))->n;}
 ~OSDictionary(){for(auto &kv:m)kv.second->release();}
};
struct IOService {
 uint8_t storage[0x1200]{};
 OSDictionary *dev=new OSDictionary;
 Object *getProperty(const char *key){
  if(!strcmp(key,"Development")) return dev;
  return failure==6 && !strcmp(key,"EnablePreemption") ? dev : nullptr;
 }
 bool setProperty(const char *key,OSDictionary *d){
  assert(!strcmp(key,"Development"));
  if(++calls==1 && failure==5)return false;
  ++d->refs;dev->release();dev=d;return true;
 }
 ~IOService(){dev->release();}
};
struct IORegistryEntry {
 static IORegistryEntry *getRegistryRoot(){static IORegistryEntry r;return &r;}
 bool setProperty(const char *k,uint32_t *v,size_t n){
  ++reports;assert(n==28 && !strcmp(k,"WEXJADScheduler"));memcpy(output,v,n);return true;
 }
};
HELPERS
void install(bool jadDonor,const uint8_t *address,size_t size){QUALIFY}
bool start(IOService *that,bool result,uint64_t flags){
 INITIAL
 STARTUP
 memcpy(that->storage+0x1190,&flags,8);
 PUBLISH
 return result;
}
void run(int fault,int expected,bool ok=true,unsigned multi=0,unsigned pre=0){
 attempts=calls=reports=0;failure=fault;
 IOService service;
 auto orig=service.dev;++orig->refs;
 if(fault!=7)orig->add("EnableMultiContext",fault==8?0x100000001ULL:1);
 if(fault==9){auto obj=new Object;orig->setObject("EnablePreemption",obj);obj->release();}
 else orig->add("EnablePreemption",1);
 orig->add("GraphicsSchedulerSelect",0);orig->add("MultiForceWakeSelect",0);
 orig->add("Unrelated",37);
 const uint64_t flags=0xfffffffc7c7ff7ffULL | 0x2800800ULL |
   (uint64_t(multi)<<33) | (uint64_t(pre)<<31);
 assert(start(&service,ok,flags)==ok);
 assert(calls==(fault==5?2:1) && reports==(expected?1:0));
 auto final=service.dev;
 assert(final!=orig && orig->num("GraphicsSchedulerSelect")==0);
 assert(final->num("GraphicsSchedulerSelect")==5 && final->num("MultiForceWakeSelect")==1);
 assert(final->num("Unrelated")==37);
 for(const auto *key:{"EnableMultiContext","EnablePreemption"}){
  if(expected==4){assert(final->num(key)==0 && orig->num(key)==1);}
  else assert(final->getObject(key)==orig->getObject(key));
 }
 if(expected){
  assert(output[0]==5 && output[1]==unsigned(expected) && output[2]==ok);
  if(expected==4 && ok){
   assert(output[3]==multi && output[4]==pre && output[5]==5 && output[6]==1);
  } else for(int i=3;i<=6;++i)assert(output[i]==~0U);
 }
 orig->release();
}
int main(int argc,char **argv){
 assert(argc==2);std::ifstream file(argv[1],std::ios::binary);
 std::vector<uint8_t> image((std::istreambuf_iterator<char>(file)),{});
 auto p=image.data();const auto n=image.size();
 install(true,p,n);assert(jadSchedulerABI);jadBoard=false;run(0,0);
 jadBoard=true;install(false,p,n);run(0,1);
 install(true,nullptr,n);run(0,1);install(true,p,0x94bda);run(0,1);
 for (size_t i:{0x27488,0x2749e,0x276c4,0x276e2,0x37cc1,0x37cd0,0x94ac6,0x94bda}){
  p[i]^=1;install(true,p,n);run(0,1);p[i]^=1;
 }
 install(true,p,n);
 for(int i=1;i<=9;i++)run(i,i<=5?3:2);
 run(0,4,false);
 for(unsigned i=0;i<4;i++)run(0,4,true,i&1,i>>1);
 assert(live==0);
}
"""
for marker,value in [('HELPERS',helpers),('QUALIFY',qualify),('INITIAL',initial),('STARTUP',startup),('PUBLISH',publish)]:
 code=code.replace(marker,value)
with tempfile.TemporaryDirectory() as td:
 t=Path(td)
 (t/'replay.cpp').write_text(code)
 (t/'image').write_bytes(image)
 subprocess.run(['clang++','-std=c++17','-fsanitize=address,undefined','-fno-sanitize-recover=all',str(t/'replay.cpp'),'-o',str(t/'test')],check=True)
 subprocess.run([t/'test',t/'image'],check=True)
