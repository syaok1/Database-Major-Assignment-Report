"""
中期检查:学生上传检查表 PDF + 阶段成果截图(图片),教师评定等级
触发器 trg_midterm_warning_ins/upd 会在评定为"不通过"时自动写预警表
"""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session, abort, send_from_directory, current_app)
from ..auth import login_required, role_required
from ..db import db_cursor
from ..uploads import save_upload
import os

bp = Blueprint('midterm', __name__, url_prefix='/midterm')


# ---- 学生侧 ----------------------------------------------------------------

@bp.route('/my', methods=['GET'])
@role_required('student')
def my_check():
    sid = session['user_id']
    with db_cursor() as cur:
        cur.execute("SELECT * FROM midterm_check WHERE student_id=%s", (sid,))
        check = cur.fetchone()
        cur.execute("""
            SELECT s.advisor_id, t.name AS advisor_name
              FROM student s
              LEFT JOIN teacher t ON t.teacher_id = s.advisor_id
             WHERE s.student_id=%s
        """, (sid,))
        meta = cur.fetchone()
    return render_template('midterm_my.html', check=check, meta=meta)


@bp.route('/upload', methods=['POST'])
@role_required('student')
def upload():
    sid = session['user_id']

    with db_cursor() as cur:
        cur.execute("SELECT advisor_id FROM student WHERE student_id=%s", (sid,))
        row = cur.fetchone()
    if not row or not row['advisor_id']:
        flash('请先完成选题确认,匹配指导教师后才能提交中期检查', 'warning')
        return redirect(url_for('midterm.my_check'))

    form_file = request.files.get('form_file')
    if not form_file or not form_file.filename:
        flash('请选择中期检查表文件', 'warning')
        return redirect(url_for('midterm.my_check'))

    try:
        form_path = save_upload(form_file, 'midterm', 'midterm_form', sid, kinds=('doc',))
    except ValueError as e:
        flash(f'检查表上传失败:{e}', 'danger')
        return redirect(url_for('midterm.my_check'))

    # 截图可选
    shot_path = None
    shot_file = request.files.get('screenshot_file')
    if shot_file and shot_file.filename:
        try:
            shot_path = save_upload(shot_file, 'midterm', 'midterm_shot', sid, kinds=('image',))
        except ValueError as e:
            flash(f'截图上传失败(其它信息已保存):{e}', 'warning')

    with db_cursor() as cur:
        cur.execute("SELECT check_id FROM midterm_check WHERE student_id=%s", (sid,))
        existed = cur.fetchone()
        if existed:
            # 重提:清空之前评定,需教师重新评定
            cur.execute("""
                UPDATE midterm_check
                   SET form_path=%s, screenshot_path=COALESCE(%s, screenshot_path),
                       submit_time=NOW(), grade_level=NULL, comment_text=NULL
                 WHERE student_id=%s
            """, (form_path, shot_path, sid))
            msg = '中期检查材料已重新提交,等待评定'
        else:
            cur.execute("""
                INSERT INTO midterm_check
                  (student_id, form_path, screenshot_path, submit_time)
                VALUES (%s, %s, %s, NOW())
            """, (sid, form_path, shot_path))
            msg = '中期检查材料已提交,等待评定'

    flash(msg, 'success')
    return redirect(url_for('midterm.my_check'))


# ---- 教师侧 ----------------------------------------------------------------

@bp.route('/review')
@role_required('teacher')
def review_list():
    tid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT m.*, s.name, s.major, s.class_name
              FROM midterm_check m
              JOIN student s ON s.student_id = m.student_id
             WHERE s.advisor_id=%s
             ORDER BY
               CASE WHEN m.grade_level IS NULL THEN 0 ELSE 1 END,
               m.submit_time DESC
        """, (tid,))
        items = cur.fetchall()
    return render_template('midterm_review.html', items=items)


@bp.route('/review/<int:check_id>', methods=['POST'])
@role_required('teacher')
def do_review(check_id):
    tid = session['user_id']
    level   = request.form.get('grade_level')  # '优'/'良'/'中'/'差'/'不通过'
    comment = request.form.get('comment', '').strip()

    if level not in ('优', '良', '中', '差', '不通过'):
        flash('参数错误', 'danger')
        return redirect(url_for('midterm.review_list'))

    with db_cursor() as cur:
        cur.execute("""
            SELECT m.check_id
              FROM midterm_check m
              JOIN student s ON s.student_id = m.student_id
             WHERE m.check_id=%s AND s.advisor_id=%s
        """, (check_id, tid))
        if not cur.fetchone():
            flash('无权评定该中期检查', 'danger')
            return redirect(url_for('midterm.review_list'))

        # UPDATE 后,如果新等级是"不通过",触发器会自动入 warning_log
        cur.execute("""
            UPDATE midterm_check
               SET grade_level=%s, comment_text=%s
             WHERE check_id=%s
        """, (level, comment, check_id))

    if level == '不通过':
        flash('已评定为"不通过",系统已自动生成预警记录', 'warning')
    else:
        flash(f'已评定为"{level}"', 'success')
    return redirect(url_for('midterm.review_list'))


# ---- 文件下载 --------------------------------------------------------------

@bp.route('/file/<path:rel>')
@login_required
def download(rel):
    if not rel.startswith('uploads/midterm/'):
        abort(400)
    fname = os.path.basename(rel)
    target_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'midterm')
    return send_from_directory(target_dir, fname)
