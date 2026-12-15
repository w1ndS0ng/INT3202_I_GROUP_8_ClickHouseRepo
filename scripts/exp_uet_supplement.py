"""Supplementary ClickHouse experiments on Linux.

Run python scripts/exp_uet_supplement.py MODE NEW_OUTPUT.json once per mode.
Compare results with artifacts/addons/uet_<MODE>_20261214.json. All modes
start a private temporary server and refuse to overwrite prior measurements.
The reference run used ClickHouse 26.10.3.7 and eight logical CPUs on WSL2.

core: load, deletion, cache and spill controls. Requires DuckDB 2.0.1 and
    ~/mergetree-study-data/hits_<shard>.rowbinary from the 30-shard manifest.
columns: generated data with two sorting keys.
stream: replay check and one mixed read/write window per part format.
windows: 16 readers issuing requests continuously for 60 or 301 minute buckets.
paced: 16 readers refreshing every 250 ms for 60 buckets (64 queries/s).
Report the last two modes separately. Both insert 30 batches per 15 seconds.
"""
import concurrent.futures
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlencode
import uuid

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ("WatchID Int64, UserID Int64, CounterID Int32, EventDate Date, EventTime DateTime('UTC'), "
          "RegionID Int32, AdvEngineID Int16, IsRefresh Int16, ResolutionWidth Int16, "
          "ResolutionHeight Int16, DontCountHits Int16, ResponseEndTiming Int32")
DDL = (" SETTINGS index_granularity=8192,index_granularity_bytes=0,min_bytes_for_wide_part=0,"
       "min_rows_for_wide_part=0,write_final_mark=0,fsync_after_insert=1,auto_statistics_types=''")
clock = time.perf_counter
local = threading.local()


def query(sql, **settings):
    if not hasattr(local, 'conn'):
        local.conn = http.client.HTTPConnection('127.0.0.1', port, timeout=180)
    params = dict(max_threads=4, max_memory_usage=2000000000, use_query_cache=0,
                  use_query_condition_cache=0, enable_filesystem_cache=0, use_uncompressed_cache=0,
                  optimize_move_to_prewhere=0, wait_end_of_query=1, max_block_size=65536)
    params.update(settings)
    body = sql.encode()
    url = '/?' + urlencode(params)
    t = clock()
    local.conn.request('POST', url, body, headers={'X-ClickHouse-User':'default','X-ClickHouse-Key': password})
    resp = local.conn.getresponse()
    value = resp.read().decode().strip()
    elapsed = (clock() - t) * 1000
    if resp.status != 200:
        raise RuntimeError(value[:900])
    summary = json.loads(resp.getheader('X-ClickHouse-Summary', '{}'))
    return dict(value=value, ms=elapsed, rows=int(summary.get('read_rows', 0)),
                bytes=int(summary.get('read_bytes', 0)), ns=int(summary.get('elapsed_ns', 0)))


def run(sql, **settings):
    return query(sql, **settings)['value']


def setup(d):
    global port, password
    password = uuid.uuid4().hex
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    (d/'files').mkdir()
    (d/'users.xml').write_text(f"""<clickhouse><profiles><default/></profiles>
<users><default><password>{password}</password><networks><ip>127.0.0.1</ip></networks>
<profile>default</profile><quota>default</quota></default></users>
<quotas><default/></quotas></clickhouse>""")
    (d/'config.xml').write_text(f"""<clickhouse><listen_host>127.0.0.1</listen_host>
<http_port>{port}</http_port><path>{d}/data/</path><tmp_path>{d}/tmp/</tmp_path>
<user_files_path>{d}/files/</user_files_path><format_schema_path>{d}/schemas/</format_schema_path>
<access_control_path>{d}/access/</access_control_path><users_config>{d}/users.xml</users_config>
<default_profile>default</default_profile><default_database>default</default_database>
<max_server_memory_usage>4000000000</max_server_memory_usage><background_pool_size>16</background_pool_size>
<background_schedule_pool_size>16</background_schedule_pool_size><mark_cache_size>536870912</mark_cache_size>
<uncompressed_cache_size>0</uncompressed_cache_size><logger><level>error</level><log>{d}/server.log</log></logger>
<query_log><database>system</database><table>query_log</table><flush_interval_milliseconds>1000</flush_interval_milliseconds></query_log>
<part_log><database>system</database><table>part_log</table><flush_interval_milliseconds>1000</flush_interval_milliseconds></part_log></clickhouse>""")
    return subprocess.Popen(['clickhouse','server','--config-file',str(d/'config.xml')], cwd=d,
                            env=dict(os.environ, CLICKHOUSE_WATCHDOG_ENABLE='0', TZ='UTC'))


