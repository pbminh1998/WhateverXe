"""Exercise the exact wake adapter against simulated MMIO under sanitizers."""
from pathlib import Path
import subprocess,tempfile
base=Path(__file__).resolve().parents[1]/'WhateverXe'
src=(base/'kern_xe.cpp').read_text()
adapter=src[src.index('struct Display13FBComboPHYIO'):src.index('// Called with the display owner lock. No framebuffer or connector owns this')]
code=r'''
#include <cstdint>
#include <cassert>
#include <cstring>
#include <vector>
#include <cstdio>
#include "kern_display13_combo_phy.hpp"
struct IOMemoryMap {
 std::vector<uint32_t> regs=std::vector<uint32_t>(0x400000);
 uintptr_t getVirtualAddress(){return reinterpret_cast<uintptr_t>(regs.data());}
};
struct Display13FBPowerIO {
 IOMemoryMap *map;
 uint32_t read(uint32_t r) const {return map->regs.at(r/4);}
};
struct Display13FBBootIO:Display13FBPowerIO {
 explicit Display13FBBootIO(IOMemoryMap *m):Display13FBPowerIO{m}{}
 bool readable(uint32_t r) const {return map && r<=0x1000000-4;}
};
uint32_t result[17];
struct IORegistryEntry {
 static IORegistryEntry *getRegistryRoot(){static IORegistryEntry i;return &i;}
 void setProperty(const char *key,uint32_t *values,size_t size) {
  assert(!strcmp(key,"WEXDisplay13ComboPHY") && size==sizeof(result));
  memcpy(result,values,size);
 }
};
ADAPTER
int main() {
 using namespace Display13ComboPHY;
 for(auto mask:{1U,2U,3U})for(auto ready:{0U,1U,2U,3U})for(auto bad:{0U,1U,2U,3U}) {
  IOMemoryMap memory;
  for(unsigned p=0;p<2;p++) {
   if(ready&(1u<<p))memory.regs[(base(p)+CompDW0)/4]=CompInit;
   if(bad&(1u<<p))memory.regs[(base(p)+CompDW3)/4]=UINT32_MAX;
  }
  const auto before=memory.regs;
  display13ComboPHYRestore(&memory,mask);
  const bool a=(ready&1)||!(bad&1);
  const bool b=(mask&2) && a;
  assert(result[0]==1 && result[1]==(ready&1) && result[4]==a);
  assert(result[9]==bool(b&&(ready&2)) && result[12]==bool(b&&((ready&2)||!(bad&2))));
  for(unsigned p=0;p<2;++p) {
   auto start=base(p)/4;
   const bool wrote=(!p||b) && !((ready|bad)&(1<<p));
   if(wrote)assert(memory.regs[start+CompDW0/4]&CompInit);
   else assert(!memcmp(&before[start],&memory.regs[start],0x1000));
  }
  Display13FBComboPHYIO io(&memory);
  io.write(0x42084,123);
  assert(!memory.regs[0x42084/4]);
 }
 puts("PASS HDMI wake adapter, 48 A/B combinations and unlisted write exclusion");
}
'''
with tempfile.TemporaryDirectory() as d:
 p=Path(d)
 (p/'run.cpp').write_text(code.replace('ADAPTER',adapter))
 subprocess.run(['clang++','-std=c++17','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(base),str(p/'run.cpp'),'-o',str(p/'run')],check=True)
 subprocess.run([str(p/'run')],check=True)
