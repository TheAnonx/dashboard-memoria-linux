import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import urlopen

from collector import TelemetryCollector
from meminfo import compute_memory_metrics, parse_meminfo
from processes import read_processes
from server import run_server

MEMINFO_LINES = [
    'MemTotal:       16384000 kB',
    'MemFree:         2048000 kB',
    'MemAvailable:    8192000 kB',
    'Buffers:          512000 kB',
    'Cached:          4096000 kB',
    'SwapCached:        65536 kB',
    'Shmem:            262144 kB',
    'SReclaimable:    1024000 kB',
    'SUnreclaim:       512000 kB',
    'KernelStack:       32768 kB',
    'PageTables:        65536 kB',
    'SwapTotal:       4194304 kB',
    'SwapFree:        3145728 kB',
]
SAMPLE_MEMINFO = chr(10).join(MEMINFO_LINES) + chr(10)


class DashboardTests(unittest.TestCase):
    def test_meminfo_breakdown_sums_to_total(self) -> None:
        parsed = parse_meminfo(SAMPLE_MEMINFO)
        metrics = compute_memory_metrics(parsed)
        ram = metrics['ram']
        bd = ram['breakdown']
        self.assertEqual(ram['total_bytes'], 16384000 * 1024)
        self.assertEqual(ram['used_bytes'], 8192000 * 1024)
        self.assertEqual(
            bd['processes_bytes'] + bd['cache_bytes'] + bd['kernel_bytes'] + bd['free_bytes'],
            ram['total_bytes'],
        )
        self.assertTrue(metrics['swap']['active'])
        self.assertEqual(metrics['swap']['used_bytes'], 1048576 * 1024)

    def test_synthetic_proc_and_http_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'sys/kernel').mkdir(parents=True)
            (root / 'sys/kernel/hostname').write_text('host-teste' + chr(10), encoding='utf-8')
            (root / 'sys/kernel/osrelease').write_text('6.12.0-zen' + chr(10), encoding='utf-8')
            (root / 'uptime').write_text('1234.56 4000.00' + chr(10), encoding='utf-8')
            (root / 'meminfo').write_text(SAMPLE_MEMINFO, encoding='utf-8')

            p1 = root / '101'
            p1.mkdir()
            (p1 / 'status').write_text(
                chr(10).join([
                    'Name:\tbrave',
                    'State:\tS (sleeping)',
                    'PPid:\t1',
                    'Threads:\t12',
                    'VmRSS:\t524288 kB',
                    'VmSwap:\t16384 kB',
                ]) + chr(10),
                encoding='utf-8',
            )
            (p1 / 'smaps_rollup').write_text('Pss:\t400000 kB' + chr(10) + 'SwapPss:\t8192 kB' + chr(10), encoding='utf-8')

            p2 = root / '202'
            p2.mkdir()
            (p2 / 'status').write_text(
                chr(10).join([
                    'Name:\tpython3',
                    'State:\tR (running)',
                    'PPid:\t101',
                    'Threads:\t2',
                    'VmRSS:\t131072 kB',
                    'VmSwap:\t0 kB',
                ]) + chr(10),
                encoding='utf-8',
            )

            procs = read_processes(root, total_ram_bytes=16384000 * 1024)
            self.assertEqual(len(procs), 2)
            self.assertEqual(procs[0]['name'], 'brave')
            self.assertEqual(procs[0]['memory_bytes'], 400000 * 1024)
            self.assertEqual(procs[0]['swap_bytes'], 8192 * 1024)

            srv = run_server(host='127.0.0.1', port=0, proc_dir=str(root))
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            port = srv.server_address[1]
            try:
                with urlopen(f'http://127.0.0.1:{port}/api/snapshot?limit=all') as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode('utf-8'))
                    self.assertEqual(data['system']['hostname'], 'host-teste')
                    self.assertEqual(len(data['processes']), 2)
                with urlopen(f'http://127.0.0.1:{port}/') as html_resp:
                    html = html_resp.read().decode('utf-8')
                    self.assertIn('Dashboard da Memória', html)
                    self.assertIn('Todos', html)
                with urlopen(f'http://127.0.0.1:{port}/styles.css') as css_resp:
                    self.assertEqual(css_resp.status, 200)
                with urlopen(f'http://127.0.0.1:{port}/app.js') as js_resp:
                    self.assertEqual(js_resp.status, 200)
            finally:
                srv._stop_evt.set()
                srv.shutdown()
                srv.server_close()

    def test_live_proc_snapshot(self) -> None:
        col = TelemetryCollector(proc_dir=Path('/proc'))
        snap = col.collect_snapshot(force_history=True)
        self.assertGreater(snap['memory']['total_bytes'], 0)
        self.assertGreater(len(snap['processes']), 0)
        self.assertGreaterEqual(len(snap['history']), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
