--  毕业设计管理系统 - 数据库模式 (Schema)
--  对应:需求分析与概要设计文档 §3 ER 图 / §4 关系模式
--  平台:MySQL 8.0+

DROP DATABASE IF EXISTS thesis_mgmt;
CREATE DATABASE thesis_mgmt
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;
USE thesis_mgmt;

-- 关闭外键检查,方便整段脚本一次性执行(末尾再开启)
SET FOREIGN_KEY_CHECKS = 0;

-- 1. 教师 Teacher
CREATE TABLE teacher (
    teacher_id      VARCHAR(16)  NOT NULL COMMENT '工号',
    name            VARCHAR(32)  NOT NULL COMMENT '姓名',
    gender          ENUM('男','女','其他') DEFAULT '其他',
    title           VARCHAR(32)  DEFAULT NULL COMMENT '职称',
    department      VARCHAR(64)  NOT NULL COMMENT '所属院系',
    research_area   VARCHAR(128) DEFAULT NULL COMMENT '研究方向',
    avatar_path     VARCHAR(255) DEFAULT NULL COMMENT '头像路径(文件管理)',
    email           VARCHAR(64)  NOT NULL,
    password_hash   CHAR(60)     NOT NULL COMMENT 'bcrypt 哈希',
    created_at      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (teacher_id),
    UNIQUE KEY uk_teacher_email (email),
    KEY idx_teacher_dept (department)
) ENGINE=InnoDB COMMENT='教师';

-- 2. 学生 Student
--    与 teacher 的"指导"关系建模为外键 advisor_id (N:1)
CREATE TABLE student (
    student_id      VARCHAR(16)  NOT NULL COMMENT '学号',
    name            VARCHAR(32)  NOT NULL,
    gender          ENUM('男','女','其他') DEFAULT '其他',
    class_name      VARCHAR(32)  DEFAULT NULL COMMENT '班级',
    major           VARCHAR(64)  NOT NULL COMMENT '专业',
    grade_year      SMALLINT     NOT NULL COMMENT '年级,如 2022',
    avatar_path     VARCHAR(255) DEFAULT NULL,
    email           VARCHAR(64)  NOT NULL,
    phone           VARCHAR(16)  DEFAULT NULL,
    password_hash   CHAR(60)     NOT NULL,
    advisor_id      VARCHAR(16)  DEFAULT NULL COMMENT '指导教师工号(选题确认后写入)',
    created_at      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id),
    UNIQUE KEY uk_student_email (email),
    KEY idx_student_advisor (advisor_id),
    KEY idx_student_major   (major, grade_year),
    CONSTRAINT fk_student_advisor
        FOREIGN KEY (advisor_id) REFERENCES teacher(teacher_id)
        ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='学生';

-- 3. 管理员 Admin
CREATE TABLE admin (
    admin_id        INT          NOT NULL AUTO_INCREMENT,
    name            VARCHAR(32)  NOT NULL,
    username        VARCHAR(32)  NOT NULL,
    password_hash   CHAR(60)     NOT NULL,
    created_at      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (admin_id),
    UNIQUE KEY uk_admin_username (username)
) ENGINE=InnoDB COMMENT='管理员';

-- 4. 课题 Topic
CREATE TABLE topic (
    topic_id        INT          NOT NULL AUTO_INCREMENT,
    title           VARCHAR(128) NOT NULL,
    research_area   VARCHAR(64)  NOT NULL,
    description     TEXT,
    difficulty      ENUM('低','中','高') DEFAULT '中',
    capacity        SMALLINT     NOT NULL DEFAULT 1 COMMENT '人数上限',
    selected_count  SMALLINT     NOT NULL DEFAULT 0 COMMENT '已选人数(由事务/触发器维护)',
    status          ENUM('草稿','待审','开放选题','已满','已下架','已归档')
                                 NOT NULL DEFAULT '草稿',
    publish_time    DATETIME     DEFAULT NULL,
    attachment_path VARCHAR(255) DEFAULT NULL COMMENT '课题附件(文件管理)',
    publisher_id    VARCHAR(16)  NOT NULL COMMENT '发布教师工号',
    created_at      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (topic_id),
    KEY idx_topic_publisher (publisher_id),
    KEY idx_topic_status    (status),
    CONSTRAINT fk_topic_publisher
        FOREIGN KEY (publisher_id) REFERENCES teacher(teacher_id)
        ON UPDATE CASCADE,
    CONSTRAINT chk_topic_capacity   CHECK (capacity > 0),
    CONSTRAINT chk_topic_selected   CHECK (selected_count >= 0 AND selected_count <= capacity)
) ENGINE=InnoDB COMMENT='课题';

