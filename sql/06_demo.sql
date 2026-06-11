-- =============================================================
--  四件套行为演示 & 验证脚本
--  按顺序执行可作为答辩 demo
-- =============================================================
USE thesis_mgmt;
SET NAMES utf8mb4;

SELECT '============ DEMO 1: 函数 fn_final_grade =============' AS step;
SELECT student_id,
       advisor_score, review_score, defense_score,
       fn_final_grade(advisor_score, review_score, defense_score) AS final_calc
  FROM grade;
-- 预期:三人分别得到 90、92.4、86.7 等加权分


SELECT '============ DEMO 2: 函数 fn_teacher_workload =============' AS step;
SELECT teacher_id, name, fn_teacher_workload(teacher_id) AS workload
  FROM teacher
 ORDER BY workload DESC, teacher_id
 LIMIT 5;
-- 预期:T001 等高频出现的导师 workload 较大


SELECT '============ DEMO 3: 存储过程 sp_compute_final_grade =============' AS step;
CALL sp_compute_final_grade(NULL, @aff);
SELECT @aff AS rows_updated;
SELECT student_id, advisor_score, review_score, defense_score, final_score, calc_time
  FROM grade;
-- 预期:final_score 被自动填上,calc_time 更新


SELECT '============ DEMO 4: 触发器 trg_grade_audit(流水审计) =============' AS step;
-- 演示:把 2022001 的指导成绩从 90 改成 95
SET @current_user := 'demo_advisor_T001';
UPDATE grade SET advisor_score = 95 WHERE student_id = '2022001';
-- 看 grade_log 自动多了一行
SELECT * FROM grade_log ORDER BY log_id DESC LIMIT 5;
-- 预期:看到 advisor 90 → 95 的记录,操作人 demo_advisor_T001


SELECT '============ DEMO 5: 触发器 trg_midterm_warning(预警) =============' AS step;
-- 先看现有预警:seed 阶段插入中期"不通过"的学生 2022009 应该已被自动入预警
SELECT * FROM warning_log;
-- 现在再演示 UPDATE 路径:把 2022007(原中)改成不通过,触发器应自动追加预警
UPDATE midterm_check
   SET grade_level = '不通过',
       comment_text = '复核后认定不达标'
 WHERE student_id = '2022007';
SELECT * FROM warning_log;
-- 预期:warning_log 多一行,student_id=2022007


SELECT '============ DEMO 6: 触发器 trg_application_pass(选题级联) =============' AS step;
-- 触发器职责:当 application.status 变为"通过"时,
--   自动更新 student.advisor_id 和 topic.selected_count
-- 看 2022005 当前状态(申请了 topic 5,还未通过)
SELECT application_id, student_id, topic_id, status
  FROM application WHERE student_id='2022005';
SELECT student_id, advisor_id FROM student WHERE student_id='2022005';
SELECT topic_id, selected_count, status FROM topic WHERE topic_id=5;

-- 直接 UPDATE 一条申请为"通过"(模拟直接 SQL 操作,不走存储过程)
UPDATE application
   SET status = '通过'
 WHERE student_id='2022005' AND topic_id=5;

-- 验证触发器自动级联效果
SELECT application_id, student_id, topic_id, status FROM application WHERE student_id='2022005';
SELECT student_id, advisor_id FROM student WHERE student_id='2022005';
SELECT topic_id, selected_count, status FROM topic WHERE topic_id=5;
-- 预期:advisor_id 自动变为 T008,topic 5 的 selected_count+1 且状态变"已满"


SELECT '============ DEMO 7: 选题确认事务 sp_confirm_selection =============' AS step;
-- 比触发器多做一件事:把该学生其他未结束志愿置"失效"
-- 演示场景:2022002 申请了 topic 1(待审)和 topic 4(待审),教师通过 topic 4
SELECT application_id, student_id, topic_id, preference_rank, status
  FROM application WHERE student_id='2022002';

SET @app_id := (SELECT application_id FROM application
                 WHERE student_id='2022002' AND topic_id=4 LIMIT 1);

CALL sp_confirm_selection(@app_id, @code, @msg);
SELECT @code AS status_code, @msg AS status_msg;

-- 验证:① topic 4 那条变"通过" ② topic 1 那条变"失效"(由存储过程显式做)
-- ③ advisor_id 更新为 T007(由触发器做) ④ topic 4 selected_count+1(由触发器做)
SELECT application_id, student_id, topic_id, status FROM application WHERE student_id='2022002';
SELECT student_id, advisor_id FROM student WHERE student_id='2022002';
SELECT topic_id, selected_count, status FROM topic WHERE topic_id IN (1,4);


SELECT '============ DEMO 8: 事务并发安全(已满课题再分配应失败) =============' AS step;
-- topic 5 capacity=1,已被 2022005 占用,再有学生想选应被事务挡下
INSERT INTO application(student_id, topic_id, preference_rank, status)
VALUES ('2022016', 5, 2, '待审');

SET @app_id2 := (SELECT application_id FROM application
                  WHERE student_id='2022016' AND topic_id=5 LIMIT 1);

CALL sp_confirm_selection(@app_id2, @code, @msg);
SELECT @code AS status_code, @msg AS status_msg;
-- 预期:code=2, msg='课题已满,无法接收新学生'

-- 验证 topic 5 计数和状态没被破坏
SELECT topic_id, capacity, selected_count, status FROM topic WHERE topic_id=5;


SELECT '============ DEMO 9: 存储过程 sp_assign_defense =============' AS step;
-- 先看当前已分组学生
SELECT COUNT(*) AS grouped_before FROM student_in_group;
-- 给 2022002 也补一篇论文(他刚通过 topic 4),才能进答辩分组
INSERT INTO thesis(student_id, paper_pdf_path, defense_ppt_path, plagiarism_rate)
VALUES ('2022002','/uploads/thesis/2022002.pdf','/uploads/thesis/2022002.pptx', 9.20);

CALL sp_assign_defense(@cnt);
SELECT @cnt AS newly_assigned;
SELECT * FROM student_in_group;


SELECT '============ DEMO 10: 存储过程 sp_archive_grades(归档,事务) =============' AS step;
-- 给 2022002 也补一份完整成绩
INSERT INTO grade(student_id, advisor_score, review_score, defense_score)
VALUES ('2022002', 88.0, 86.0, 90.0);

CALL sp_archive_grades(2022, @arc);
SELECT @arc AS archived_count;
SELECT student_id, advisor_score, review_score, defense_score, final_score, is_archived
  FROM grade;
SELECT topic_id, status FROM topic WHERE status='已归档';


SELECT '============ DEMO 完成 =============' AS step;
SELECT (SELECT COUNT(*) FROM grade_log)   AS grade_log_rows,
       (SELECT COUNT(*) FROM warning_log) AS warning_log_rows;
