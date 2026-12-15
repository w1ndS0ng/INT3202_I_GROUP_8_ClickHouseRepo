"""Local CDC-to-browser timing for chapter 5 on Linux.

Run python scripts/exp_uet_cdc.py NEW_OUTPUT.json as a non-root user.
Compare with artifacts/addons/uet_cdc_20261214.json. The test starts private
services and needs no connection to an existing database. Set KAFKA_HOME
to the unpacked Kafka 4.2.2 binary distribution. Put Java, PostgreSQL 18
tools (with test_decoding) and ClickHouse on PATH. The measured setup used
Java 25, PostgreSQL 18.3, ClickHouse 26.10.3.7, Chrome 155 at /usr/bin/google-chrome,
psycopg[binary] 3.3.10, kafka-python 3.0.13 and playwright 1.66.0.

One headless browser acknowledges each updated batch. This is a separate
workload from the 16-reader windows and paced modes in exp_uet_supplement.py.
"""
import base64
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid

import kafka
import psycopg
from playwright.sync_api import sync_playwright
import exp_uet_supplement as ch

now = time.perf_counter
BATCHES = 30
SIZE = 5000
UI = b"""<!doctype html><meta charset=utf-8><title>Payment monitor</title>
<h1>Payment monitor</h1><main id="state">Waiting</main>
<script>
let shown=0;
async function refresh() {
  const r=await fetch('/state',{cache:'no-store'});
  const [n,count,total]=await r.json();
  if(n>shown){
    shown=n;
    document.querySelector('main').textContent='Batch '+n+' | Events '+count+' | Net '+total;
    await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
    await fetch('/paint/'+n+'/'+count+'/'+total,{method:'POST'});
  }
  setTimeout(refresh,100);
}
refresh();
</script>"""


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=60)


def start_kafka(root, stack):
    home = Path(os.environ['KAFKA_HOME'])
    server, ctrl = free_port(),free_port()
    address = f'127.0.0.1:{server}'
    cfg = root/'kafka.properties'
    cfg.write_text(f"""process.roles=broker,controller
node.id=1
controller.quorum.bootstrap.servers=127.0.0.1:{ctrl}
listeners=PLAINTEXT://{address},CONTROLLER://127.0.0.1:{ctrl}
advertised.listeners=PLAINTEXT://{address}
inter.broker.listener.name=PLAINTEXT
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
log.dirs={root}/records
num.partitions=1
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
""")
    cmd = ['java','-Xms192m','-Xmx512m','-cp',str(home/'libs/*')]
    cluster = base64.urlsafe_b64encode(uuid.uuid4().bytes).decode().rstrip('=')
    subprocess.run(cmd+['kafka.tools.StorageTool','format','--standalone','-t',cluster,'-c',str(cfg)],
                   check=True,cwd=root)
    log = stack.enter_context((root/'kafka.log').open('w'))
    proc = subprocess.Popen(cmd+['kafka.Kafka',str(cfg)],cwd=root,stdout=log,stderr=log)
    stack.callback(stop,proc)
    for _ in range(150):
        if proc.poll() is not None:
            raise RuntimeError((root/'kafka.log').read_text()[-1400:])
        try:
            with socket.create_connection(('127.0.0.1',server),.2):
                return address
        except OSError:
            time.sleep(.2)
    raise TimeoutError('Kafka')


def start_services(root, stack):
    address = start_kafka(root,stack)
    print('Kafka ready')
    data = root/'db'
    subprocess.run(['initdb','-D',str(data),'-A','trust','--no-locale','-E','UTF8'],check=True,
                   cwd=root,stdout=subprocess.DEVNULL)
    pg = ['pg_ctl','-D',str(data)]
    subprocess.run(pg+['-l',str(root/'pg.log'),'-o',f"-k {root} -h '' -c wal_level=logical -c io_method=sync",'-w','start'],
                   check=True,cwd=root)
    stack.callback(subprocess.run,pg+['-m','fast','-w','stop'],cwd=root,check=True)
    db = stack.enter_context(psycopg.connect(host=str(root),dbname='postgres',autocommit=True))
    db.execute('CREATE TABLE payments (id integer PRIMARY KEY, batch integer, amount integer)')
    db.execute("SELECT pg_create_logical_replication_slot('feed','test_decoding')")
    server = ch.setup(root)
    stack.callback(stop,server)
    for _ in range(100):
        try:
            print('ClickHouse',ch.run('SELECT version()'))
            break
        except OSError:
            ch.local.conn.close()
            time.sleep(.1)
    ch.run('CREATE TABLE events (id UInt64, batch UInt32, amount Int64) ENGINE=Null')
    ch.run('CREATE TABLE totals (batch UInt32, cnt UInt64, net Int64) ENGINE=SummingMergeTree ORDER BY batch')
    ch.run('CREATE MATERIALIZED VIEW update_sum TO totals AS SELECT batch,count() cnt,sum(amount) net FROM events GROUP BY batch')
    producer = kafka.KafkaProducer(bootstrap_servers=address,acks='all',linger_ms=0)
    stack.callback(producer.close)
    producer.send('payments',b'ready').get(timeout=30)
    reader = kafka.KafkaConsumer(bootstrap_servers=address,enable_auto_commit=False,auto_offset_reset='earliest')
    stack.callback(reader.close)
    reader.assign([kafka.TopicPartition('payments',0)])
    assert consume(reader)==b'ready'
    return db,producer,reader


