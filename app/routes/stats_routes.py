"""
统计与查询模块

管理员:
  - 按系/专业统计选题完成率、答辩通过率、成绩分布、查重率分布
  - 教师工作量排行(用到函数 fn_teacher_workload)
  - 预警与流水审计概览

教师:
  - 我的工作量明细(函数 fn_teacher_workload)
"""
from flask import Blueprint, render_template, session, request
from ..auth import role_required
from ..db import db_cursor

bp = Blueprint('stats', __name__, url_prefix='/stats')


# ============================================================
# 管理员:综合统计
# ============================================================

@bp.route('/admin')
@role_required('admin')
def admin_overview():
    with db_cursor() as cur:
        # 1. 按专业的选题完成情况
        cur.execute("""
            SELECT s.major,
                   COUNT(*) AS total,
                   SUM(CASE WHEN s.advisor_id IS NOT NULL THEN 1 ELSE 0 END) AS matched
              FROM student s
             GROUP BY s.major
             ORDER BY total DESC
        """)
        by_major = cur.fetchall()

        # 2. 课题难度 vs 选中率
        cur.execute("""
            SELECT difficulty,
                   COUNT(*) AS total,
                   SUM(selected_count) AS taken,
                   SUM(capacity)       AS cap
              FROM topic
             GROUP BY difficulty
        """)
        by_difficulty = cur.fetchall()

        # 3. 成绩分布(已有最终成绩)
        cur.execute("""
            SELECT
              SUM(CASE WHEN final_score >= 90 THEN 1 ELSE 0 END) AS a90,
              SUM(CASE WHEN final_score >= 80 AND final_score < 90 THEN 1 ELSE 0 END) AS a80,
              SUM(CASE WHEN final_score >= 70 AND final_score < 80 THEN 1 ELSE 0 END) AS a70,
              SUM(CASE WHEN final_score >= 60 AND final_score < 70 THEN 1 ELSE 0 END) AS a60,
              SUM(CASE WHEN final_score < 60  THEN 1 ELSE 0 END) AS fail,
              COUNT(*) AS total,
              AVG(final_score) AS avg_score,
              MIN(final_score) AS min_score,
              MAX(final_score) AS max_score
              FROM grade
             WHERE final_score IS NOT NULL
        """)
        score_dist = cur.fetchone()

        # 4. 查重率分布
        cur.execute("""
            SELECT
              SUM(CASE WHEN plagiarism_rate IS NOT NULL AND plagiarism_rate <= 15 THEN 1 ELSE 0 END) AS green,
              SUM(CASE WHEN plagiarism_rate > 15 AND plagiarism_rate <= 25 THEN 1 ELSE 0 END) AS yellow,
              SUM(CASE WHEN plagiarism_rate > 25 THEN 1 ELSE 0 END) AS red,
              AVG(plagiarism_rate) AS avg_rate
              FROM thesis
             WHERE plagiarism_rate IS NOT NULL
        """)
        plag_dist = cur.fetchone()

        # 5. 教师工作量 Top 10(调用 fn_teacher_workload)
        cur.execute("""
            SELECT t.teacher_id, t.name, t.title, t.department,
                   fn_teacher_workload(t.teacher_id) AS workload
              FROM teacher t
             ORDER BY workload DESC, t.teacher_id
             LIMIT 10
        """)
        workload_top = cur.fetchall()

        # 6. 中期预警一览
        cur.execute("""
            SELECT w.warning_id, w.warning_type, w.detail, w.created_at,
                   s.name AS student_name, s.student_id, s.major,
                   adv.name AS advisor_name
              FROM warning_log w
              JOIN student s ON s.student_id = w.student_id
              LEFT JOIN teacher adv ON adv.teacher_id = s.advisor_id
             ORDER BY w.created_at DESC
             LIMIT 20
        """)
        warnings = cur.fetchall()

        # 7. 成绩流水(最近)
        cur.execute("""
            SELECT gl.log_id, gl.score_type, gl.old_value, gl.new_value,
                   gl.operator, gl.op_time,
                   s.name AS student_name, s.student_id
              FROM grade_log gl
              JOIN student s ON s.student_id = gl.student_id
             ORDER BY gl.log_id DESC
             LIMIT 20
        """)
        grade_logs = cur.fetchall()

    return render_template('stats_admin.html',
                           by_major=by_major,
                           by_difficulty=by_difficulty,
                           score_dist=score_dist,
                           plag_dist=plag_dist,
                           workload_top=workload_top,
                           warnings=warnings,
                           grade_logs=grade_logs)


# ============================================================
# 教师:我的工作量
# ============================================================

@bp.route('/teacher')
@role_required('teacher')
def teacher_workload():
    tid = session['user_id']
    with db_cursor() as cur:
        # 总工作量(函数)
        cur.execute("SELECT fn_teacher_workload(%s) AS workload", (tid,))
        total = cur.fetchone()['workload']

        # 拆开看
        cur.execute("""
            SELECT student_id, name, major, class_name
              FROM student WHERE advisor_id=%s ORDER BY student_id
        """, (tid,))
        advisees = cur.fetchall()

        cur.execute("""
            SELECT r.review_id, r.review_score,
                   s.student_id, s.name AS student_name, s.major
              FROM review r
              JOIN thesis t ON t.thesis_id = r.thesis_id
              JOIN student s ON s.student_id = t.student_id
             WHERE r.reviewer_id=%s
             ORDER BY r.review_id
        """, (tid,))
        reviews = cur.fetchall()

        cur.execute("""
            SELECT g.group_id, g.location, g.defense_time, gm.role,
                   (SELECT COUNT(*) FROM student_in_group sg WHERE sg.group_id=g.group_id) AS student_count
              FROM group_member gm
              JOIN defense_group g ON g.group_id = gm.group_id
             WHERE gm.teacher_id=%s
             ORDER BY g.defense_time
        """, (tid,))
        groups = cur.fetchall()

    return render_template('stats_teacher.html',
                           total=total, advisees=advisees,
                           reviews=reviews, groups=groups)
