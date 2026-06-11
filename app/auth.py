"""
认证与会话管理:
  - 三种角色(student / teacher / admin)
  - bcrypt 密码 hash
  - login_required / role_required 装饰器
  - 把当前操作人写入 MySQL session 变量 @current_user(供触发器 trg_grade_audit 用)
"""
from functools import wraps
from flask import session, redirect, url_for, flash, request, g
import bcrypt

from .db import db_cursor, get_conn

# ---- 密码工具 ----------------------------------------------------------------

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode('utf-8'), bcrypt.gensalt(rounds=10)).decode('utf-8')


def check_password(plain: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode('utf-8'), hashed.encode('utf-8'))
    except (ValueError, TypeError):
        return False


# ---- 登录核心 ----------------------------------------------------------------

ROLE_TABLE = {
    'student': ('student', 'student_id'),
    'teacher': ('teacher', 'teacher_id'),
    'admin'  : ('admin',   'username'),
}


def authenticate(role: str, identity: str, password: str):
    """校验账号密码,返回用户字典或 None"""
    if role not in ROLE_TABLE:
        return None
    table, id_col = ROLE_TABLE[role]
    with db_cursor() as cur:
        cur.execute(f"SELECT * FROM {table} WHERE {id_col}=%s", (identity,))
        row = cur.fetchone()
    if not row:
        return None
    if not check_password(password, row.get('password_hash')):
        return None
    return row


def login_user(role: str, user: dict):
    """把用户写入 session"""
    session.clear()
    session['role']     = role
    session['user_id']  = str(user.get('student_id') or user.get('teacher_id') or user.get('username'))
    session['name']     = user.get('name', session['user_id'])


def logout_user():
    session.clear()


def current_user():
    if 'role' not in session:
        return None
    return {
        'role':    session['role'],
        'user_id': session['user_id'],
        'name':    session.get('name'),
    }


# ---- 装饰器 ------------------------------------------------------------------

def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if 'role' not in session:
            flash('请先登录', 'warning')
            return redirect(url_for('auth.login', next=request.path))
        g.user = current_user()
        return f(*a, **kw)
    return wrapper


def role_required(*roles):
    def deco(f):
        @wraps(f)
        @login_required
        def wrapper(*a, **kw):
            if session.get('role') not in roles:
                flash('权限不足', 'danger')
                return redirect(url_for('main.index'))
            return f(*a, **kw)
        return wrapper
    return deco
