"""SQLite persistence for extraction jobs and resumable URL queues."""
import sqlite3,json,datetime,os
from pathlib import Path
DB=Path(os.getenv('EXTRACTFLOW_DB_PATH', str(Path(__file__).with_name('extractflow.sqlite3'))))
DB.parent.mkdir(parents=True, exist_ok=True)

def connect():
    c=sqlite3.connect(DB, timeout=30)
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('''CREATE TABLE IF NOT EXISTS jobs (
      id INTEGER PRIMARY KEY, created TEXT, updated TEXT, mode TEXT, status TEXT,
      records TEXT, errors TEXT, queue TEXT, visited TEXT, settings TEXT)''')
    cols={r[1] for r in c.execute('PRAGMA table_info(jobs)')}
    for name,ddl in [('updated','TEXT'),('status',"TEXT DEFAULT 'completed'"),('queue',"TEXT DEFAULT '[]'"),('visited',"TEXT DEFAULT '[]'"),('settings',"TEXT DEFAULT '{}'" )]:
        if name not in cols: c.execute(f'ALTER TABLE jobs ADD COLUMN {name} {ddl}')
    return c

def save(mode,records,errors,status='completed',queue=None,visited=None,settings=None,job_id=None):
    now=datetime.datetime.now(datetime.timezone.utc).isoformat()
    values=(now,now,mode,status,json.dumps(records),json.dumps(errors),json.dumps(queue or []),json.dumps(visited or []),json.dumps(settings or {}))
    with connect() as c:
        if job_id:
            c.execute('UPDATE jobs SET updated=?,mode=?,status=?,records=?,errors=?,queue=?,visited=?,settings=? WHERE id=?',(now,*values[2:],job_id)); return job_id
        return c.execute('INSERT INTO jobs(created,updated,mode,status,records,errors,queue,visited,settings) VALUES(?,?,?,?,?,?,?,?,?)',values).lastrowid

def history():
    with connect() as c: return c.execute('SELECT id,created,mode,status FROM jobs ORDER BY id DESC').fetchall()

def load(id):
    with connect() as c: r=c.execute('SELECT records,errors,queue,visited,settings,status,mode FROM jobs WHERE id=?',(id,)).fetchone()
    if not r: return [],[],[],[],{},'missing',''
    return tuple(map(json.loads,r[:5]))+(r[5],r[6])

def update_status(id,status,records,errors,queue,visited,settings):
    return save('',records,errors,status,queue,visited,settings,id)
