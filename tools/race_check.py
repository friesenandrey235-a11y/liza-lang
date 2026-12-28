"""Проверка Journal на двух независимых серверах и параллельном читателе."""
import argparse
from time import perf_counter_ns
from math import ceil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Barrier
from urllib.parse import urlsplit

from liza.webtest import request

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def serving(args):
    proc = subprocess.Popen([ROOT/'liza-cli','serve',ROOT/'Journal/main.liza','--port','0',*args],
                            stdout=subprocess.PIPE, text=True)
    try:
        banner = proc.stdout.readline()
        if not banner:
            raise RuntimeError("Сервер не запустился")
        yield "127.0.0.1", urlsplit(banner.split()[2]).port
    finally:
        proc.terminate()
        proc.wait(timeout=6)
        proc.stdout.close()


def run(count, args):
    outcomes = Counter()
    latencies = []
    with ExitStack() as stack, ThreadPoolExecutor(max_workers=3) as pool:
        addresses = [stack.enter_context(serving(args)) for _ in range(3)]
        result = request(addresses[0], 'POST', '/api/entries', {'title':'Demo','project':'Lab'})
        assert result['status'] == 201
        row = result['body']
        path = '/api/entries/' + str(row['id'])
        for i in range(count):
            gate = Barrier(3)
            def client(n):
                gate.wait(timeout=10)
                if n == 2:
                    return request(addresses[n], 'GET', path, None)
                started = perf_counter_ns()
                reply = request(addresses[n], 'PATCH', path,
                               {'revision':row['revision'],'title':f'edit-{i}-{n}'})
                return reply, (perf_counter_ns()-started)/1e6
            (a,ta),(b,tb),read = list(pool.map(client, range(3)))
            latencies.extend((ta,tb))
            statuses = tuple(sorted([a['status'], b['status']]))
            outcomes[statuses] += 1
            winner = [v['body'] for v in (a,b) if v['status'] == 200]
            saved = request(addresses[0],'GET',path,None)
            assert saved['status'] == 200 and winner == [saved['body']], (i, statuses)
            assert winner[0]['revision'] == row['revision'] + 1
            assert winner[0]['title'] in (f'edit-{i}-0', f'edit-{i}-1')
            assert read['status'] == 200 and read['body'] in (row,winner[0]), (i,read)
            row = winner[0]
    print(json.dumps({'pairs':count, 'patch_p95_ms':round(sorted(latencies)[ceil(.95*len(latencies))-1],3),
                      'unexpected_pair_fraction':1-outcomes[(200,409)]/count,'status_pairs':{str(k):v for k,v in outcomes.items()},
                      'verified_parallel_reads':count,'final_revision':row['revision']}))
    if outcomes != {(200,409):count}:
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--pairs', type=int, default=30)
    parser.add_argument('--test-cluster', type=Path)
    opts = parser.parse_args()
    if opts.pairs < 1 or not __debug__:
        parser.error('Нужны проверки Python и положительное число пар')
    if opts.test_cluster:
        if not (opts.test_cluster/'cluster/postmaster.pid').is_file():
            parser.error('Только из tools/pg_test.sh')
        os.environ['LIZA_POSTGRES_DSN'] = f'host={opts.test_cluster} dbname=postgres'
        run(opts.pairs,['--postgres'])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(opts.pairs,['--db',str(Path(tmp)/'race.sqlite3')])
