--  毕业设计管理系统 - 存储过程 (Stored Procedures)
--  必备条件:存储过程  + 事务 
USE thesis_mgmt;
SET NAMES utf8mb4;

-- 存储过程 1: sp_confirm_selection (核心事务示范)
--   选题确认事务:教师同意某学生申请时,在一个事务内完成 4 件事
--      把该申请置为"通过"
--      该学生其他志愿置"失效"
--      更新 student.advisor_id
--      topic.selected_count + 1,达到上限置"已满"
--   234 由触发器 trg_application_pass 自动完成,本过程负责1
--   并把整个流程包裹在事务里,任一步失败回滚。
--   还做了**并发安全**:用 SELECT ... FOR UPDATE 锁住目标课题行,
--   防止两个教师同时点击通过、导致 selected_count 超 capacity。
DROP PROCEDURE IF EXISTS sp_confirm_selection;
DELIMITER $$

CREATE PROCEDURE sp_confirm_selection(
    IN  p_application_id INT,
    OUT p_status_code    INT,        -- 0=成功, 1=申请不存在, 2=课题已满, 3=学生已选其他课题
    OUT p_status_msg     VARCHAR(128)
)
MODIFIES SQL DATA
COMMENT '选题确认事务:把指定申请置通过并完成相关一致性更新'
BEGIN
    DECLARE v_student_id  VARCHAR(16);
    DECLARE v_topic_id    INT;
    DECLARE v_current     VARCHAR(8);
    DECLARE v_capacity    SMALLINT;
    DECLARE v_selected    SMALLINT;
    DECLARE v_other_pass  INT;

    -- 任何 SQL 异常都回滚并写出失败信息
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_status_code = 99;
        SET p_status_msg  = 'SQL exception, transaction rolled back';
    END;

    START TRANSACTION;

    -- 1) 行锁查申请记录(防止并发重复处理同一申请)
    SELECT student_id, topic_id, status
      INTO v_student_id, v_topic_id, v_current
      FROM application
     WHERE application_id = p_application_id
     FOR UPDATE;

    IF v_student_id IS NULL THEN
        SET p_status_code = 1;
        SET p_status_msg  = '申请不存在';
        ROLLBACK;
    ELSEIF v_current = '通过' THEN
        SET p_status_code = 0;
        SET p_status_msg  = '该申请已是通过状态,无需重复操作';
        COMMIT;
    ELSE
        -- 2) 行锁查课题人数(并发安全)
        SELECT capacity, selected_count
          INTO v_capacity, v_selected
          FROM topic
         WHERE topic_id = v_topic_id
         FOR UPDATE;

        IF v_selected >= v_capacity THEN
            SET p_status_code = 2;
            SET p_status_msg  = '课题已满,无法接收新学生';
            ROLLBACK;
        ELSE
            -- 3) 校验该学生是否已有其他"通过"的申请
            SELECT COUNT(*) INTO v_other_pass
              FROM application
             WHERE student_id = v_student_id
               AND status = '通过'
               AND application_id <> p_application_id;

            IF v_other_pass > 0 THEN
                SET p_status_code = 3;
                SET p_status_msg  = '该学生已被其他课题接收';
                ROLLBACK;
            ELSE
                -- 4) 先把该学生其他未结束的志愿置失效
                --    (注:此动作不能放在 trg_application_pass 里,
                --     MySQL 不允许触发器修改触发它的同一张表)
                UPDATE application
                   SET status = '失效'
                 WHERE student_id = v_student_id
                   AND application_id <> p_application_id
                   AND status IN ('待审','拒绝');

                -- 5) 核心:把本申请置通过
                --    触发器 trg_application_pass 会自动维护 student.advisor_id
                --    和 topic.selected_count / status
                UPDATE application
                   SET status = '通过'
                 WHERE application_id = p_application_id;

                SET p_status_code = 0;
                SET p_status_msg  = '选题确认成功';
                COMMIT;
            END IF;
        END IF;
    END IF;
END$$

DELIMITER ;

-- 存储过程 2: sp_compute_final_grade
--   场景:三项分项成绩齐全后,调用函数 fn_final_grade 算最终成绩并回写
--   既可单学生调用(p_student_id 给定),也可全量刷新(p_student_id 传 NULL)
--   写操作会被触发器 trg_grade_audit 记录到 grade_log
DROP PROCEDURE IF EXISTS sp_compute_final_grade;
DELIMITER $$

