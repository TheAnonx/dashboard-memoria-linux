'Collector for real Linux /proc processes and host metadata.'

from __future__ import annotations
import os
from pathlib import Path
from typing import Any


STATE_NAMES: dict[str, str] = {
    'R': 'Em execução',
    'S': 'Em espera',
    'D': 'Espera de disco',
    'T': 'Parado',
    't': 'Rastreamento',
    'Z': 'Zumbi',
    'X': 'Encerrado',
    'I': 'Ocioso',
}


def _kb_to_bytes(raw_val: str) -> int:
    parts = raw_val.strip().split()
    if not parts:
        return 0
    try:
        return max(0, int(parts[0])) * 1024
    except ValueError:
        return 0


def _read_pss(pid_dir: Path) -> tuple[int, int]:
    try:
        text = (pid_dir / 'smaps_rollup').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return 0, 0
    pss = 0
    swap_pss = 0
    for line in text.splitlines():
        if line.startswith('Pss:'):
            pss = _kb_to_bytes(line.split(':', 1)[1])
        elif line.startswith('SwapPss:'):
            swap_pss = _kb_to_bytes(line.split(':', 1)[1])
    return pss, swap_pss


def read_processes(proc_dir: str | Path = '/proc', total_ram_bytes: int = 0) -> list[dict[str, Any]]:
    base = Path(proc_dir)
    if not base.exists():
        return []
    try:
        entries = list(os.scandir(base))
    except OSError:
        return []

    items: list[dict[str, Any]] = []
    for entry in entries:
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        pdir = base / entry.name
        try:
            status_txt = (pdir / 'status').read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue

        name = ''
        state = 'S'
        ppid = 0
        threads = 1
        vm_rss = 0
        rss_anon = 0
        rss_file = 0
        vm_swap = 0

        for line in status_txt.splitlines():
            if ':' not in line:
                continue
            k, v = line.split(':', 1)
            v = v.strip()
            if k == 'Name':
                name = v
            elif k == 'State':
                state = v.split()[0] if v else 'S'
            elif k == 'PPid':
                ppid = int(v) if v.isdigit() else 0
            elif k == 'Threads':
                threads = max(1, int(v)) if v.isdigit() else 1
            elif k == 'VmRSS':
                vm_rss = _kb_to_bytes(v)
            elif k == 'RssAnon':
                rss_anon = _kb_to_bytes(v)
            elif k == 'RssFile':
                rss_file = _kb_to_bytes(v)
            elif k == 'VmSwap':
                vm_swap = _kb_to_bytes(v)

        if not name:
            try:
                name = (pdir / 'comm').read_text(encoding='utf-8', errors='replace').strip()
            except OSError:
                name = f'proc-{pid}'

        pss, swap_pss = _read_pss(pdir)
        mem_bytes = pss if pss > 0 else vm_rss
        swap_bytes = swap_pss if swap_pss > 0 else vm_swap
        if mem_bytes == 0 and vm_rss == 0 and swap_bytes == 0:
            continue

        mem_pct = round((mem_bytes / total_ram_bytes) * 100.0, 2) if total_ram_bytes > 0 else 0.0
        items.append({
            'pid': pid,
            'ppid': ppid,
            'name': name,
            'state_code': state,
            'state_label': STATE_NAMES.get(state, 'Ativo'),
            'threads': threads,
            'memory_bytes': mem_bytes,
            'rss_bytes': vm_rss,
            'pss_bytes': pss,
            'anon_bytes': rss_anon,
            'file_bytes': rss_file,
            'swap_bytes': swap_bytes,
            'mem_percent': mem_pct,
        })

    items.sort(key=lambda x: (x['memory_bytes'], x['rss_bytes'], -x['pid']), reverse=True)
    return items


def read_system_info(proc_dir: str | Path = '/proc') -> dict[str, Any]:
    base = Path(proc_dir)
    host = 'linux-local'
    kernel = ''
    uptime_s = 0
    try:
        host = (base / 'sys/kernel/hostname').read_text(encoding='utf-8', errors='replace').strip() or host
    except OSError:
        host = os.uname().nodename
    try:
        kernel = (base / 'sys/kernel/osrelease').read_text(encoding='utf-8', errors='replace').strip()
    except OSError:
        kernel = os.uname().release
    try:
        raw_up = (base / 'uptime').read_text(encoding='utf-8', errors='replace').split()[0]
        uptime_s = max(0, int(float(raw_up)))
    except (OSError, IndexError, ValueError):
        uptime_s = 0
    return {'hostname': host, 'kernel': kernel, 'uptime_seconds': uptime_s}
