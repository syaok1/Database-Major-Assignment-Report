"""
认证路由
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from ..auth import authenticate, login_user, logout_user

bp = Blueprint('auth', __name__, url_prefix='/auth')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        role     = request.form.get('role')
        identity = request.form.get('identity', '').strip()
        password = request.form.get('password', '')
        if not (role and identity and password):
            flash('请填写完整登录信息', 'warning')
            return render_template('login.html')
        user = authenticate(role, identity, password)
        if not user:
            flash('账号或密码错误', 'danger')
            return render_template('login.html', role=role, identity=identity)
        login_user(role, user)
        flash(f'欢迎,{user.get("name", identity)}', 'success')
        nxt = request.args.get('next') or request.form.get('next')
        return redirect(nxt or url_for('main.index'))
    return render_template('login.html')


@bp.route('/logout')
def logout():
    logout_user()
    flash('已注销', 'info')
    return redirect(url_for('auth.login'))
