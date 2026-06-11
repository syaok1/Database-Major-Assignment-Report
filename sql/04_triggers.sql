--  毕业设计管理系统 - 触发器 (Triggers)
--  必备条件:触发器 
USE thesis_mgmt;
SET NAMES utf8mb4;

-- 触发器 1: trg_grade_audit
--   场景:grade 表任一成绩字段变化时,自动向 grade_log 写流水
--   作用:满足审计追溯需求(谁、什么时候、把哪个学生的什么成绩从多少改成多少)
--   操作人:由后端在会话变量 @current_user 中设置(默认 'system')
DROP TRIGGER IF EXISTS trg_grade_audit;
DROP TRIGGER IF EXISTS trg_grade_audit_ins;
DELIMITER $$

CREATE TRIGGER trg_grade_audit
AFTER UPDATE ON grade
FOR EACH ROW
BEGIN
    -- 指导成绩变化
    IF NOT (OLD.advisor_score <=> NEW.advisor_score) THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'advisor', OLD.advisor_score, NEW.advisor_score,
                IFNULL(@current_user, 'system'));
    END IF;
    -- 评阅成绩变化
    IF NOT (OLD.review_score <=> NEW.review_score) THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'review', OLD.review_score, NEW.review_score,
                IFNULL(@current_user, 'system'));
    END IF;
    -- 答辩成绩变化
    IF NOT (OLD.defense_score <=> NEW.defense_score) THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'defense', OLD.defense_score, NEW.defense_score,
                IFNULL(@current_user, 'system'));
    END IF;
    -- 最终成绩变化
    IF NOT (OLD.final_score <=> NEW.final_score) THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'final', OLD.final_score, NEW.final_score,
                IFNULL(@current_user, 'system'));
    END IF;
END$$

-- INSERT 时:新建 grade 记录,把每个非空分项都记一条流水(NULL → 值)
CREATE TRIGGER trg_grade_audit_ins
AFTER INSERT ON grade
FOR EACH ROW
BEGIN
    IF NEW.advisor_score IS NOT NULL THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'advisor', NULL, NEW.advisor_score,
                IFNULL(@current_user, 'system'));
    END IF;
    IF NEW.review_score IS NOT NULL THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'review', NULL, NEW.review_score,
                IFNULL(@current_user, 'system'));
    END IF;
    IF NEW.defense_score IS NOT NULL THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'defense', NULL, NEW.defense_score,
                IFNULL(@current_user, 'system'));
    END IF;
    IF NEW.final_score IS NOT NULL THEN
        INSERT INTO grade_log (student_id, score_type, old_value, new_value, operator)
        VALUES (NEW.student_id, 'final', NULL, NEW.final_score,
                IFNULL(@current_user, 'system'));
    END IF;
END$$

DELIMITER ;
-- 说明:`<=>` 是 NULL-safe 相等比较,避免 NULL!=NULL 误判,精确捕获每次实际变化。

-- 触发器 2: trg_midterm_warning
--   场景:中期检查评定为"不通过"时,自动入预警表
--   作用:无需后端额外调用,数据约束自动产生业务事件
DROP TRIGGER IF EXISTS trg_midterm_warning_ins;
DROP TRIGGER IF EXISTS trg_midterm_warning_upd;
DELIMITER $$

-- INSERT 时:新提交的中期已经不通过
CREATE TRIGGER trg_midterm_warning_ins
AFTER INSERT ON midterm_check
FOR EACH ROW
BEGIN
    IF NEW.grade_level = '不通过' THEN
        INSERT INTO warning_log (student_id, warning_type, detail)
        VALUES (NEW.student_id, '中期不通过',
                CONCAT('中期评定不通过,评语:', IFNULL(NEW.comment_text, '(无)')));
    END IF;
END$$

-- UPDATE 时:从"非不通过"改为"不通过"
CREATE TRIGGER trg_midterm_warning_upd
AFTER UPDATE ON midterm_check
FOR EACH ROW
BEGIN
    IF NEW.grade_level = '不通过'
       AND (OLD.grade_level IS NULL OR OLD.grade_level <> '不通过') THEN
        INSERT INTO warning_log (student_id, warning_type, detail)
        VALUES (NEW.student_id, '中期不通过',
                CONCAT('中期评定不通过,评语:', IFNULL(NEW.comment_text, '(无)')));
    END IF;
END$$

DELIMITER ;

-- 触发器 3: trg_application_uniqueness
--   场景:application 表某条记录被改为"通过"时,
--         自动把该学生其他志愿置"失效",并维护 topic.selected_count
--   作用:作为"选题确认事务"的兜底防线,保证无论从哪条路径
--         修改 application 状态都不会产生脏数据
DROP TRIGGER IF EXISTS trg_application_pass;
DELIMITER $$

CREATE TRIGGER trg_application_pass
AFTER UPDATE ON application
FOR EACH ROW
BEGIN
    -- 仅当本次更新是把状态改为"通过"时才触发
    -- 注:不在此处 UPDATE application 自身(MySQL 不允许触发器更新同表),
    --     "其他志愿置失效"由存储过程 sp_confirm_selection 显式完成。
    IF NEW.status = '通过' AND OLD.status <> '通过' THEN
        -- 1) 学生 advisor 同步为该课题发布教师
        UPDATE student s
           JOIN topic t ON t.topic_id = NEW.topic_id
           SET s.advisor_id = t.publisher_id
         WHERE s.student_id = NEW.student_id;

        -- 2) 课题 selected_count + 1,达到 capacity 后状态置"已满"
        UPDATE topic
           SET selected_count = selected_count + 1,
               status = CASE
                          WHEN selected_count + 1 >= capacity THEN '已满'
                          ELSE status
                        END
         WHERE topic_id = NEW.topic_id;
    END IF;

    -- 撤销通过(从"通过"改为其他):反向回收课题人数
    IF OLD.status = '通过' AND NEW.status <> '通过' THEN
        UPDATE topic
           SET selected_count = GREATEST(selected_count - 1, 0),
               status = CASE WHEN status = '已满' THEN '开放选题' ELSE status END
         WHERE topic_id = OLD.topic_id;
    END IF;
END$$

DELIMITER ;

-- 完成提示
SELECT 'triggers created.' AS msg;
