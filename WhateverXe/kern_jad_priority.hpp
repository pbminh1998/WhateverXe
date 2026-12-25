// The host scheduler has a separate priority control, independent of the
// Development dictionary. Synchronize through the driver's normal setter.
#ifndef KERN_JAD_PRIORITY_HPP
#define KERN_JAD_PRIORITY_HPP
#include <stdint.h>
#include <stddef.h>
#include <string.h>

namespace JADPriority {
using SetParam = int64_t (*)(uint32_t, int64_t);
struct Binding {
    uintptr_t base {};
    SetParam set {};
};
enum State : uint32_t {
    Ineligible=1, UnknownDriver, WrongOwner, UnexpectedControl, AlreadyOff, Applied, Unverified
};
struct Result {
    uint32_t version {6}, state {Ineligible};
    uint32_t controlBefore {~0U}, optionBefore {~0U}, controlAfter {~0U}, optionAfter {~0U};
};

constexpr size_t Control = 0x147930, Selector = 0x147840, Owners = 0x14bc20;
constexpr size_t Vtable = 0xd3950, Oid = 0x146fc0;
constexpr uint32_t Parameter = 32;

// All referenced relative branches are internal to this image. Verify the
// setter dispatch for parameter 32, the native update chain and the bit
// consumed by the render streamer. Do not change code or patch the sysctl.
inline bool supports(const uint8_t *p, size_t size) {
    if (!p || size < Owners+10*sizeof(uintptr_t) ||
        reinterpret_cast<uintptr_t>(p)>UINTPTR_MAX-size) return false;
    const uint8_t imageId[] {
        0xba,0x3a,0xa1,0xc0,0xfe,0x6b,0x33,0xb3,0x9d,0x85,0x73,0xf8,0x48,0x39,0x4e,0x3d
    };
    // The kernel collection may reorder load commands.
    uint32_t magic, count, bytes;
    memcpy(&magic,p,4); memcpy(&count,p+16,4); memcpy(&bytes,p+20,4);
    if (magic!=0xfeedfacf || bytes>size-32 || count>bytes/8) return false;
    size_t at=32, end=32+bytes;
    bool matched=false;
    for (unsigned i=0;i<count;++i) {
        if (end-at<8) return false;
        uint32_t cmd,n;
        memcpy(&cmd,p+at,4); memcpy(&n,p+at+4,4);
        if (n<8 || n>end-at) return false;
        if (cmd==0x1b) {
            if (matched || n!=24 || memcmp(p+at+8,imageId,16)) return false;
            matched=true;
        }
        at+=n;
    }
    if (!matched || at!=end) return false;
    const uint8_t setter[] {0x55,0x48,0x89,0xe5,0x31,0xd2,0x5d,0xe9,0,0,0,0};
    // Verify the control array and selected accelerator used by the setter.
    // Their RIP-relative targets must match the table inspected below.
    const uint8_t table[] {
        0x48,0x8d,0x0d,0x8a,0x49,0x12,0,0x4c,0x8b,0x24,0xd9,0x83,0xff,0x2a,0x0f,0x87,0x88,0,0,0,
        0x48,0xb8,3,0,0,0,0,6,0,0,0x48,0x0f,0xa3,0xd8,0x73,0x78
    };
    const uint8_t selected[] {
        0x48,0x8b,5,0x76,0x49,0x12,0,0x48,0x83,0xf8,9,0x0f,0x87,0xe2,4,0,0,0x48,0x89,0x5d,0xb8,
        0x4c,0x89,0x7d,0xd0,0x48,0x8d,0x0d,0x3d,0x8d,0x12,0,0x4c,0x8b,0x3c,0xc1,0x4d,0x85,0xff,
        0x0f,0x84,0xc6,4,0,0
    };
    const uint8_t getter[] {0x48,0x8d,0x0d,0x93,0x43,0x12,0,0x48,0x8b,4,0xc1,0x5d,0xc3};
    const uint8_t store[] {0x4c,0x89,0x3c,0xd9,0x41,0x83,0xfd,0x30,0x0f,0x85,0x7a,0xff,0xff,0xff};
    const uint8_t dispatch[] {
        0x41,0x8d,0x5d,0xe4,0x83,0xfb,5,0x77,0x10,0x49,0x8b,0xbf,0x50,0x12,0,0,
        0x48,0x8b,7,0xff,0x90,8,2,0,0
    };
    const uint8_t update[] {
        0x48,0x89,0xfb,0xe8,0x0e,0,0,0,0x48,0x89,0xdf,0x48,0x83,0xc4,8,0x5b,0x5d,0xe9,0xcc,0,0,0
    };
    const uint8_t options[] {
        0xbf,0x20,0,0,0,0xe8,0xfd,0xad,0xfe,0xff,0x48,0x85,0xc0,0x0f,0x95,0xc1,
        0x8a,0x53,0x0c,0x80,0xe2,4,0xc0,0xea,2,0x38,0xd1,0x74,0x1e,0x48,0x8b,0x0b,
        0x48,0x89,0xdf,0xbe,4,0,0,0,0x48,0x85,0xc0,0x74,8,0xff,0x91,0x28,2,0,0,
        0xeb,6,0xff,0x91,0x30,2,0,0
    };
    const uint8_t clear[] {0x55,0x48,0x89,0xe5,0xf7,0xd6,0x21,0x77,0x0c,0x5d,0xc3};
    const uint8_t render[] {0x48,0x8b,0x47,0x20,0x8a,0x40,0x0c,0xc0,0xe8,2,0x24,1};
    return !memcmp(p+0x93f87,"schedPriPreemption",19) &&
        !memcmp(p+0x22e9f,table,sizeof(table)) && !memcmp(p+0x22ec3,selected,sizeof(selected)) &&
        !memcmp(p+0x23496,getter,sizeof(getter)) &&
        !memcmp(p+0x22e6a,setter,sizeof(setter)) && !memcmp(p+0x22f3b,store,sizeof(store)) &&
        !memcmp(p+0x22ef0,dispatch,sizeof(dispatch)) && !memcmp(p+0x384fe,update,sizeof(update)) &&
        !memcmp(p+0x385e9,options,sizeof(options)) && !memcmp(p+0x567c4,clear,sizeof(clear)) &&
        !memcmp(p+0x3d9be,render,sizeof(render));
}

template<class Read>
inline bool inspect(const Binding &b, uintptr_t owner, Read &read, uint32_t &control, uint32_t &option) {
    const auto base=b.base;
    auto equal=[&](uintptr_t a,uintptr_t expected){
        uintptr_t value {};
        return read(a,&value,sizeof(value)) && value==expected;
    };
    // The native setter addresses a global table. Reject a different selected
    // accelerator, any second live instance, or a changed OID/vtable binding.
    uintptr_t slot {}, scheduler {};
    if (!equal(base+Oid+0x18,base+Control) || !equal(base+Oid+0x28,base+0x93f87) ||
        !equal(base+Oid+0x30,base+0x22de4) ||
        !read(base+Selector,&slot,sizeof(slot)) || slot>=10) return false;
    for (unsigned i=0;i<10;++i)
        if (!equal(base+Owners+8*i,i==slot?owner:0)) return false;
    if (owner>UINTPTR_MAX-0x1258 || !read(owner+0x1250,&scheduler,sizeof(scheduler)) ||
        !scheduler || scheduler>UINTPTR_MAX-0x18 || !equal(scheduler,base+Vtable) ||
        !equal(scheduler+0x10,owner) || !equal(base+Vtable+0x208,base+0x384f8) ||
        !equal(base+Vtable+0x228,base+0x567ba) || !equal(base+Vtable+0x230,base+0x567c4))
        return false;
    uint64_t knob {};
    uint32_t options {};
    if (!read(base+Control,&knob,sizeof(knob)) || !read(scheduler+12,&options,4)) return false;
    control=knob<=1?static_cast<uint32_t>(knob):~0U;
    option=(options>>2)&1;
    return true;
}

template<class Read>
inline Result apply(const Binding &b,uintptr_t owner,bool eligible,Read read) {
    Result r;
    if (!owner || !eligible) return r;
    if (!b.base || !b.set) {r.state=UnknownDriver;return r;}
    if (!inspect(b,owner,read,r.controlBefore,r.optionBefore)) {r.state=WrongOwner;return r;}
    if (r.controlBefore>1) {r.state=UnexpectedControl;return r;}
    if (!r.controlBefore && !r.optionBefore) {
        r.controlAfter=r.optionAfter=0;r.state=AlreadyOff;return r;
    }
    // Same parameter and value as debug.intel.schedPriPreemption=0.
    // No interception of later requests and no changes to fence completion.
    b.set(Parameter,0);
    r.state=inspect(b,owner,read,r.controlAfter,r.optionAfter) && !r.controlAfter && !r.optionAfter ?
        Applied : Unverified;
    return r;
}
}
#endif