def source(d):
    files = json.loads((ROOT/'chapter-3/3.2.1/results/ver1_shared_manifest/hits30m.lock_ver1.json').read_text())['files']
    parquet = d/'files/hits.parquet'
    with parquet.open('wb') as out, subprocess.Popen(
        ['clickhouse','local','--structure',SCHEMA,'--input-format','RowBinary','--query',
         'SELECT * FROM table FORMAT Parquet','--max_threads','4'],cwd=d/'files',stdin=subprocess.PIPE,stdout=out
    ) as proc:
        with proc.stdin:
            for item in files:
                path = Path.home()/'mergetree-study-data'/f"hits_{item['shard']}.rowbinary"
                b = path.read_bytes()
                assert hashlib.sha256(b).hexdigest() == item['rowbinary_sha256']
                proc.stdin.write(b)
        assert proc.wait() == 0
    assert len(files) == 30
    with parquet.open('rb') as file:
        result['input'] = dict(shards=[x['shard'] for x in files], bytes=parquet.stat().st_size,
                               sha256=hashlib.file_digest(file,'sha256').hexdigest())
    print('verified and converted',result['input'])
    return parquet


def build(d, parquet):
    import duckdb
    result['duckdb'] = duckdb.__version__
    result['build'] = []
    for i, order in enumerate([['CH0','DUCK1','CH1','DUCK0'],['DUCK0','CH1','DUCK1','CH0'],
                               ['DUCK1','CH0','DUCK0','CH1']]):
        for name in order:
            t = f'{name}_{i}'
            key = '(CounterID,EventDate)' if name.endswith('1') else 'tuple()'
            check = f'SELECT count(*),sum(ResolutionWidth),sum(CounterID) FROM {t}'
            entry = dict(round=i+1, name=name)
            if name.startswith('CH'):
                run(f'CREATE TABLE {t} ({SCHEMA}) ENGINE=MergeTree ORDER BY {key}'+DDL)
                entry['ms'] = query(f"INSERT INTO {t} SELECT * FROM file('hits.parquet', Parquet)",
                                    max_insert_threads=4)['ms']
                entry['optimize_ms'] = query(f'OPTIMIZE TABLE {t} FINAL')['ms']
                entry['check'] = list(map(int,run(check).split()))
                if t != 'CH1_2':
                    run(f'DROP TABLE {t} SYNC')
            else:
                db = d/(t+'.db')
                with duckdb.connect(str(db), config={'threads':4,'memory_limit':'2GB'}) as con:
                    sort = ' ORDER BY CounterID,EventDate' if name.endswith('1') else ''
                    start = clock()
                    con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_parquet('{parquet}')"+sort)
                    entry['ms'] = (clock()-start)*1000
                    start = clock()
                    con.execute('CHECKPOINT')
                    entry['checkpoint_ms'] = (clock()-start)*1000
                    entry['check'] = list(con.execute(check).fetchone())
                db.unlink()
            result['build'].append(entry)
            print(entry)
            assert entry['check'][0] == 30000000 and entry['check'] == result['build'][0]['check']
            save()


def save():
    output.write_text(json.dumps(result,indent=2)+'\n')


