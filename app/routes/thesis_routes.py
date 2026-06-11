"""
论文 + 评阅模块

- 学生:上传论文 PDF + 答辩 PPT + 查重报告 PDF(及查重率)
- 管理员:为论文分配评阅教师(M:N,可分配多位)
- 评阅教师:录入评阅成绩与意见
"""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session, abort, send_from_directory, current_app)
from ..auth import login_required, role_required
from ..db import db_cursor
from ..uploads import save_upload
import os

bp = Blueprint('thesis', __name__, url_prefix='/thesis')


# ============================================================
# 学生侧
# ============================================================

@bp.route('/my', methods=['GET'])
@role_required('student')
def my_thesis():
    sid = session['user_id']
    with db_cursor() as cur:
        cur.execute("SELECT * FROM thesis WHERE student_id=%s", (sid,))
        thesis = cur.fetchone()
        cur.execute("""
            SELECT s.advisor_id, t.name AS advisor_name
              FROM student s
              LEFT JOIN teacher t ON t.teacher_id = s.advisor_id
             WHERE s.student_id=%s
        """, (sid,))
        meta = cur.fetchone()
        # 中期是否通过(没通过中期不让交论文)
        cur.execute("SELECT grade_level FROM midterm_check WHERE student_id=%s", (sid,))
        midterm = cur.fetchone()

        # 评阅情况(让学生能看到自己被几位老师评阅了)
        reviews = []
        if thesis:
            cur.execute("""
                SELECT r.review_score, r.review_time,
                       te.name AS reviewer_name, te.title AS reviewer_title
                  FROM review r
                  JOIN teacher te ON te.teacher_id = r.reviewer_id
                 WHERE r.thesis_id=%s
                 ORDER BY r.review_id
            """, (thesis['thesis_id'],))
            reviews = cur.fetchall()

    return render_template('thesis_my.html',
                           thesis=thesis, meta=meta, midterm=midterm,
                           reviews=reviews)


@bp.route('/upload', methods=['POST'])
@role_required('student')
def upload():
    sid = session['user_id']

    with db_cursor() as cur:
        cur.execute("SELECT advisor_id FROM student WHERE student_id=%s", (sid,))
        row = cur.fetchone()
        if not row or not row['advisor_id']:
            flash('请先完成选题确认', 'warning')
            return redirect(url_for('thesis.my_thesis'))

        # 中期未通过不让交论文(业务规则,提示更明确)
        cur.execute("SELECT grade_level FROM midterm_check WHERE student_id=%s", (sid,))
        mid = cur.fetchone()
        if not mid or mid['grade_level'] is None:
            flash('请先完成中期检查并由指导教师评定', 'warning')
            return redirect(url_for('thesis.my_thesis'))
        if mid['grade_level'] == '不通过':
            flash('中期检查未通过,请先重新提交中期材料并获得通过', 'danger')
            return redirect(url_for('thesis.my_thesis'))

    paper_file = request.files.get('paper_file')
    if not paper_file or not paper_file.filename:
        flash('论文 PDF 必填', 'warning')
        return redirect(url_for('thesis.my_thesis'))

    try:
        paper_path = save_upload(paper_file, 'thesis', 'paper', sid, kinds=('doc',))
    except ValueError as e:
        flash(f'论文上传失败:{e}', 'danger')
        return redirect(url_for('thesis.my_thesis'))

    ppt_path = None
    ppt_file = request.files.get('ppt_file')
    if ppt_file and ppt_file.filename:
        try:
            ppt_path = save_upload(ppt_file, 'thesis', 'ppt', sid, kinds=('doc',))
        except ValueError as e:
            flash(f'答辩 PPT 上传失败:{e}', 'warning')

    plag_path = None
    plag_file = request.files.get('plag_file')
    if plag_file and plag_file.filename:
        try:
            plag_path = save_upload(plag_file, 'plag', 'plag', sid, kinds=('doc',))
        except ValueError as e:
            flash(f'查重报告上传失败:{e}', 'warning')

    # 查重率(数字)
    plag_rate_raw = (request.form.get('plagiarism_rate') or '').strip()
    plag_rate = None
    if plag_rate_raw:
        try:
            v = float(plag_rate_raw)
            if 0 <= v <= 100:
                plag_rate = v
            else:
                flash('查重率应在 0-100 范围内', 'warning')
                return redirect(url_for('thesis.my_thesis'))
        except ValueError:
            flash('查重率格式错误', 'warning')
            return redirect(url_for('thesis.my_thesis'))

    with db_cursor() as cur:
        cur.execute("SELECT thesis_id FROM thesis WHERE student_id=%s", (sid,))
        existed = cur.fetchone()
        if existed:
            cur.execute("""
                UPDATE thesis
                   SET paper_pdf_path=%s,
                       defense_ppt_path=COALESCE(%s, defense_ppt_path),
                       plagiarism_report_path=COALESCE(%s, plagiarism_report_path),
                       plagiarism_rate=COALESCE(%s, plagiarism_rate),
                       submit_time=NOW()
                 WHERE student_id=%s
            """, (paper_path, ppt_path, plag_path, plag_rate, sid))
            msg = '论文已重新提交'
        else:
            cur.execute("""
                INSERT INTO thesis
                  (student_id, paper_pdf_path, defense_ppt_path,
                   plagiarism_report_path, plagiarism_rate, submit_time)
                VALUES (%s, %s, %s, %s, %s, NOW())
            """, (sid, paper_path, ppt_path, plag_path, plag_rate))
            msg = '论文已提交,等待评阅'

    flash(msg, 'success')
    return redirect(url_for('thesis.my_thesis'))


