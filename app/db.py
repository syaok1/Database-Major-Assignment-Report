"""
数据库连接 - 使用 PyMySQL(对 MariaDB 兼容性最好)
对外接口:
  - get_conn() / db_cursor() / call_proc()
"""
import pymysql
from pymysql.cursors import DictCursor
from contextlib import contextmanager
import threading
from .config import Config


# PyMySQL 没有官方连接池,这里做一个轻量线程安全的空闲队列。
# 课程设计够用;生产可换 dbutils.PooledDB。

_lock = threading.Lock()
_idle_conns = []
_POOL_SIZE = 8


def _make_conn():
    kwargs = dict(
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        charset='utf8mb4',
        autocommit=False,
        cursorclass=DictCursor,
    )
    if Config.DB_SOCKET:
        kwargs['unix_socket'] = Config.DB_SOCKET
    else:
        kwargs['host'] = Config.DB_HOST
        kwargs['port'] = Config.DB_PORT
    return pymysql.connect(**kwargs)


def init_pool(app=None):
    """预热连接池(可选)"""
    with _lock:
        for _ in range(min(2, _POOL_SIZE)):
            try:
                _idle_conns.append(_make_conn())
            except Exception:
                pass


def get_conn():
    with _lock:
        while _idle_conns:
            conn = _idle_conns.pop()
            try:
                conn.ping(reconnect=True)
                # 关键:扔掉这个连接上可能残留的旧事务 snapshot
                # (InnoDB REPEATABLE READ 下,长连接的 SELECT 会读到一致性快照)
                conn.commit()
                return conn
            except Exception:
                try: conn.close()
                except Exception: pass
    return _make_conn()


def put_conn(conn):
    with _lock:
        if len(_idle_conns) < _POOL_SIZE:
            _idle_conns.append(conn)
            return
    try: conn.close()
    except Exception: pass


@contextmanager
def db_cursor(dictionary=True, commit=True):
    """常用上下文管理器
    注意:进入时也会先 commit(),目的是丢掉连接上残留的旧 read snapshot,
    避免在 InnoDB REPEATABLE READ 隔离级别下读不到其他事务刚提交的数据。
    """
    conn = get_conn()
    try:
        conn.commit()  # 清掉旧 snapshot
    except Exception:
        pass
    cur = conn.cursor(DictCursor if dictionary else pymysql.cursors.Cursor)
    try:
        yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        put_conn(conn)


def call_proc(proc_name, args):
    """
    调用存储过程,返回 (out_tuple, result_sets)。
    args 中的 OUT 参数占位会在调用后填充。
    """
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.callproc(proc_name, args)

        # PyMySQL 把 OUT 参数存到会话变量 @_procname_0, @_procname_1 ...
        placeholders = ', '.join([f'@_{proc_name}_{i}' for i in range(len(args))])
        if placeholders:
            cur.execute(f'SELECT {placeholders}')
            out_row = cur.fetchone()
            out = tuple(out_row.values()) if out_row else tuple(args)
        else:
            out = tuple()

        # 收集 SP 内部 SELECT 结果(如果有)
        result_sets = []
        try:
            while cur.nextset():
                rs = cur.fetchall()
                if rs:
                    result_sets.append(rs)
        except Exception:
            pass

        conn.commit()
        return out, result_sets
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        put_conn(conn)
