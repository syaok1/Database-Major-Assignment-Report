"""
课题与选题申请
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, abort
from ..auth import login_required, role_required
from ..db import db_cursor, call_proc

bp = Blueprint('topic', __name__, url_prefix='/topic')


@bp.route('/')
@login_required
def list_topics():
    """所有人都能看课题列表"""
    q   = request.args.get('q', '').strip()
    area = request.args.get('area', '').strip()
    sql  = """
        SELECT t.topic_id, t.title, t.research_area, t.difficulty,
               t.capacity, t.selected_count, t.status, t.publish_time,
               te.name AS publisher_name, te.teacher_id AS publisher_id,
               te.department AS publisher_dept
          FROM topic t
          JOIN teacher te ON te.teacher_id = t.publisher_id
         WHERE 1=1
    """
    params = []
    if q:
        sql += " AND (t.title LIKE %s OR t.description LIKE %s)"
        params += [f'%{q}%', f'%{q}%']
    if area:
        sql += " AND t.research_area = %s"
        params.append(area)
    sql += " ORDER BY t.publish_time DESC"
    with db_cursor() as cur:
        cur.execute(sql, params)
        topics = cur.fetchall()
        cur.execute("SELECT DISTINCT research_area FROM topic ORDER BY research_area")
        areas = [r['research_area'] for r in cur.fetchall()]
    return render_template('topic_list.html', topics=topics, areas=areas, q=q, area=area)


@bp.route('/<int:topic_id>')
@login_required
def detail(topic_id):
    with db_cursor() as cur:
        cur.execute("""
            SELECT t.*, te.name AS publisher_name, te.department AS publisher_dept,
                   te.email AS publisher_email
              FROM topic t
              JOIN teacher te ON te.teacher_id = t.publisher_id
             WHERE t.topic_id=%s
        """, (topic_id,))
        topic = cur.fetchone()
        if not topic:
            abort(404)

        # 我是否已申请
        my_app = None
        if session.get('role') == 'student':
            cur.execute("""
                SELECT * FROM application
                 WHERE student_id=%s AND topic_id=%s
            """, (session['user_id'], topic_id))
            my_app = cur.fetchone()
    return render_template('topic_detail.html', topic=topic, my_app=my_app)


@bp.route('/<int:topic_id>/apply', methods=['POST'])
@role_required('student')
def apply(topic_id):
    sid  = session['user_id']
    rank = int(request.form.get('preference_rank', 1))
    if rank < 1 or rank > 5:
        flash('志愿序号应在 1–5 之间', 'warning')
        return redirect(url_for('topic.detail', topic_id=topic_id))
    with db_cursor() as cur:
        # 不允许在已被通过的状态下再申请
        cur.execute("""
            SELECT COUNT(*) AS n FROM application
             WHERE student_id=%s AND status='通过'
        """, (sid,))
        if cur.fetchone()['n'] > 0:
            flash('您已成功匹配课题,无法再申请其它课题', 'warning')
            return redirect(url_for('topic.detail', topic_id=topic_id))

        # 课题状态校验
        cur.execute("SELECT status FROM topic WHERE topic_id=%s", (topic_id,))
        row = cur.fetchone()
        if not row or row['status'] != '开放选题':
            flash('该课题当前不可申请', 'warning')
            return redirect(url_for('topic.detail', topic_id=topic_id))

        # 防止同一课题重复申请
        cur.execute("""
            SELECT application_id FROM application
             WHERE student_id=%s AND topic_id=%s
        """, (sid, topic_id))
        if cur.fetchone():
            flash('您已经申请过该课题', 'info')
            return redirect(url_for('topic.detail', topic_id=topic_id))

        try:
            cur.execute("""
                INSERT INTO application(student_id, topic_id, preference_rank, status)
                VALUES (%s, %s, %s, '待审')
            """, (sid, topic_id, rank))
        except Exception as e:
            flash(f'申请失败:{e}', 'danger')
            return redirect(url_for('topic.detail', topic_id=topic_id))

    flash('申请已提交,等待教师审核', 'success')
    return redirect(url_for('main.dashboard_student'))


# ----------------- 教师侧:审核 / 发布 / 编辑课题 -------------------------------

@bp.route('/applications/<int:application_id>/approve', methods=['POST'])
@role_required('teacher')
def approve(application_id):
    """通过申请 - 调用存储过程 sp_confirm_selection(完整事务)"""
    tid = session['user_id']
    # 校验该申请的课题确实归当前教师
    with db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT a.application_id, t.publisher_id
              FROM application a
              JOIN topic t ON t.topic_id = a.topic_id
             WHERE a.application_id=%s
        """, (application_id,))
        row = cur.fetchone()
    if not row or row['publisher_id'] != tid:
        flash('无权操作此申请', 'danger')
        return redirect(url_for('main.dashboard_teacher'))

    # 调用存储过程
    out, _ = call_proc('sp_confirm_selection', (application_id, 0, ''))
    # out 是入参 + OUT 参数,长度 = 3
    code, msg = out[1], out[2]
    if code == 0:
        flash(f'通过成功:{msg}', 'success')
    else:
        flash(f'操作失败 (code={code}): {msg}', 'danger')
    return redirect(url_for('main.dashboard_teacher'))


@bp.route('/applications/<int:application_id>/reject', methods=['POST'])
@role_required('teacher')
def reject(application_id):
    tid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT a.application_id, a.status, t.publisher_id
              FROM application a
              JOIN topic t ON t.topic_id = a.topic_id
             WHERE a.application_id=%s
        """, (application_id,))
        row = cur.fetchone()
        if not row or row['publisher_id'] != tid:
            flash('无权操作此申请', 'danger')
            return redirect(url_for('main.dashboard_teacher'))
        if row['status'] != '待审':
            flash('该申请已被处理过', 'info')
            return redirect(url_for('main.dashboard_teacher'))

        cur.execute("UPDATE application SET status='拒绝' WHERE application_id=%s",
                    (application_id,))
    flash('已拒绝该申请', 'info')
    return redirect(url_for('main.dashboard_teacher'))


@bp.route('/new', methods=['GET', 'POST'])
@role_required('teacher')
def new_topic():
    if request.method == 'POST':
        title         = request.form.get('title', '').strip()
        research_area = request.form.get('research_area', '').strip()
        description   = request.form.get('description', '').strip()
        difficulty    = request.form.get('difficulty', '中')
        capacity      = int(request.form.get('capacity', 1))
        if not (title and research_area):
            flash('标题与研究方向必填', 'warning')
            return render_template('topic_form.html', form=request.form)
        with db_cursor() as cur:
            cur.execute("""
                INSERT INTO topic
                  (title, research_area, description, difficulty,
                   capacity, status, publish_time, publisher_id)
                VALUES (%s, %s, %s, %s, %s, '开放选题', NOW(), %s)
            """, (title, research_area, description, difficulty, capacity,
                  session['user_id']))
        flash('课题已发布', 'success')
        return redirect(url_for('main.dashboard_teacher'))
    return render_template('topic_form.html', form={})
