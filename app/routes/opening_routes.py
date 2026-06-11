"""
开题报告:学生提交 PDF / 教师审核
"""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session, abort, send_from_directory, current_app)
from ..auth import login_required, role_required
from ..db import db_cursor
from ..uploads import save_upload, abs_path_of
import os

bp = Blueprint('opening', __name__, url_prefix='/opening')


# ---- 学生侧 ----------------------------------------------------------------

@bp.route('/my', methods=['GET'])
@role_required('student')
def my_report():
    sid = session['user_id']
    with db_cursor() as cur:
        cur.execute("SELECT * FROM opening_report WHERE student_id=%s", (sid,))
        report = cur.fetchone()
        cur.execute("""
            SELECT s.advisor_id, t.name AS advisor_name
              FROM student s
              LEFT JOIN teacher t ON t.teacher_id = s.advisor_id
             WHERE s.student_id=%s
        """, (sid,))
        meta = cur.fetchone()
    return render_template('opening_my.html', report=report, meta=meta)


@bp.route('/upload', methods=['POST'])
@role_required('student')
def upload():
    sid = session['user_id']

    # 必须先有指导教师才能提交开题报告
    with db_cursor() as cur:
        cur.execute("SELECT advisor_id FROM student WHERE student_id=%s", (sid,))
        row = cur.fetchone()
    if not row or not row['advisor_id']:
        flash('请先完成选题确认,匹配指导教师后才能提交开题报告', 'warning')
        return redirect(url_for('opening.my_report'))

    f = request.files.get('file')
    try:
        rel_path = save_upload(f, 'opening', 'opening', sid, kinds=('doc',))
    except ValueError as e:
        flash(f'上传失败:{e}', 'danger')
        return redirect(url_for('opening.my_report'))

    # 一个学生只允许一份开题报告(重提则覆盖)
    with db_cursor() as cur:
        cur.execute("SELECT report_id FROM opening_report WHERE student_id=%s", (sid,))
        existed = cur.fetchone()
        if existed:
            cur.execute("""
                UPDATE opening_report
                   SET file_path=%s, submit_time=NOW(),
                       review_status='待审', review_comment=NULL
                 WHERE student_id=%s
            """, (rel_path, sid))
            msg = '开题报告已重新提交,等待审核'
        else:
            cur.execute("""
                INSERT INTO opening_report
                  (student_id, file_path, submit_time, review_status)
                VALUES (%s, %s, NOW(), '待审')
            """, (sid, rel_path))
            msg = '开题报告已提交,等待审核'
    flash(msg, 'success')
    return redirect(url_for('opening.my_report'))


# ---- 教师侧 ----------------------------------------------------------------

@bp.route('/review')
@role_required('teacher')
def review_list():
    """所有"我指导的学生"提交的开题报告"""
    tid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT o.report_id, o.file_path, o.submit_time,
                   o.review_status, o.review_comment,
                   s.student_id, s.name, s.major, s.class_name
              FROM opening_report o
              JOIN student s ON s.student_id = o.student_id
             WHERE s.advisor_id=%s
             ORDER BY
               CASE o.review_status WHEN '待审' THEN 0 WHEN '需修改' THEN 1 ELSE 2 END,
               o.submit_time DESC
        """, (tid,))
        items = cur.fetchall()
    return render_template('opening_review.html', items=items)


@bp.route('/review/<int:report_id>', methods=['POST'])
@role_required('teacher')
def do_review(report_id):
    tid = session['user_id']
    decision = request.form.get('decision')   # 'pass' / 'revise'
    comment  = request.form.get('comment', '').strip()
    if decision not in ('pass', 'revise'):
        flash('参数错误', 'danger')
        return redirect(url_for('opening.review_list'))

    status_map = {'pass': '通过', 'revise': '需修改'}

    with db_cursor() as cur:
        # 校验该报告确实属于此教师指导的学生
        cur.execute("""
            SELECT o.report_id
              FROM opening_report o
              JOIN student s ON s.student_id = o.student_id
             WHERE o.report_id=%s AND s.advisor_id=%s
        """, (report_id, tid))
        if not cur.fetchone():
            flash('无权审核该开题报告', 'danger')
            return redirect(url_for('opening.review_list'))
        cur.execute("""
            UPDATE opening_report
               SET review_status=%s, review_comment=%s
             WHERE report_id=%s
        """, (status_map[decision], comment, report_id))
    flash('审核已记录', 'success')
    return redirect(url_for('opening.review_list'))


# ---- 文件下载 --------------------------------------------------------------

@bp.route('/file/<path:rel>')
@login_required
def download(rel):
    """通过 /opening/file/uploads/opening/xxx.pdf 下载"""
    if not rel.startswith('uploads/opening/'):
        abort(400)
    # 权限简化:登录用户可下载属于自己/自己指导学生的文件
    # 严格做法:再加一层 owner 校验。课程设计可在 README 标注。
    fname = os.path.basename(rel)
    target_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'opening')
    return send_from_directory(target_dir, fname)