-- 5. 申请 Application (M:N: student × topic)
CREATE TABLE application (
    application_id  INT          NOT NULL AUTO_INCREMENT,
    student_id      VARCHAR(16)  NOT NULL,
    topic_id        INT          NOT NULL,
    preference_rank TINYINT      NOT NULL DEFAULT 1 COMMENT '志愿序号 1=第一志愿',
    apply_time      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    status          ENUM('待审','通过','拒绝','失效')
                                 NOT NULL DEFAULT '待审',
    PRIMARY KEY (application_id),
    UNIQUE KEY uk_app_student_topic (student_id, topic_id),
    KEY idx_app_topic    (topic_id),
    KEY idx_app_status   (status),
    CONSTRAINT fk_app_student
        FOREIGN KEY (student_id) REFERENCES student(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_app_topic
        FOREIGN KEY (topic_id) REFERENCES topic(topic_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_app_rank CHECK (preference_rank BETWEEN 1 AND 5)
) ENGINE=InnoDB COMMENT='学生选题申请(双向匹配)';

-- 6. 开题报告 OpeningReport (1:1 student)
CREATE TABLE opening_report (
    report_id       INT          NOT NULL AUTO_INCREMENT,
    student_id      VARCHAR(16)  NOT NULL,
    file_path       VARCHAR(255) NOT NULL COMMENT 'PDF 文件路径',
    submit_time     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    review_status   ENUM('待审','通过','需修改')
                                 NOT NULL DEFAULT '待审',
    review_comment  TEXT,
    PRIMARY KEY (report_id),
    UNIQUE KEY uk_opening_student (student_id),
    CONSTRAINT fk_opening_student
        FOREIGN KEY (student_id) REFERENCES student(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='开题报告';

-- 7. 中期检查 MidtermCheck (1:1 student)
CREATE TABLE midterm_check (
    check_id        INT          NOT NULL AUTO_INCREMENT,
    student_id      VARCHAR(16)  NOT NULL,
    form_path       VARCHAR(255) NOT NULL COMMENT '检查表 PDF',
    screenshot_path VARCHAR(255) DEFAULT NULL COMMENT '阶段性成果截图(图片)',
    submit_time     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    grade_level     ENUM('优','良','中','差','不通过') DEFAULT NULL,
    comment_text    TEXT,
    PRIMARY KEY (check_id),
    UNIQUE KEY uk_midterm_student (student_id),
    CONSTRAINT fk_midterm_student
        FOREIGN KEY (student_id) REFERENCES student(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='中期检查';

-- 8. 论文 Thesis (1:1 student)
CREATE TABLE thesis (
    thesis_id           INT          NOT NULL AUTO_INCREMENT,
    student_id          VARCHAR(16)  NOT NULL,
    paper_pdf_path      VARCHAR(255) NOT NULL COMMENT '论文 PDF',
    defense_ppt_path    VARCHAR(255) DEFAULT NULL COMMENT '答辩 PPT',
    plagiarism_report_path VARCHAR(255) DEFAULT NULL COMMENT '查重报告 PDF',
    plagiarism_rate     DECIMAL(5,2) DEFAULT NULL COMMENT '查重率 %',
    submit_time         DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (thesis_id),
    UNIQUE KEY uk_thesis_student (student_id),
    CONSTRAINT fk_thesis_student
        FOREIGN KEY (student_id) REFERENCES student(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_thesis_rate CHECK (plagiarism_rate IS NULL OR (plagiarism_rate BETWEEN 0 AND 100))
) ENGINE=InnoDB COMMENT='毕业论文';

-- 9. 评阅 Review (M:N: teacher × thesis)
CREATE TABLE review (
    review_id       INT          NOT NULL AUTO_INCREMENT,
    thesis_id       INT          NOT NULL,
    reviewer_id     VARCHAR(16)  NOT NULL COMMENT '评阅教师工号',
    review_score    DECIMAL(5,2) DEFAULT NULL,
    review_comment  TEXT,
    review_time     DATETIME     DEFAULT NULL,
    PRIMARY KEY (review_id),
    UNIQUE KEY uk_review_thesis_reviewer (thesis_id, reviewer_id),
    CONSTRAINT fk_review_thesis
        FOREIGN KEY (thesis_id) REFERENCES thesis(thesis_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_review_teacher
        FOREIGN KEY (reviewer_id) REFERENCES teacher(teacher_id)
        ON UPDATE CASCADE,
    CONSTRAINT chk_review_score CHECK (review_score IS NULL OR (review_score BETWEEN 0 AND 100))
) ENGINE=InnoDB COMMENT='论文评阅';

-- 10. 答辩组 DefenseGroup
CREATE TABLE defense_group (
    group_id        INT          NOT NULL AUTO_INCREMENT,
    location        VARCHAR(64)  NOT NULL,
    defense_time    DATETIME     NOT NULL,
    PRIMARY KEY (group_id),
    KEY idx_group_time (defense_time)
) ENGINE=InnoDB COMMENT='答辩组';

-- 11. 答辩组成员 GroupMember (M:N: teacher × defense_group)
CREATE TABLE group_member (
    member_id       INT          NOT NULL AUTO_INCREMENT,
    group_id        INT          NOT NULL,
    teacher_id      VARCHAR(16)  NOT NULL,
    role            ENUM('组长','组员','秘书') NOT NULL DEFAULT '组员',
    PRIMARY KEY (member_id),
    UNIQUE KEY uk_gm_group_teacher (group_id, teacher_id),
    CONSTRAINT fk_gm_group
        FOREIGN KEY (group_id) REFERENCES defense_group(group_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_gm_teacher
        FOREIGN KEY (teacher_id) REFERENCES teacher(teacher_id)
        ON UPDATE CASCADE
) ENGINE=InnoDB COMMENT='答辩组教师成员';

-- 12. 学生-答辩组分配 StudentInGroup (N:1 student → group)
CREATE TABLE student_in_group (
    student_id      VARCHAR(16)  NOT NULL,
    group_id        INT          NOT NULL,
    defense_order   SMALLINT     DEFAULT NULL COMMENT '答辩顺序',
    video_path      VARCHAR(255) DEFAULT NULL COMMENT '答辩视频(视频管理)',
    photo_path      VARCHAR(255) DEFAULT NULL COMMENT '答辩现场照片(图片管理)',
    PRIMARY KEY (student_id),
    KEY idx_sig_group (group_id),
    CONSTRAINT fk_sig_student
        FOREIGN KEY (student_id) REFERENCES student(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_sig_group
        FOREIGN KEY (group_id) REFERENCES defense_group(group_id)
        ON UPDATE CASCADE
) ENGINE=InnoDB COMMENT='学生分组(进入答辩)';

-- 13. 成绩 Grade (1:1 student)
CREATE TABLE grade (
    grade_id        INT          NOT NULL AUTO_INCREMENT,
    student_id      VARCHAR(16)  NOT NULL,
    advisor_score   DECIMAL(5,2) DEFAULT NULL COMMENT '指导教师成绩',
    review_score    DECIMAL(5,2) DEFAULT NULL COMMENT '评阅教师成绩(取 review 表均值)',
    defense_score   DECIMAL(5,2) DEFAULT NULL COMMENT '答辩小组成绩',
    final_score     DECIMAL(5,2) DEFAULT NULL COMMENT '最终成绩(函数加权计算)',
    is_archived     BOOLEAN      NOT NULL DEFAULT FALSE,
    calc_time       DATETIME     DEFAULT NULL,
    PRIMARY KEY (grade_id),
    UNIQUE KEY uk_grade_student (student_id),
    CONSTRAINT fk_grade_student
        FOREIGN KEY (student_id) REFERENCES student(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_grade_advisor CHECK (advisor_score IS NULL OR (advisor_score BETWEEN 0 AND 100)),
    CONSTRAINT chk_grade_review  CHECK (review_score  IS NULL OR (review_score  BETWEEN 0 AND 100)),
    CONSTRAINT chk_grade_defense CHECK (defense_score IS NULL OR (defense_score BETWEEN 0 AND 100)),
    CONSTRAINT chk_grade_final   CHECK (final_score   IS NULL OR (final_score   BETWEEN 0 AND 100))
) ENGINE=InnoDB COMMENT='毕业设计成绩';

-- 14. 成绩流水 GradeLog(由触发器自动写入,审计追溯)
CREATE TABLE grade_log (
    log_id          BIGINT       NOT NULL AUTO_INCREMENT,
    student_id      VARCHAR(16)  NOT NULL,
    score_type      ENUM('advisor','review','defense','final') NOT NULL,
    old_value       DECIMAL(5,2) DEFAULT NULL,
    new_value       DECIMAL(5,2) DEFAULT NULL,
    operator        VARCHAR(32)  DEFAULT NULL COMMENT '操作人(由 SESSION 变量传入)',
    op_time         DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (log_id),
    KEY idx_glog_student (student_id),
    KEY idx_glog_time    (op_time)
) ENGINE=InnoDB COMMENT='成绩流水(触发器写入)';

-- 15. 预警 Warning(中期不通过 / 选题超时未确认等)
CREATE TABLE warning_log (
    warning_id      BIGINT       NOT NULL AUTO_INCREMENT,
    student_id      VARCHAR(16)  NOT NULL,
    warning_type    VARCHAR(32)  NOT NULL COMMENT '如:中期不通过 / 论文未提交',
    detail          VARCHAR(255),
    created_at      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (warning_id),
    KEY idx_warn_student (student_id),
    CONSTRAINT fk_warn_student
        FOREIGN KEY (student_id) REFERENCES student(student_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='预警记录(触发器写入)';

SET FOREIGN_KEY_CHECKS = 1;

-- 完成提示
SELECT 'thesis_mgmt schema created.' AS msg;