def main():
    global output, result
    mode, filename = sys.argv[1:]
    output = Path(filename)
    output.touch(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='uet-ch-') as home:
        d = Path(home)
        p = setup(d)
        try:
            for _ in range(150):
                if p.poll() is not None:
                    raise RuntimeError((d/'server.log').read_text()[-1300:])
                try:
                    version = run('SELECT version(),timezone()')
                    break
                except OSError:
                    local.conn.close()
                    time.sleep(.1)
            else:
                raise TimeoutError('startup')
            result = dict(mode=mode, version=version, platform=platform.platform(), cpus=os.cpu_count(),
                          start=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
            print(result)
            if mode == 'core':
                build(d, source(d))
                controls(d, 'CH1_2')
            elif mode in ('windows','paced'):
                windows(p.pid,mode=='paced')
            elif mode == 'columns':
                columns()
            elif mode == 'stream':
                streaming()
            else:
                raise ValueError(mode)
            result['complete'] = True
            save()
        finally:
            if p.poll() is None:
                p.terminate()
            p.wait(timeout=90)


def controls(d, table):
    result['parts'] = run(f"SELECT name,rows,marks,part_type FROM system.parts WHERE active AND table='{table}'")
    print(result['parts'])
    files = [f for f in Path(run(f"SELECT path FROM system.parts WHERE active AND table='{table}'")).glob('*.bin')]
    assert files and all(f.is_relative_to(d) for f in files)
    result['cache'] = {}
    for name, condition in [('w1','CounterID=3258'),('w2',"EventDate>='2013-07-15' AND EventDate<'2013-07-23'")]:
        sql = f'SELECT count(),sum(ResolutionWidth) FROM {table} WHERE {condition}'
        pairs = result['cache'][name] = []
        for _ in range(5):
            for file in files:
                with file.open('rb') as f:
                    os.fsync(f.fileno())
                    os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
            a,b = query(sql),query(sql)
            assert a['value']==b['value'] and a['rows']==b['rows']
            pairs.append([a,b])
        print(name,pairs[0])
        save()
    result['deletes'] = []
    for i in range(3):
        for typ in (['mutation','light'] if i%2==0 else ['light','mutation']):
            t = f'{typ}_{i}'
            run(f'CREATE TABLE {t} AS {table}')
            run(f'ALTER TABLE {t} ATTACH PARTITION tuple() FROM {table}')
            assert run(f'SELECT count() FROM {t} WHERE RegionID=106539')=='200'
            statement = (f'ALTER TABLE {t} DELETE' if typ=='mutation' else f'DELETE FROM {t}')
            delete = query(statement+' WHERE RegionID=106539',mutations_sync=2,lightweight_deletes_sync=2)
            check = run(f'SELECT count(),countIf(RegionID=106539) FROM {t}')
            assert check.split()==['29999800','0']
            reads = [query(f'SELECT count(),sum(ResolutionWidth) FROM {t} WHERE RegionID=229') for _ in range(5)]
            parts = run(f"SELECT sum(rows),sum(bytes_on_disk) FROM system.parts WHERE active AND table='{t}'")
            result['deletes'].append(dict(round=i+1,mode=typ,delete=delete,reads=reads,check=check,part=parts))
            print(t,delete['ms'],reads[0],parts)
            save()
            run(f'DROP TABLE {t} SYNC')
    run('CREATE TABLE sample AS '+table)
    run("INSERT INTO sample SELECT * FROM file('hits.parquet',Parquet) LIMIT 10000000",max_threads=1)
    run('OPTIMIZE TABLE sample FINAL')
    assert run('SELECT count() FROM sample')=='10000000'
    result['spill'] = []
    cases = [(80,0),(80,60),(350,0),(350,60)]
    for i in range(3):
        for cap, threshold in cases[i:]+cases[:i]:
            qid = uuid.uuid4().hex
            rec = dict(round=i+1, cap=cap, threshold=threshold)
            try:
                rec['execution']=query('SELECT WatchID, any(UserID) AS u, count() AS c FROM sample GROUP BY WatchID FORMAT Null',
                    query_id=qid, max_memory_usage=cap*1000000, max_bytes_before_external_group_by=threshold*1000000,
                    max_bytes_ratio_before_external_group_by=0)
            except RuntimeError as exc:
                if 'MEMORY_LIMIT_EXCEEDED' not in str(exc) and 'Code: 241' not in str(exc):
                    raise
                rec['error']=str(exc)[:170]
            run('SYSTEM FLUSH LOGS')
            rec['log']=json.loads(run(f"""SELECT type,exception_code,read_rows,memory_usage,query_duration_ms,
                ProfileEvents['ExternalAggregationWritePart'] AS spills, ProfileEvents['ExternalAggregationCompressedBytes'] AS compressed
                FROM system.query_log WHERE query_id='{qid}' AND type!='QueryStart' FORMAT JSONEachRow"""))
            result['spill'].append(rec)
            print(cap,threshold,rec['log'])
            save()


def streaming():
    run('''CREATE TABLE payments (day Date,page UInt32,id UInt64,ver UInt32,amount Decimal(18,2))
        ENGINE=ReplacingMergeTree(ver) ORDER BY (day,page,id)''')
    run('CREATE TABLE totals (amount Decimal(38,2)) ENGINE=MergeTree ORDER BY tuple()')
    run('CREATE MATERIALIZED VIEW cash TO totals AS SELECT sum(amount) AS amount FROM payments')
    result['replay'] = []
    for payload in ["('2026-11-26',42,1,1,100),('2026-11-26',42,2,1,60),('2026-11-26',42,3,1,-20)",
                    "('2026-11-26',42,1,2,100)", "('2026-11-26',43,1,3,100)"]:
        run('INSERT INTO payments VALUES '+payload)
        result['replay'].append([run('SELECT sum(amount) FROM totals'),
                                 run('SELECT sum(amount) FROM payments FINAL'),
                                 run('SELECT sum(v) FROM (SELECT argMax(amount,ver) v FROM payments GROUP BY id)')])
    print(result['replay'])
    save()
    for name, limit in [('compact',10485760),('wide',0)]:
        stream_case(name,limit)


def usage(pid):
    if not pid:
        return []
    ticks = os.sysconf('SC_CLK_TCK')
    cpu = list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    ch = Path(f'/proc/{pid}/stat').read_text().split()
    return [(int(ch[13])+int(ch[14]))/ticks,time.process_time(),
            (sum(cpu)-cpu[3]-cpu[4])/ticks,sum(cpu)/ticks]


def windows(pid,paced):
    result['allowed_cpus'] = sorted(os.sched_getaffinity(0))
    cases = [('compact',10485760,301),('wide',0,60),('wide',0,301),('compact',10485760,60)]
    for i,order in enumerate([cases,cases[::-1],cases[2:]+cases[:2]]):
        for fmt,limit,minutes in order:
            if paced and minutes!=60:
                continue
            name = f'{fmt}_{minutes}_{i}'
            stream_case(name,limit,minutes,pid,paced)
            for table in ['mv_', 'src_', 'agg_']:
                run('DROP TABLE '+table+name+' SYNC')


def stream_case(name,limit,minutes=301,pid=None,paced=False):
    run(f"""CREATE TABLE src_{name} (ts DateTime, uid UInt64, page UInt32,
        kind Enum8('view'=1,'checkout'=2,'refund'=3), amount Decimal(18,2)) ENGINE=Null""")
    run(f"""CREATE TABLE agg_{name} (minute DateTime CODEC(DoubleDelta,ZSTD(1)),
        page UInt32 CODEC(T64,ZSTD(1)), views SimpleAggregateFunction(sum,UInt64),
        orders SimpleAggregateFunction(sum,Int64), revenue SimpleAggregateFunction(sum,Decimal(38,2)),
        users AggregateFunction(uniqHLL12,UInt64))
        ENGINE=AggregatingMergeTree PARTITION BY toYYYYMM(minute) ORDER BY (page,minute)
        SETTINGS index_granularity=256,min_bytes_for_wide_part={limit},min_rows_for_wide_part=0""")
    run(f"""CREATE MATERIALIZED VIEW mv_{name} TO agg_{name} AS SELECT toStartOfMinute(ts) minute,page,
        countIf(kind='view') views,sumIf(toInt64(1),kind='checkout')-sumIf(toInt64(1),kind='refund') orders,
        sum(amount) revenue,uniqHLL12State(uid) users FROM src_{name} GROUP BY minute,page""")
    for h in range(5):
        run(f"""INSERT INTO src_{name} SELECT toDateTime('2026-11-26 05:00:00')+{h*3600}+(number%60)*60,
            (number%250000)+{h*1000000}+1,cityHash64(number,9)%1000+1,'view',toDecimal64(0,2)
            FROM numbers(3000000) SETTINGS min_insert_block_size_rows=3000000""")
    run(f'OPTIMIZE TABLE agg_{name} FINAL')
    sql = f"""SELECT toUInt32(minute),sum(views),sum(orders),sum(revenue),uniqHLL12Merge(users)
        FROM agg_{name} WHERE page=42 GROUP BY minute ORDER BY minute DESC"""
    if minutes == 60:
        sql = sql.replace("WHERE page=42", "WHERE page=42 AND minute>=toDateTime('2026-11-26 09:01:00') AND minute<toDateTime('2026-11-26 10:01:00')")
    start_minute = int(run("SELECT toUInt32(toDateTime('2026-11-26 10:00:00'))"))
    barrier = threading.Barrier(17)
    ready = threading.Event()

    def reader():
        run(sql,max_threads=2)
        barrier.wait(timeout=30)
        ready.wait(timeout=10)
        time.sleep(max(0, start-clock()))
        samples = []
        tick = 0
        while clock() < start+15:
            if paced:
                if tick == 60:
                    break
                time.sleep(max(0,start+.125+.25*tick-clock()))
                tick += 1
            t = clock()
            response = query(sql,max_threads=2)
            answer = response['value']
            end = clock()
            if end <= start+15:
                first = answer.split('\n',1)[0].split('\t')
                seen = int(first[1])//5 if int(first[0])==start_minute else 0
                samples.append((end-start,(end-t)*1000,seen,response["ns"]/1e6,response["rows"],len(answer.splitlines())))
        return samples

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        tasks = [pool.submit(reader) for _ in range(16)]
        barrier.wait(timeout=30)
        before = usage(pid)
        start = clock()+.5
        ready.set()
        batches = []
        for i in range(30):
            due = start+i*.5
            statement = f"""INSERT INTO src_{name} SELECT toDateTime('2026-11-26 10:00:00'),
                number+{i*5000+5000001},number%1000+1,'view',toDecimal64(0,2) FROM numbers(5000)"""
            time.sleep(max(0,due-clock()))
            sent = clock()
            run(statement)
            batches.append(dict(due=i*.5, sent=sent-start, write_ms=(clock()-sent)*1000))
        samples = sorted(row for task in tasks for row in task.result())
    after = usage(pid)
    for i,b in enumerate(batches):
        b['seen'] = next(t for t,ms,n,*_ in samples if n>=i+1)
        b['delay_ms'] = (b['seen']-b['due']+.5)*1000
    assert run(f"SELECT sum(views) FROM agg_{name} WHERE minute=toDateTime('2026-11-26 10:00:00')")=='150000'
    run('SYSTEM FLUSH LOGS')
    parts = run(f"""SELECT part_type,count() FROM system.part_log
        WHERE table='agg_{name}' AND event_type='NewPart' AND rows=1000 GROUP BY part_type""")
    def p95(values):
        return sorted(values)[math.ceil(len(values)*.95)-1]
    rec = dict(n=len(samples), seconds=15, qps=len(samples)/15, p95_ms=p95([s[1] for s in samples]),
               p95_write_ms=p95([b['write_ms'] for b in batches]),batch_parts=parts,
               p95_delay_ms=p95([b['delay_ms'] for b in batches]),max_delay_ms=max(b['delay_ms'] for b in batches))
    if pid:
        cpu = [round(b-a,3) for a,b in zip(before,after)]
        rec.update(minutes=minutes, seconds_cpu_ch=cpu[0], seconds_cpu_client=cpu[1],
                   seconds_cpu_host_busy=cpu[2], seconds_cpu_total=cpu[3],
                   p95_server_ms=p95([s[3] for s in samples]), median_rows=sorted(x[4] for x in samples)[len(samples)//2],
                   groups=sorted({x[5] for x in samples if x[2]}))
        if paced:
            assert len(samples)==16*60
        assert rec['groups']==[minutes] and parts.lower()==name.split('_')[0]+'\t30'
    print(name,rec)
    result[name] = dict(**rec,batches=batches,reads=[[round(t,7),round(ms,7),n] for t,ms,n,*_ in samples])
    save()


def columns():
    """Prepare one set of states, then vary just the sorting key."""
    run("""CREATE TABLE seed ENGINE=MergeTree ORDER BY tuple() AS
        SELECT toDateTime('2026-11-26 10:00:00') + intDiv(number,600000)*60 AS minute,
        toUInt32(cityHash64(number,9)%1000+1) AS page,count() AS views,
        sum(toInt64(number%101=0)) AS orders,sum(toDecimal64(if(number%101=0,100,0),2)) AS revenue,
        uniqHLL12State(toUInt64(cityHash64(number,11)%200000)) AS users
        FROM numbers(36000000) GROUP BY minute,page""")
    for t,key in [('by_page','page,minute'),('by_minute','minute,page')]:
        run(f"""CREATE TABLE {t} (minute DateTime CODEC(DoubleDelta,ZSTD(1)),page UInt32 CODEC(T64,ZSTD(1)),
            views SimpleAggregateFunction(sum,UInt64),orders SimpleAggregateFunction(sum,Int64),
            revenue SimpleAggregateFunction(sum,Decimal(38,2)),users AggregateFunction(uniqHLL12,UInt64))
            ENGINE=AggregatingMergeTree ORDER BY ({key})
            SETTINGS index_granularity=8192,min_bytes_for_wide_part=0,min_rows_for_wide_part=0""")
        run(f'INSERT INTO {t} SELECT * FROM seed',max_threads=1)
        run(f'OPTIMIZE TABLE {t} FINAL')
        totals = run(f'SELECT count(),sum(views),sum(orders),sum(revenue),uniqHLL12Merge(users) FROM {t}')
        assert totals.split()[:2]==['60000','36000000']
        data = run(f"""SELECT column,column_data_compressed_bytes,column_data_uncompressed_bytes
            FROM system.parts_columns WHERE table='{t}' AND active ORDER BY column""")
        result[t] = dict(totals=totals,columns={k:[int(a),int(b)] for k,a,b in
                           [line.split() for line in data.splitlines()]})
        print(t,result[t])
        save()
    assert result['by_page']['totals']==result['by_minute']['totals']

if __name__ == "__main__":
    main()
