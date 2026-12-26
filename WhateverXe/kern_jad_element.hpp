// JADHTH02 render engine. Qualify a same-context completion against the
// active execution list, without relaxing the generic Gen12 classifier.
// Related evidence: b00t0x/WhateverXe issues 171 and 213, and
// jkbuha/WhateverXe 4a63da2 (two list elements with one context ID).
#ifndef KERN_JAD_ELEMENT_HPP
#define KERN_JAD_ELEMENT_HPP
#include "kern_tgl_csb.hpp"
#include <stddef.h>
#include <string.h>

namespace JADElement {
// Called only for the UUID-qualified Intel driver and resolved CSB methods.
// Pin the element handler's call to the validator, both list offsets,
// context ID comparison, wait branch, completion and slot movement.
inline bool supports(const uint8_t *p, size_t size) {
    if (!p || size < 0x3c854) return false;
    const uint8_t validate[] {
        0x55,0x48,0x89,0xe5,0x48,0x8b,0x07,0x48,0x85,0xc0,0x74,0x16,0x48,0x8b,
        0x00,0x8b,0x4e,0x04,0xc1,0xe9,0x05,0x81,0xe1,0xff,0x07,0x00,0x00,0x39,
        0x48,0x7c,0x75,0x0a,0x5d,0xc3
    };
    if (memcmp(p+0x3c3e6,validate,sizeof(validate))) return false;
    const uint8_t select[] {
        0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x50,
        0x49,0x89,0xf7,0x48,0x89,0xfb,0x8b,0x47,0x50,0x48,0xc1,0xe0,0x04,0x48,
        0x8d,0x7c,0x07,0x30,0xe8,0xe9,0xfd,0xff,0xff,0x8b,0x43,0x50,0x48,0xc1,
        0xe0,0x04,0x4c,0x8b,0x64,0x03,0x30,0x48,0x8b,0x44,0x03,0x38,0x4d,0x8b,
        0x34,0x24,0x4c,0x8b,0x28
    };
    if (memcmp(p+0x3c5d8,select,sizeof(select))) return false;
    const uint8_t compare[] {
        0x41,0x0f,0xb6,0x7d,0x78,0x41,0x3a,0x7e,0x78,0x0f,0x84,0xc8,0x00,0x00,
        0x00
    };
    if (memcmp(p+0x3c68b,compare,sizeof(compare))) return false;
    const uint8_t wait[] {
        0x41,0x80,0x3f,0x00,0x79,0x2a
    };
    if (memcmp(p+0x3c77e,wait,sizeof(wait))) return false;
    const uint8_t finish[] {
        0x41,0x80,0x3f,0x00,0x78,0x38,0x49,0x8b,0x04,0x24,0x49,0x8b,0x4c,0x24,
        0x10,0x48,0x8b,0x80,0xb8,0x00,0x00,0x00,0x48,0x63,0x40,0x20,0x48,0x8b,
        0x53,0x20,0x48,0x8b,0x84,0xc2,0xa0,0x0a,0x00,0x00,0x48,0x89,0x88,0x00,
        0x40,0x00,0x00
    };
    if (memcmp(p+0x3c7ba,finish,sizeof(finish))) return false;
    const uint8_t advance[] {
        0x8b,0x43,0x50,0x48,0xc1,0xe0,0x04,0x48,0x8b,0x4c,0x03,0x38,0x48,0x89,
        0x4c,0x03,0x30,0x48,0xc7,0x44,0x03,0x38,0x00,0x00,0x00,0x00
    };
    if (memcmp(p+0x3c809,advance,sizeof(advance))) return false;
    return true;
}

// Raw equality alone is ambiguous. Only accept an exact render event with
// zero submission counters, zero switch/wait detail and no additional bits.
// Require the original status-page sample, never just an MMIO fallback.
template<typename Reader>
inline bool proven(const TGLCSB::Sample &sample, const TGLCSB::LegacyEntry &entry,
                   uintptr_t streamer, Reader read) {
    const uint32_t id = (sample.raw >> 15) & 0x7ff;
    const uint64_t encoded = static_cast<uint64_t>(id) << 15;
    if (!id || id == 0x7ff || sample.raw != (encoded | (encoded << 32)) ||
        sample.index >= TGLCSB::Capacity || sample.source == TGLCSB::Source::MMIO ||
        entry.flags != 0x8010 || entry.identity != (id << 5) ||
        !streamer || streamer > UINTPTR_MAX-0x54) return false;

    // The caller retains the streamer's serialization. A single item,
    // duplicate pointer, wrong bank, or reused ID is insufficient evidence.
    uint32_t index, check, contextID;
    uintptr_t first, second, a, b, again;
    if (!read(streamer+0x50,&index,sizeof(index)) || index > 1) return false;
    const auto bank = streamer+0x30+index*16;
    if (!read(bank,&first,sizeof(first)) || !first ||
        !read(bank+8,&second,sizeof(second)) || !second || first == second ||
        !read(first,&a,sizeof(a)) || !a || a > UINTPTR_MAX-0x80 ||
        !read(second,&b,sizeof(b)) || a != b ||
        !read(a+0x7c,&contextID,sizeof(contextID)) || contextID != id) return false;
    return read(bank,&again,sizeof(again)) && again == first &&
           read(bank+8,&again,sizeof(again)) && again == second &&
           read(streamer+0x50,&check,sizeof(check)) && check == index;
}
}
#endif