CREATE PROCEDURE sp_compute_final_grade(
    IN p_student_id VARCHAR(16),
    OUT p_affected  INT
)
MODIFIES SQL DATA
COMMENT '调用 fn_final_grade 计算并更新最终成绩'
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_affected = -1;
    END;

    START TRANSACTION;

    UPDATE grade
       SET final_score = fn_final_grade(advisor_score, review_score, defense_score),
           calc_time   = NOW()
     WHERE (p_student_id IS NULL OR student_id = p_student_id)
       AND advisor_score IS NOT NULL
       AND review_score  IS NOT NULL
       AND defense_score IS NOT NULL;

    SET p_affected = ROW_COUNT();
    COMMIT;
END$$

DELIMITER ;

-- 存储过程 3: sp_assign_defense
--   场景:管理员一键给"未分组 + 已提交论文"的学生分配答辩组
--         采用轮转(round-robin)算法,均衡每组人数
--   全过程包裹在事务里,中途失败整体回滚
DROP PROCEDURE IF EXISTS sp_assign_defense;
DELIMITER $$

CREATE PROCEDURE sp_assign_defense(
    OUT p_assigned_count INT
)
MODIFIES SQL DATA
COMMENT '轮转分配答辩组(给所有已交论文但未分组的学生)'
BEGIN
    DECLARE v_done           INT DEFAULT 0;
    DECLARE v_student        VARCHAR(16);
    DECLARE v_group_count    INT;
    DECLARE v_idx            INT DEFAULT 0;
    DECLARE v_target_group   INT;

    -- 待分组学生游标:已交论文 & 还没分组
    DECLARE cur CURSOR FOR
        SELECT t.student_id
          FROM thesis t
          LEFT JOIN student_in_group g ON g.student_id = t.student_id
         WHERE g.student_id IS NULL
         ORDER BY t.student_id;

    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = 1;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_assigned_count = -1;
    END;

    START TRANSACTION;

    SET p_assigned_count = 0;
    SELECT COUNT(*) INTO v_group_count FROM defense_group;

    IF v_group_count = 0 THEN
        SET p_assigned_count = 0;
        COMMIT;
    ELSE
        OPEN cur;
        read_loop: LOOP
            FETCH cur INTO v_student;
            IF v_done THEN LEAVE read_loop; END IF;

            -- 轮转:第 idx 个学生分到第 (idx mod 组数) 个答辩组
            SELECT group_id INTO v_target_group
              FROM defense_group
             ORDER BY group_id
             LIMIT 1 OFFSET v_idx;

            INSERT INTO student_in_group (student_id, group_id, defense_order)
            VALUES (v_student, v_target_group, FLOOR(v_idx / v_group_count) + 1);

            SET v_idx = (v_idx + 1) MOD v_group_count;
            SET p_assigned_count = p_assigned_count + 1;
        END LOOP;
        CLOSE cur;

        COMMIT;
    END IF;
END$$

DELIMITER ;

-- 存储过程 4: sp_archive_grades
--   场景:期末归档当届成绩
--     ① 先调用 sp_compute_final_grade 全量刷新最终成绩(确保最新)
--     ② grade.is_archived = TRUE
--     ③ 当届课题状态置为 '已归档'
--   涉及多表写入,全程事务保证一致性。
DROP PROCEDURE IF EXISTS sp_archive_grades;
DELIMITER $$

CREATE PROCEDURE sp_archive_grades(
    IN  p_grade_year SMALLINT,
    OUT p_archived_count INT
)
MODIFIES SQL DATA
COMMENT '一键归档指定届的成绩与课题(事务)'
BEGIN
    DECLARE v_refreshed INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SET p_archived_count = -1;
    END;

    START TRANSACTION;

    -- 1) 全量刷新最终成绩
    CALL sp_compute_final_grade(NULL, v_refreshed);

    -- 2) 归档该届学生的成绩
    UPDATE grade g
       JOIN student s ON s.student_id = g.student_id
       SET g.is_archived = TRUE
     WHERE s.grade_year  = p_grade_year
       AND g.final_score IS NOT NULL;

    SET p_archived_count = ROW_COUNT();

    -- 3) 把该届相关课题(已被该届学生选中)置为"已归档"
    UPDATE topic t
       SET t.status = '已归档'
     WHERE t.topic_id IN (
         SELECT DISTINCT a.topic_id
           FROM application a
           JOIN student s ON s.student_id = a.student_id
          WHERE a.status = '通过'
            AND s.grade_year = p_grade_year
     );

    COMMIT;
END$$

DELIMITER ;

-- 完成提示
SELECT 'procedures created.' AS msg;
