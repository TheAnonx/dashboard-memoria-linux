'Parser and metric calculator for Linux /proc/meminfo.'

from __future__ import annotations
from typing import Any


def parse_meminfo(raw_text: str) -> dict[str, int]:
    values: dict[str, int] = {}
    for line in raw_text.splitlines():
        if ':' not in line:
            continue
        key, rest = line.split(':', 1)
        parts = rest.strip().split()
        if not parts:
            continue
        try:
            num = int(parts[0])
        except ValueError:
            continue
        unit = parts[1].lower() if len(parts) > 1 else 'kb'
        if unit == 'kb':
            values[key.strip()] = num * 1024
        elif unit == 'mb':
            values[key.strip()] = num * 1048576
        else:
            values[key.strip()] = num
    return values


def compute_memory_metrics(meminfo: dict[str, int]) -> dict[str, Any]:
    total = max(0, meminfo.get('MemTotal', 0))
    free = min(total, max(0, meminfo.get('MemFree', 0)))
    buffers = max(0, meminfo.get('Buffers', 0))
    cached = max(0, meminfo.get('Cached', 0))
    sreclaim = max(0, meminfo.get('SReclaimable', 0))
    sunreclaim = max(0, meminfo.get('SUnreclaim', 0))
    shmem = max(0, meminfo.get('Shmem', 0))
    kstack = max(0, meminfo.get('KernelStack', 0))
    ptables = max(0, meminfo.get('PageTables', 0))

    raw_cache = max(0, buffers + cached + sreclaim - shmem)
    avail = min(total, max(0, meminfo['MemAvailable'])) if 'MemAvailable' in meminfo else min(total, free + raw_cache)
    used = max(0, total - avail)

    non_free = max(0, total - free)
    cache_seg = min(non_free, raw_cache)
    rem = max(0, non_free - cache_seg)
    kernel_seg = min(rem, sunreclaim + kstack + ptables)
    proc_seg = max(0, rem - kernel_seg)

    pct = lambda v: round((v / total) * 100.0, 1) if total > 0 else 0.0

    sw_total = max(0, meminfo.get('SwapTotal', 0))
    sw_free = min(sw_total, max(0, meminfo.get('SwapFree', 0)))
    sw_used = max(0, sw_total - sw_free)
    sw_cached = min(sw_used, max(0, meminfo.get('SwapCached', 0)))
    sw_pct = round((sw_used / sw_total) * 100.0, 1) if sw_total > 0 else 0.0

    return {
        'ram': {
            'total_bytes': total,
            'used_bytes': used,
            'available_bytes': avail,
            'free_bytes': free,
            'used_percent': pct(used),
            'available_percent': pct(avail),
            'breakdown': {
                'processes_bytes': proc_seg,
                'processes_percent': pct(proc_seg),
                'cache_bytes': cache_seg,
                'cache_percent': pct(cache_seg),
                'kernel_bytes': kernel_seg,
                'kernel_percent': pct(kernel_seg),
                'free_bytes': free,
                'free_percent': pct(free),
            },
        },
        'swap': {
            'active': sw_total > 0,
            'total_bytes': sw_total,
            'used_bytes': sw_used,
            'free_bytes': sw_free,
            'cached_bytes': sw_cached,
            'used_percent': sw_pct,
        },
    }
