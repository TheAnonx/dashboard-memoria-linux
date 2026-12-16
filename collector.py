'Thread-safe telemetry collector for Linux /proc memory, swap, history, and processes.'

from __future__ import annotations
from collections import deque
from dataclasses import dataclass
from pathlib import Path
import threading
import time
from typing import Any

from meminfo import compute_memory_metrics, parse_meminfo
from processes import read_processes, read_system_info


@dataclass
class TelemetryCollector:
    proc_dir: Path = Path('/proc')
    history_capacity: int = 180
    sample_interval_s: float = 2.0

    def __post_init__(self) -> None:
        self.proc_dir = Path(self.proc_dir)
        self._lock = threading.Lock()
        self._history: deque[dict[str, Any]] = deque(maxlen=self.history_capacity)
        self._last_sample_mono: float = 0.0

    def sample_metrics(self, force: bool = False) -> dict[str, Any]:
        raw = (self.proc_dir / 'meminfo').read_text(encoding='utf-8', errors='replace')
        parsed = parse_meminfo(raw)
        metrics = compute_memory_metrics(parsed)

        now_mono = time.monotonic()
        now_epoch = time.time()
        time_label = time.strftime('%H:%M:%S', time.localtime(now_epoch))

        with self._lock:
            if force or not self._history or (now_mono - self._last_sample_mono) >= self.sample_interval_s:
                self._history.append({
                    'timestamp': round(now_epoch, 3),
                    'time_label': time_label,
                    'ram_percent': metrics['ram']['used_percent'],
                    'ram_used_bytes': metrics['ram']['used_bytes'],
                    'swap_percent': metrics['swap']['used_percent'],
                    'swap_used_bytes': metrics['swap']['used_bytes'],
                })
                self._last_sample_mono = now_mono
            history_copy = list(self._history)

        return {
            'memory': metrics['ram'],
            'swap': metrics['swap'],
            'history': history_copy,
        }

    def collect_snapshot(self, force_history: bool = False) -> dict[str, Any]:
        bundle = self.sample_metrics(force=force_history)
        total_ram = bundle['memory']['total_bytes']
        procs = read_processes(self.proc_dir, total_ram_bytes=total_ram)
        sys_info = read_system_info(self.proc_dir)
        return {
            'timestamp': round(time.time(), 3),
            'system': sys_info,
            'memory': bundle['memory'],
            'swap': bundle['swap'],
            'history': bundle['history'],
            'processes': procs,
            'process_count': len(procs),
        }
