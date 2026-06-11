"""
答辩 + 成绩模块

管理员:
  - 答辩组管理(新建答辩组、组员管理)
  - 一键分配学生(调用存储过程 sp_assign_defense)
  - 一键归档当届(调用存储过程 sp_archive_grades)

指导教师:
  - 录入指导成绩

答辩组成员:
  - 录入答辩成绩(组内统一一个分,组长/秘书负责录入)
  - 上传答辩现场照片/视频

学生:
  - 查看自己的成绩单(分项 + 最终,触发函数 fn_final_grade 计算)
"""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session, abort, send_from_directory, current_app)
from ..auth import login_required, role_required
from ..db import db_cursor, call_proc
from ..uploads import save_upload
import os

bp = Blueprint('defense', __name__, url_prefix='/defense')


# ============================================================
# 管理员:答辩组管理
# ============================================================

@bp.route('/admin/groups')
@role_required('admin')
def admin_groups():
    with db_cursor() as cur:
        cur.execute("""
            SELECT g.group_id, g.location, g.defense_time,
                   (SELECT COUNT(*) FROM student_in_group sg WHERE sg.group_id=g.group_id) AS student_count,
                   (SELECT COUNT(*) FROM group_member gm WHERE gm.group_id=g.group_id) AS member_count
              FROM defense_group g
             ORDER BY g.defense_time
        """)
        groups = cur.fetchall()

        # 未分组的"已交论文"学生数(便于决定是否一键分配)
        cur.execute("""
            SELECT COUNT(*) AS n
              FROM thesis t
              LEFT JOIN student_in_group sg ON sg.student_id = t.student_id
             WHERE sg.student_id IS NULL
        """)
        unassigned = cur.fetchone()['n']
    return render_template('defense_admin_groups.html',
                           groups=groups, unassigned=unassigned)


@bp.route('/admin/groups/new', methods=['GET', 'POST'])
@role_required('admin')
def admin_new_group():
    if request.method == 'POST':
        location = request.form.get('location', '').strip()
        dtime    = request.form.get('defense_time', '').strip()
        if not location or not dtime:
            flash('地点与答辩时间必填', 'warning')
            return render_template('defense_admin_new_group.html', form=request.form)
        with db_cursor() as cur:
            cur.execute("""
                INSERT INTO defense_group(location, defense_time)
                VALUES (%s, %s)
            """, (location, dtime))
            new_id = cur.lastrowid
        flash('答辩组已创建,接下来添加成员', 'success')
        return redirect(url_for('defense.admin_group_detail', group_id=new_id))
    return render_template('defense_admin_new_group.html', form={})


@bp.route('/admin/groups/<int:group_id>', methods=['GET', 'POST'])
@role_required('admin')
def admin_group_detail(group_id):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM defense_group WHERE group_id=%s", (group_id,))
        group = cur.fetchone()
        if not group:
            abort(404)

        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'add_member':
                teacher_id = request.form.get('teacher_id', '').strip()
                role       = request.form.get('role', '组员')
                if teacher_id:
                    # 防重
                    cur.execute("""
                        SELECT member_id FROM group_member
                         WHERE group_id=%s AND teacher_id=%s
                    """, (group_id, teacher_id))
                    if cur.fetchone():
                        flash('该教师已是本组成员', 'info')
                    else:
                        cur.execute("""
                            INSERT INTO group_member(group_id, teacher_id, role)
                            VALUES (%s, %s, %s)
                        """, (group_id, teacher_id, role))
                        flash(f'已添加成员 ({role})', 'success')
            elif action == 'remove_member':
                member_id = request.form.get('member_id')
                cur.execute("DELETE FROM group_member WHERE member_id=%s AND group_id=%s",
                            (member_id, group_id))
                flash('已移除成员', 'info')
            return redirect(url_for('defense.admin_group_detail', group_id=group_id))

        # 当前成员
        cur.execute("""
            SELECT gm.member_id, gm.role, t.teacher_id, t.name, t.department, t.title
              FROM group_member gm
              JOIN teacher t ON t.teacher_id = gm.teacher_id
             WHERE gm.group_id=%s
             ORDER BY FIELD(gm.role,'组长','组员','秘书'), t.teacher_id
        """, (group_id,))
        members = cur.fetchall()

        # 本组学生
        cur.execute("""
            SELECT sg.student_id, sg.defense_order, sg.video_path, sg.photo_path,
                   s.name, s.major, s.class_name,
                   g.advisor_score, g.review_score, g.defense_score, g.final_score
              FROM student_in_group sg
              JOIN student s ON s.student_id = sg.student_id
              LEFT JOIN grade g ON g.student_id = sg.student_id
             WHERE sg.group_id=%s
             ORDER BY sg.defense_order, sg.student_id
        """, (group_id,))
        students = cur.fetchall()

        # 候选教师(下拉)
        cur.execute("SELECT teacher_id, name, department FROM teacher ORDER BY department, teacher_id")
        teachers = cur.fetchall()

    return render_template('defense_admin_group_detail.html',
                           group=group, members=members,
                           students=students, teachers=teachers)