def consume(reader):
    events = reader.poll(timeout_ms=10000,max_records=1)
    if not events:
        raise TimeoutError('Kafka poll')
    return next(iter(events.values()))[0].value


def browser(stack,marks):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            if self.path=='/state':
                row = ch.run('SELECT max(batch),sum(cnt),sum(net) FROM totals')
                content = json.dumps(list(map(int,row.split()))).encode()
            else:
                content = UI
            self.send_response(200)
            self.send_header('Content-Type','text/html' if content==UI else 'application/json')
            self.end_headers()
            self.wfile.write(content)

        def do_POST(self):
            stamp = now()
            _,kind,n,count,net = self.path.split('/')
            assert kind=='paint'
            marks[int(n)] = (stamp,int(count),int(net))
            self.send_response(204)
            self.end_headers()

    http = ThreadingHTTPServer(('127.0.0.1',0),Handler)
    stack.callback(http.server_close)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    stack.callback(http.shutdown)
    playwright = stack.enter_context(sync_playwright())
    chrome = playwright.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True)
    stack.callback(chrome.close)
    page = chrome.new_page()
    page.goto(f'http://127.0.0.1:{http.server_port}/')
    page.wait_for_timeout(300)
    return chrome.version,page


def measure(db,producer,reader,marks,page):
    entries = []
    for k in range(1,BATCHES+1):
        first = (k-1)*SIZE+1
        start = now()
        rows = [(i,k,-20 if i%10==0 else 100) for i in range(first,first+SIZE)]
        time.sleep(max(0,start+.5-now()))
        send = now()
        with db.transaction():
            with db.cursor().copy('COPY payments FROM STDIN') as copy:
                for row in rows:
                    copy.write_row(row)
        commit = now()
        changes = db.execute("SELECT data FROM pg_logical_slot_get_changes('feed',NULL,NULL)").fetchall()
        decoded = [tuple(map(int,re.findall(r'\[integer\]:(-?\d+)',row))) for row, in changes if 'INSERT:' in row]
        assert decoded == rows
        msg = ''.join(f'{i}\t{n}\t{v}\n' for i,n,v in decoded).encode()
        publish = now()
        producer.send('payments',msg).get(timeout=10)
        payload = consume(reader)
        recv = now()
        assert msg==payload
        ch.run('INSERT INTO events FORMAT TabSeparated\n'+payload.decode())
        inserted = now()
        entries.append(dict(batch=k,first_id=first,source=start,send=send,commit=commit,
                            publish=publish,received=recv,inserted=inserted))
    page.wait_for_function(f"document.querySelector('main').textContent.includes('Batch {BATCHES} |')",timeout=5000)
    page.wait_for_timeout(300)
    print('DOM',page.locator('main').inner_text())
    assert len(marks)==BATCHES
    for row in entries:
        k = row['batch']
        paint,count,total = marks[k]
        assert count==k*SIZE and total==k*SIZE*88
        row.update(ack=paint,count=count,net=total)
    assert db.execute('SELECT count(*),sum(amount) FROM payments').fetchone()==(SIZE*BATCHES,SIZE*BATCHES*88)
    return entries


def main():
    path = Path(sys.argv[1])
    if path.exists():
        raise FileExistsError(path)
    with tempfile.TemporaryDirectory(prefix='slo-local-') as tmp, ExitStack() as stack:
        db,producer,reader = start_services(Path(tmp),stack)
        marks = {}
        version,page = browser(stack,marks)
        info = dict(postgres=db.execute('SHOW server_version').fetchone()[0],chrome=version,
                    clickhouse=ch.run('SELECT version()'),kafka=Path(os.environ['KAFKA_HOME']).name,
                    start=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
        print(info)
        entries = measure(db,producer,reader,marks,page)
        stats = {}
        times = ['source','send','commit','publish','received','inserted','ack']
        for a,b in list(zip(times,times[1:]))+[('source','ack')]:
            vals = sorted((x[b]-x[a])*1000 for x in entries)
            stats[a+'_'+b]=[vals[math.ceil(len(vals)*p)-1] for p in (.5,.95,1)]
        print(stats)
        with path.open('x') as out:
            json.dump(dict(**info,timing_ms=stats,events=entries),out,indent=2)


if __name__=='__main__':
    main()