# ============================================================
# 管理员侧:分配评阅人
# ============================================================

@bp.route('/admin/list')
@role_required('admin')
def admin_list():
    """所有已提交论文,显示当前评阅分配情况"""
    with db_cursor() as cur:
        cur.execute("""
            SELECT t.thesis_id, t.submit_time, t.plagiarism_rate,
                   s.student_id, s.name AS student_name, s.major,
                   adv.teacher_id AS advisor_id, adv.name AS advisor_name,
                   (SELECT COUNT(*) FROM review WHERE thesis_id=t.thesis_id) AS reviewer_count,
                   (SELECT COUNT(*) FROM review
                     WHERE thesis_id=t.thesis_id AND review_score IS NOT NULL) AS scored_count
              FROM thesis t
              JOIN student s ON s.student_id = t.student_id
              LEFT JOIN teacher adv ON adv.teacher_id = s.advisor_id
             ORDER BY t.submit_time DESC
        """)
        items = cur.fetchall()
    return render_template('thesis_admin_list.html', items=items)


@bp.route('/admin/<int:thesis_id>/assign', methods=['GET','POST'])
@role_required('admin')
def admin_assign(thesis_id):
    with db_cursor() as cur:
        # 论文基本信息
        cur.execute("""
            SELECT t.thesis_id, t.paper_pdf_path, t.plagiarism_rate,
                   s.student_id, s.name AS student_name, s.major,
                   s.advisor_id, adv.name AS advisor_name
              FROM thesis t
              JOIN student s ON s.student_id = t.student_id
              LEFT JOIN teacher adv ON adv.teacher_id = s.advisor_id
             WHERE t.thesis_id=%s
        """, (thesis_id,))
        thesis = cur.fetchone()
        if not thesis:
            abort(404)

        if request.method == 'POST':
            # 接收多选教师工号
            reviewer_ids = request.form.getlist('reviewer_ids')
            # 不允许把指导老师当评阅人
            reviewer_ids = [r for r in reviewer_ids if r and r != thesis['advisor_id']]
            if not reviewer_ids:
                flash('请至少选择一位评阅教师(且不能是指导教师)', 'warning')
                return redirect(url_for('thesis.admin_assign', thesis_id=thesis_id))

            # 清除该论文之前未评分的评阅(已评的保留)
            cur.execute("""
                DELETE FROM review
                 WHERE thesis_id=%s AND review_score IS NULL
            """, (thesis_id,))

            inserted = 0
            for rid in reviewer_ids:
                # 跳过已存在的
                cur.execute("""
                    SELECT review_id FROM review
                     WHERE thesis_id=%s AND reviewer_id=%s
                """, (thesis_id, rid))
                if cur.fetchone():
                    continue
                cur.execute("""
                    INSERT INTO review(thesis_id, reviewer_id)
                    VALUES (%s, %s)
                """, (thesis_id, rid))
                inserted += 1

            flash(f'已分配 {inserted} 位评阅教师', 'success')
            return redirect(url_for('thesis.admin_list'))

        # GET:列候选教师 + 当前已分配
        cur.execute("""
            SELECT teacher_id, name, department, title
              FROM teacher
             WHERE teacher_id <> %s
             ORDER BY department, teacher_id
        """, (thesis['advisor_id'] or '',))
        candidates = cur.fetchall()

        cur.execute("""
            SELECT r.reviewer_id, t.name, r.review_score
              FROM review r
              JOIN teacher t ON t.teacher_id = r.reviewer_id
             WHERE r.thesis_id=%s
        """, (thesis_id,))
        assigned = cur.fetchall()
        assigned_ids = {a['reviewer_id'] for a in assigned}

    return render_template('thesis_admin_assign.html',
                           thesis=thesis, candidates=candidates,
                           assigned=assigned, assigned_ids=assigned_ids)


