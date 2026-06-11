--  毕业设计管理系统 - 函数 (Functions)
--  必备条件:函数 
USE thesis_mgmt;
SET NAMES utf8mb4;

-- 函数 1: fn_final_grade
--   计算最终成绩:指导成绩 × 30% + 评阅成绩 × 30% + 答辩成绩 × 40%
--   权重可在此集中维护,便于学校政策变更
--   任一分项为 NULL 直接返回 NULL,避免错误归档
DROP FUNCTION IF EXISTS fn_final_grade;
DELIMITER $$

CREATE FUNCTION fn_final_grade(
    p_advisor DECIMAL(5,2),
    p_review  DECIMAL(5,2),
    p_defense DECIMAL(5,2)
)
RETURNS DECIMAL(5,2)
DETERMINISTIC
READS SQL DATA
COMMENT '按权重 30/30/40 计算最终成绩'
BEGIN
    IF p_advisor IS NULL OR p_review IS NULL OR p_defense IS NULL THEN
        RETURN NULL;
    END IF;
    RETURN ROUND(p_advisor * 0.30 + p_review * 0.30 + p_defense * 0.40, 2);
END$$

DELIMITER ;

-- 函数 2: fn_teacher_workload
--   统计一位教师的"指导 + 评阅 + 答辩参与"总工作量(学生数)
--   用于统计页面与导师上限校验
DROP FUNCTION IF EXISTS fn_teacher_workload;
DELIMITER $$

CREATE FUNCTION fn_teacher_workload(p_teacher_id VARCHAR(16))
RETURNS INT
READS SQL DATA
COMMENT '教师工作量:指导学生数 + 评阅论文数 + 参与答辩组数'
BEGIN
    DECLARE v_advise INT DEFAULT 0;
    DECLARE v_review INT DEFAULT 0;
    DECLARE v_group  INT DEFAULT 0;

    SELECT COUNT(*) INTO v_advise FROM student
        WHERE advisor_id = p_teacher_id;

    SELECT COUNT(*) INTO v_review FROM review
        WHERE reviewer_id = p_teacher_id;

    SELECT COUNT(*) INTO v_group  FROM group_member
        WHERE teacher_id  = p_teacher_id;

    RETURN v_advise + v_review + v_group;
END$$

DELIMITER ;

-- 完成提示
SELECT 'functions created.' AS msg;
