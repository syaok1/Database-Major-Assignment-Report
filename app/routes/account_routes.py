"""
账户与头像上传

学生 / 教师:
  - /account/profile  查看 + 修改基本信息
  - /account/avatar   上传头像
"""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session, send_from_directory, current_app, abort)
from ..auth import login_required, role_required, check_password, hash_password
from ..db import db_cursor
from ..uploads import save_upload
import os

bp = Blueprint('account', __name__, url_prefix='/account')


def _table_and_key():
    role = session.get('role')
    if role == 'student': return 'student', 'student_id'
    if role == 'teacher': return 'teacher', 'teacher_id'
    return None, None


@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    role = session.get('role')
    if role not in ('student', 'teacher'):
        flash('管理员暂无个人资料页', 'info')
        return redirect(url_for('main.index'))

    table, key = _table_and_key()
    uid = session['user_id']

    if request.method == 'POST':
        # 仅允许修改电话/邮箱/研究方向(教师)
        with db_cursor() as cur:
            if role == 'student':
                phone = (request.form.get('phone') or '').strip()
                email = (request.form.get('email') or '').strip()
                cur.execute(f"UPDATE student SET phone=%s, email=%s WHERE student_id=%s",
                            (phone, email, uid))
            else:
                email = (request.form.get('email') or '').strip()
                research_area = (request.form.get('research_area') or '').strip()
                cur.execute(f"UPDATE teacher SET email=%s, research_area=%s WHERE teacher_id=%s",
                            (email, research_area, uid))
        flash('个人资料已更新', 'success')
        return redirect(url_for('account.profile'))

    with db_cursor() as cur:
        cur.execute(f"SELECT * FROM {table} WHERE {key}=%s", (uid,))
        me = cur.fetchone()
    return render_template('account_profile.html', me=me, role=role)


@bp.route('/avatar', methods=['POST'])
@login_required
def upload_avatar():
    role = session.get('role')
    if role not in ('student', 'teacher'):
        flash('当前角色不支持头像', 'warning')
        return redirect(url_for('account.profile'))

    table, key = _table_and_key()
    uid = session['user_id']
    f = request.files.get('avatar')

    try:
        rel = save_upload(f, 'avatar', 'avatar', uid, kinds=('image',))
    except ValueError as e:
        flash(f'头像上传失败:{e}', 'danger')
        return redirect(url_for('account.profile'))

    with db_cursor() as cur:
        cur.execute(f"UPDATE {table} SET avatar_path=%s WHERE {key}=%s", (rel, uid))
    flash('头像已更新', 'success')
    return redirect(url_for('account.profile'))


@bp.route('/password', methods=['POST'])
@login_required
def change_password():
    role = session.get('role')
    table, key = _table_and_key()
    if not table:
        flash('当前角色不支持修改密码', 'warning')
        return redirect(url_for('account.profile'))
    uid = session['user_id']

    old = request.form.get('old_password', '')
    new = request.form.get('new_password', '')
    if len(new) < 6:
        flash('新密码至少 6 位', 'warning')
        return redirect(url_for('account.profile'))

    with db_cursor() as cur:
        cur.execute(f"SELECT password_hash FROM {table} WHERE {key}=%s", (uid,))
        row = cur.fetchone()
        if not row or not check_password(old, row['password_hash']):
            flash('原密码错误', 'danger')
            return redirect(url_for('account.profile'))
        cur.execute(f"UPDATE {table} SET password_hash=%s WHERE {key}=%s",
                    (hash_password(new), uid))
    flash('密码已更新', 'success')
    return redirect(url_for('account.profile'))


@bp.route('/avatar/<path:rel>')
@login_required
def avatar_file(rel):
    if not rel.startswith('uploads/avatar/'):
        abort(400)
    fname = os.path.basename(rel)
    return send_from_directory(
        os.path.join(current_app.config['UPLOAD_FOLDER'], 'avatar'),
        fname)