# ============================================================
# 评阅教师侧:录入评阅成绩
# ============================================================

@bp.route('/review')
@role_required('teacher')
def review_list():
    """我作为评阅人需要评的论文"""
    tid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT r.review_id, r.thesis_id, r.review_score, r.review_comment, r.review_time,
                   t.paper_pdf_path, t.defense_ppt_path, t.plagiarism_report_path,
                   t.plagiarism_rate,
                   s.student_id, s.name AS student_name, s.major, s.class_name,
                   adv.name AS advisor_name
              FROM review r
              JOIN thesis  t ON t.thesis_id = r.thesis_id
              JOIN student s ON s.student_id = t.student_id
              LEFT JOIN teacher adv ON adv.teacher_id = s.advisor_id
             WHERE r.reviewer_id=%s
             ORDER BY
               CASE WHEN r.review_score IS NULL THEN 0 ELSE 1 END,
               t.submit_time DESC
        """, (tid,))
        items = cur.fetchall()
    return render_template('thesis_review.html', items=items)


@bp.route('/review/<int:review_id>', methods=['POST'])
@role_required('teacher')
def do_review(review_id):
    tid = session['user_id']
    score_raw = (request.form.get('score') or '').strip()
    comment   = request.form.get('comment', '').strip()

    try:
        score = float(score_raw)
        if not (0 <= score <= 100):
            raise ValueError
    except (ValueError, TypeError):
        flash('成绩必须是 0-100 之间的数字', 'warning')
        return redirect(url_for('thesis.review_list'))

    with db_cursor() as cur:
        cur.execute("SELECT reviewer_id FROM review WHERE review_id=%s", (review_id,))
        row = cur.fetchone()
        if not row or row['reviewer_id'] != tid:
            flash('无权评阅该论文', 'danger')
            return redirect(url_for('thesis.review_list'))
        cur.execute("""
            UPDATE review
               SET review_score=%s, review_comment=%s, review_time=NOW()
             WHERE review_id=%s
        """, (score, comment, review_id))

        # 同步更新该学生 grade.review_score(取多位评阅人的均值)
        # 同步逻辑:有几位评阅人评分就算几人的均值
        cur.execute("""
            SELECT t.student_id
              FROM review r JOIN thesis t ON t.thesis_id=r.thesis_id
             WHERE r.review_id=%s
        """, (review_id,))
        student_id = cur.fetchone()['student_id']
        cur.execute("""
            SELECT AVG(review_score) AS avg_score
              FROM review r JOIN thesis t ON t.thesis_id=r.thesis_id
             WHERE t.student_id=%s AND r.review_score IS NOT NULL
        """, (student_id,))
        avg = cur.fetchone()['avg_score']

        if avg is not None:
            # upsert grade
            cur.execute("SELECT grade_id FROM grade WHERE student_id=%s", (student_id,))
            existed = cur.fetchone()
            # 设置 SESSION 变量,触发器 trg_grade_audit 会用到
            cur.execute("SET @current_user = %s", (f'reviewer_{tid}',))
            if existed:
                cur.execute("""
                    UPDATE grade SET review_score=%s WHERE student_id=%s
                """, (avg, student_id))
            else:
                cur.execute("""
                    INSERT INTO grade(student_id, review_score)
                    VALUES (%s, %s)
                """, (student_id, avg))

    flash('评阅已提交', 'success')
    return redirect(url_for('thesis.review_list'))


# ============================================================
# 文件下载
# ============================================================

@bp.route('/file/<path:rel>')
@login_required
def download(rel):
    # rel 形如 'uploads/thesis/xxx.pdf' 或 'uploads/plag/xxx.pdf'
    parts = rel.split('/', 2)
    if len(parts) < 3 or parts[0] != 'uploads' or parts[1] not in ('thesis', 'plag'):
        abort(400)
    fname = os.path.basename(parts[2])
    target_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], parts[1])
    return send_from_directory(target_dir, fname)
