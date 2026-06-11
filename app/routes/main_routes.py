"""
主页/dashboard:根据角色分发到不同首页
"""
from flask import Blueprint, render_template, redirect, url_for, session
from ..auth import login_required
from ..db import db_cursor

bp = Blueprint('main', __name__)


@bp.route('/')
def index():
    if 'role' not in session:
        return redirect(url_for('auth.login'))
    role = session['role']
    return redirect(url_for(f'main.dashboard_{role}'))


@bp.route('/dashboard/student')
@login_required
def dashboard_student():
    sid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT s.*, t.name AS advisor_name, t.department AS advisor_dept
              FROM student s
              LEFT JOIN teacher t ON t.teacher_id = s.advisor_id
             WHERE s.student_id=%s
        """, (sid,))
        me = cur.fetchone()
        cur.execute("""
            SELECT a.application_id, a.preference_rank, a.status, a.apply_time,
                   t.topic_id, t.title, t.research_area,
                   te.name AS publisher_name
              FROM application a
              JOIN topic   t  ON t.topic_id = a.topic_id
              JOIN teacher te ON te.teacher_id = t.publisher_id
             WHERE a.student_id=%s
             ORDER BY a.preference_rank
        """, (sid,))
        applications = cur.fetchall()
    return render_template('dashboard_student.html', me=me, applications=applications)


@bp.route('/dashboard/teacher')
@login_required
def dashboard_teacher():
    tid = session['user_id']
    with db_cursor() as cur:
        cur.execute("SELECT * FROM teacher WHERE teacher_id=%s", (tid,))
        me = cur.fetchone()
        # 我发布的课题
        cur.execute("""
            SELECT topic_id, title, capacity, selected_count, status, publish_time
              FROM topic WHERE publisher_id=%s
             ORDER BY publish_time DESC
        """, (tid,))
        my_topics = cur.fetchall()
        # 我指导的学生
        cur.execute("""
            SELECT s.student_id, s.name, s.major, s.class_name,
                   g.final_score, g.is_archived
              FROM student s
              LEFT JOIN grade g ON g.student_id = s.student_id
             WHERE s.advisor_id=%s
             ORDER BY s.student_id
        """, (tid,))
        my_students = cur.fetchall()
        # 待我审核的申请
        cur.execute("""
            SELECT a.application_id, a.preference_rank, a.apply_time,
                   s.student_id, s.name, s.major, s.class_name,
                   t.topic_id, t.title
              FROM application a
              JOIN topic   t ON t.topic_id   = a.topic_id
              JOIN student s ON s.student_id = a.student_id
             WHERE t.publisher_id=%s AND a.status='待审'
             ORDER BY a.apply_time
        """, (tid,))
        pending = cur.fetchall()
    return render_template('dashboard_teacher.html',
                           me=me, my_topics=my_topics,
                           my_students=my_students, pending=pending)


@bp.route('/dashboard/admin')
@login_required
def dashboard_admin():
    with db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM student");      stu = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n FROM teacher");      tea = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n FROM topic");        top = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n FROM topic WHERE status='开放选题'"); top_open = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n FROM application"); app_n = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n FROM application WHERE status='通过'"); app_ok = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS n FROM warning_log"); warn = cur.fetchone()
    stats = dict(
        students=stu['n'], teachers=tea['n'],
        topics=top['n'], topics_open=top_open['n'],
        applications=app_n['n'], applications_passed=app_ok['n'],
        warnings=warn['n'],
    )
    return render_template('dashboard_admin.html', stats=stats)