@bp.route('/admin/auto-assign', methods=['POST'])
@role_required('admin')
def admin_auto_assign():
    """调用存储过程 sp_assign_defense 自动轮转分配未分组学生"""
    try:
        out, _ = call_proc('sp_assign_defense', (0,))
        assigned = out[0]
    except Exception as e:
        flash(f'分配失败:{e}', 'danger')
        return redirect(url_for('defense.admin_groups'))

    if assigned == 0:
        flash('没有需要分配的学生(可能未创建答辩组,或所有已交论文学生都已分组)', 'info')
    elif assigned < 0:
        flash('分配过程出错,事务已回滚', 'danger')
    else:
        flash(f'已调用存储过程 sp_assign_defense 自动分配 {assigned} 名学生', 'success')
    return redirect(url_for('defense.admin_groups'))


# ============================================================
# 管理员:成绩归档
# ============================================================

@bp.route('/admin/archive', methods=['GET', 'POST'])
@role_required('admin')
def admin_archive():
    if request.method == 'POST':
        try:
            grade_year = int(request.form.get('grade_year', 0))
        except (ValueError, TypeError):
            flash('请输入正确的届次年份', 'warning')
            return redirect(url_for('defense.admin_archive'))
        try:
            out, _ = call_proc('sp_archive_grades', (grade_year, 0))
            archived = out[1]
        except Exception as e:
            flash(f'归档失败:{e}', 'danger')
            return redirect(url_for('defense.admin_archive'))

        if archived < 0:
            flash('归档过程出错,事务已回滚', 'danger')
        else:
            flash(f'已调用存储过程 sp_archive_grades,归档 {archived} 名学生的成绩', 'success')
        return redirect(url_for('defense.admin_archive'))

    # 看可归档届次的预览
    with db_cursor() as cur:
        cur.execute("""
            SELECT s.grade_year,
                   COUNT(g.grade_id) AS total,
                   SUM(CASE WHEN g.final_score IS NOT NULL THEN 1 ELSE 0 END) AS has_final,
                   SUM(CASE WHEN g.is_archived=TRUE THEN 1 ELSE 0 END) AS archived
              FROM student s
              LEFT JOIN grade g ON g.student_id = s.student_id
             GROUP BY s.grade_year
             ORDER BY s.grade_year DESC
        """)
        years = cur.fetchall()
    return render_template('defense_admin_archive.html', years=years)


# ============================================================
# 指导教师:录入指导成绩
# ============================================================

@bp.route('/advisor-grade', methods=['GET', 'POST'])
@role_required('teacher')
def advisor_grade():
    tid = session['user_id']
    if request.method == 'POST':
        sid       = request.form.get('student_id')
        score_raw = (request.form.get('score') or '').strip()
        try:
            score = float(score_raw)
            if not (0 <= score <= 100):
                raise ValueError
        except ValueError:
            flash('成绩须在 0–100', 'warning')
            return redirect(url_for('defense.advisor_grade'))

        with db_cursor() as cur:
            # 必须是自己指导的学生
            cur.execute("SELECT advisor_id FROM student WHERE student_id=%s", (sid,))
            r = cur.fetchone()
            if not r or r['advisor_id'] != tid:
                flash('无权评分该学生', 'danger')
                return redirect(url_for('defense.advisor_grade'))

            # 让触发器知道是谁在操作
            cur.execute("SET @current_user = %s", (f'advisor_{tid}',))

            cur.execute("SELECT grade_id FROM grade WHERE student_id=%s", (sid,))
            existed = cur.fetchone()
            if existed:
                cur.execute("UPDATE grade SET advisor_score=%s WHERE student_id=%s",
                            (score, sid))
            else:
                cur.execute("INSERT INTO grade(student_id, advisor_score) VALUES (%s, %s)",
                            (sid, score))

            # 三项齐全则调用 sp_compute_final_grade 算最终成绩
            cur.execute("""
                SELECT advisor_score, review_score, defense_score
                  FROM grade WHERE student_id=%s
            """, (sid,))
            g = cur.fetchone()
            need_recalc = all(g[k] is not None for k in ('advisor_score','review_score','defense_score'))

        if need_recalc:
            try:
                call_proc('sp_compute_final_grade', (sid, 0))
            except Exception as e:
                flash(f'最终成绩计算失败:{e}', 'warning')

        flash('指导成绩已录入', 'success')
        return redirect(url_for('defense.advisor_grade'))

    # GET:列出我指导的学生及其成绩
    with db_cursor() as cur:
        cur.execute("""
            SELECT s.student_id, s.name, s.major, s.class_name,
                   g.advisor_score, g.review_score, g.defense_score, g.final_score,
                   g.is_archived
              FROM student s
              LEFT JOIN grade g ON g.student_id = s.student_id
             WHERE s.advisor_id=%s
             ORDER BY s.student_id
        """, (tid,))
        students = cur.fetchall()
    return render_template('defense_advisor_grade.html', students=students)


# ============================================================
# 答辩组成员:录入答辩成绩 + 上传现场资料
# ============================================================

@bp.route('/defense-grade')
@role_required('teacher')
def defense_grade_list():
    """我参加的答辩组的学生(可录入答辩成绩)"""
    tid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT g.group_id, g.location, g.defense_time, gm.role
              FROM group_member gm
              JOIN defense_group g ON g.group_id = gm.group_id
             WHERE gm.teacher_id=%s
             ORDER BY g.defense_time
        """, (tid,))
        my_groups = cur.fetchall()

        students_by_group = {}
        for gp in my_groups:
            cur.execute("""
                SELECT sg.student_id, sg.defense_order, sg.video_path, sg.photo_path,
                       s.name, s.major, s.class_name,
                       gr.advisor_score, gr.review_score, gr.defense_score, gr.final_score
                  FROM student_in_group sg
                  JOIN student s  ON s.student_id = sg.student_id
                  LEFT JOIN grade gr ON gr.student_id = sg.student_id
                 WHERE sg.group_id=%s
                 ORDER BY sg.defense_order, sg.student_id
            """, (gp['group_id'],))
            students_by_group[gp['group_id']] = cur.fetchall()

    return render_template('defense_grade_list.html',
                           my_groups=my_groups,
                           students_by_group=students_by_group)


@bp.route('/defense-grade/<student_id>', methods=['POST'])
@role_required('teacher')
def defense_grade_save(student_id):
    tid       = session['user_id']
    score_raw = (request.form.get('score') or '').strip()
    try:
        score = float(score_raw)
        if not (0 <= score <= 100):
            raise ValueError
    except ValueError:
        flash('成绩须在 0–100', 'warning')
        return redirect(url_for('defense.defense_grade_list'))

    with db_cursor() as cur:
        # 校验:该学生确实在我所在的答辩组
        cur.execute("""
            SELECT 1 FROM student_in_group sg
              JOIN group_member gm ON gm.group_id = sg.group_id
             WHERE sg.student_id=%s AND gm.teacher_id=%s
            LIMIT 1
        """, (student_id, tid))
        if not cur.fetchone():
            flash('该学生不在您所在的答辩组', 'danger')
            return redirect(url_for('defense.defense_grade_list'))

        cur.execute("SET @current_user = %s", (f'defense_{tid}',))

        cur.execute("SELECT grade_id FROM grade WHERE student_id=%s", (student_id,))
        existed = cur.fetchone()
        if existed:
            cur.execute("UPDATE grade SET defense_score=%s WHERE student_id=%s",
                        (score, student_id))
        else:
            cur.execute("INSERT INTO grade(student_id, defense_score) VALUES (%s, %s)",
                        (student_id, score))

        cur.execute("""
            SELECT advisor_score, review_score, defense_score
              FROM grade WHERE student_id=%s
        """, (student_id,))
        g = cur.fetchone()
        need_recalc = all(g[k] is not None for k in ('advisor_score','review_score','defense_score'))

    if need_recalc:
        try:
            call_proc('sp_compute_final_grade', (student_id, 0))
        except Exception as e:
            flash(f'最终成绩计算失败:{e}', 'warning')

    flash('答辩成绩已录入', 'success')
    return redirect(url_for('defense.defense_grade_list'))


@bp.route('/defense-media/<student_id>', methods=['POST'])
@role_required('teacher')
def defense_media_upload(student_id):
    """上传答辩现场视频 / 照片(只能由答辩组成员)"""
    tid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT 1 FROM student_in_group sg
              JOIN group_member gm ON gm.group_id = sg.group_id
             WHERE sg.student_id=%s AND gm.teacher_id=%s
            LIMIT 1
        """, (student_id, tid))
        if not cur.fetchone():
            flash('您不是该学生答辩组成员', 'danger')
            return redirect(url_for('defense.defense_grade_list'))

    video_path = None
    photo_path = None
    vf = request.files.get('video_file')
    pf = request.files.get('photo_file')
    if vf and vf.filename:
        try:
            video_path = save_upload(vf, 'defense', 'defense_video', student_id, kinds=('video',))
        except ValueError as e:
            flash(f'视频上传失败:{e}', 'warning')
    if pf and pf.filename:
        try:
            photo_path = save_upload(pf, 'defense', 'defense_photo', student_id, kinds=('image',))
        except ValueError as e:
            flash(f'照片上传失败:{e}', 'warning')

    if video_path or photo_path:
        with db_cursor() as cur:
            sets, vals = [], []
            if video_path:
                sets.append("video_path=%s"); vals.append(video_path)
            if photo_path:
                sets.append("photo_path=%s"); vals.append(photo_path)
            vals.append(student_id)
            cur.execute(f"""
                UPDATE student_in_group SET {', '.join(sets)}
                 WHERE student_id=%s
            """, tuple(vals))
        flash('答辩现场材料已上传', 'success')
    return redirect(url_for('defense.defense_grade_list'))


# ============================================================
# 学生:查看成绩单
# ============================================================

@bp.route('/my-grade')
@role_required('student')
def my_grade():
    sid = session['user_id']
    with db_cursor() as cur:
        cur.execute("""
            SELECT g.*, s.name, s.major, s.class_name,
                   adv.name AS advisor_name
              FROM student s
              LEFT JOIN grade g ON g.student_id = s.student_id
              LEFT JOIN teacher adv ON adv.teacher_id = s.advisor_id
             WHERE s.student_id=%s
        """, (sid,))
        g = cur.fetchone()

        # 各评阅人的成绩
        cur.execute("""
            SELECT r.review_score, te.name AS reviewer_name
              FROM thesis t
              JOIN review r  ON r.thesis_id = t.thesis_id
              JOIN teacher te ON te.teacher_id = r.reviewer_id
             WHERE t.student_id=%s
             ORDER BY r.review_id
        """, (sid,))
        reviewers = cur.fetchall()

        # 答辩信息
        cur.execute("""
            SELECT sg.video_path, sg.photo_path, sg.defense_order,
                   dg.location, dg.defense_time
              FROM student_in_group sg
              JOIN defense_group dg ON dg.group_id = sg.group_id
             WHERE sg.student_id=%s
        """, (sid,))
        defense_info = cur.fetchone()

    return render_template('defense_my_grade.html',
                           g=g, reviewers=reviewers, defense_info=defense_info)


# ============================================================
# 文件下载
# ============================================================

@bp.route('/file/<path:rel>')
@login_required
def download(rel):
    if not rel.startswith('uploads/defense/'):
        abort(400)
    fname = os.path.basename(rel)
    target_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'defense')
    return send_from_directory(target_dir, fname)
