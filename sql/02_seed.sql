--  毕业设计管理系统 - 测试数据 (Seed Data)
--  说明:密码 hash 占位为 bcrypt 的 60 字符示例(对应明文 "test1234")
USE thesis_mgmt;
SET NAMES utf8mb4;

SET @PWD := '$2b$10$abcdefghijklmnopqrstuv1234567890ABCDEFGHIJKLMNOPQRSTU';

-- 教师(10 人,覆盖不同院系/职称)
INSERT INTO teacher (teacher_id, name, gender, title, department, research_area, email, password_hash) VALUES
('T001','张伟','男','教授','计算机学院','数据库系统',         't001@univ.edu', @PWD),
('T002','李娜','女','副教授','计算机学院','机器学习',         't002@univ.edu', @PWD),
('T003','王芳','女','讲师',  '计算机学院','软件工程',         't003@univ.edu', @PWD),
('T004','刘强','男','教授',  '软件学院',  '分布式系统',       't004@univ.edu', @PWD),
('T005','陈静','女','副教授','软件学院',  '人机交互',         't005@univ.edu', @PWD),
('T006','杨洋','男','讲师',  '人工智能学院','计算机视觉',     't006@univ.edu', @PWD),
('T007','赵敏','女','副教授','人工智能学院','自然语言处理',   't007@univ.edu', @PWD),
('T008','周磊','男','教授',  '网络空间安全学院','网络安全',   't008@univ.edu', @PWD),
('T009','吴丹','女','讲师',  '计算机学院','数据可视化',       't009@univ.edu', @PWD),
('T010','钱进','男','副教授','软件学院',  '云计算',           't010@univ.edu', @PWD);

-- 管理员
INSERT INTO admin (name, username, password_hash) VALUES
('教务张老师','admin', @PWD),
('教务李老师','admin2',@PWD);

-- 学生(20 人,2022 级毕业班)
--   advisor_id 暂留 NULL,后续通过"选题确认事务"写入
INSERT INTO student (student_id, name, gender, class_name, major, grade_year, email, phone, password_hash) VALUES
('2022001','孙小明','男','计22-1','计算机科学与技术',2022,'2022001@univ.edu','13800000001',@PWD),
('2022002','林雨','女','计22-1','计算机科学与技术',2022,'2022002@univ.edu','13800000002',@PWD),
('2022003','黄磊','男','计22-1','计算机科学与技术',2022,'2022003@univ.edu','13800000003',@PWD),
('2022004','徐婷','女','计22-2','计算机科学与技术',2022,'2022004@univ.edu','13800000004',@PWD),
('2022005','马涛','男','计22-2','计算机科学与技术',2022,'2022005@univ.edu','13800000005',@PWD),
('2022006','胡雪','女','计22-2','计算机科学与技术',2022,'2022006@univ.edu','13800000006',@PWD),
('2022007','郭俊','男','软22-1','软件工程',         2022,'2022007@univ.edu','13800000007',@PWD),
('2022008','何丽','女','软22-1','软件工程',         2022,'2022008@univ.edu','13800000008',@PWD),
('2022009','高峰','男','软22-1','软件工程',         2022,'2022009@univ.edu','13800000009',@PWD),
('2022010','韩梅','女','软22-2','软件工程',         2022,'2022010@univ.edu','13800000010',@PWD),
('2022011','邓宇','男','软22-2','软件工程',         2022,'2022011@univ.edu','13800000011',@PWD),
('2022012','曹颖','女','软22-2','软件工程',         2022,'2022012@univ.edu','13800000012',@PWD),
('2022013','彭飞','男','智22-1','人工智能',         2022,'2022013@univ.edu','13800000013',@PWD),
('2022014','沈月','女','智22-1','人工智能',         2022,'2022014@univ.edu','13800000014',@PWD),
('2022015','韦凡','男','智22-1','人工智能',         2022,'2022015@univ.edu','13800000015',@PWD),
('2022016','蒋琳','女','智22-2','人工智能',         2022,'2022016@univ.edu','13800000016',@PWD),
('2022017','薛斌','男','智22-2','人工智能',         2022,'2022017@univ.edu','13800000017',@PWD),
('2022018','贾雯','女','安22-1','网络空间安全',     2022,'2022018@univ.edu','13800000018',@PWD),
('2022019','龚强','男','安22-1','网络空间安全',     2022,'2022019@univ.edu','13800000019',@PWD),
('2022020','秦悦','女','安22-1','网络空间安全',     2022,'2022020@univ.edu','13800000020',@PWD);

-- 课题(15 个,状态多样)
INSERT INTO topic (title, research_area, description, difficulty, capacity, status, publish_time, publisher_id) VALUES
('基于 MySQL 的毕业设计管理系统',          '数据库',     '设计并实现一个 B/S 架构的毕业设计管理系统,涵盖选题、过程材料、成绩管理。', '中', 2, '开放选题', NOW(), 'T001'),
('面向高并发场景的分布式日志系统',          '分布式',     '使用 Kafka + Elasticsearch 构建日志收集与检索平台。',       '高', 1, '开放选题', NOW(), 'T004'),
('基于深度学习的图像分类应用',              'CV',         '使用 PyTorch 训练 ResNet,并部署为 Web 服务。',             '中', 2, '开放选题', NOW(), 'T006'),
('中文情感分析与可视化展示',                'NLP',        '使用 BERT 进行细粒度情感分类,前端 D3.js 可视化结果。',     '中', 1, '开放选题', NOW(), 'T007'),
('Web 应用 SQL 注入自动化检测工具',         '网络安全',   '设计扫描器,识别注入点并生成漏洞报告。',                   '高', 1, '开放选题', NOW(), 'T008'),
('微服务监控可视化大屏',                    '可视化',     '使用 Prometheus + Grafana + 自研前端,实现多指标实时监控。', '中', 1, '开放选题', NOW(), 'T009'),
('教学管理系统用户体验改进研究',            '人机交互',   '基于眼动数据分析现有系统,提出改进方案并 A/B 测试。',       '低', 2, '开放选题', NOW(), 'T005'),
('基于云原生的电商订单系统',                '云计算',     'K8s 部署微服务,实现订单/库存/支付模块。',                  '高', 2, '开放选题', NOW(), 'T010'),
('数据库索引自适应调优',                    '数据库',     '基于查询负载动态选择索引策略,在 MySQL 上原型实现。',       '高', 1, '开放选题', NOW(), 'T001'),
('面向小样本场景的图像分类',                'CV',         '研究 few-shot learning 方法在医疗图像数据集上的表现。',     '高', 1, '开放选题', NOW(), 'T006'),
('基于强化学习的游戏 AI',                   'ML',         '在 Atari 环境中训练 DQN/PPO 智能体,并对比性能。',          '高', 1, '开放选题', NOW(), 'T002'),
('企业级日报周报自动汇总系统',              '软件工程',   '集成飞书/钉钉,自动抓取并 LLM 汇总,B/S 架构。',           '中', 2, '开放选题', NOW(), 'T003'),
('基于区块链的电子证书存证',                '安全',       'Hyperledger Fabric 部署,实现毕业证书上链。',              '高', 1, '开放选题', NOW(), 'T008'),
('Serverless 架构下的成本优化研究',         '云计算',     '分析 AWS Lambda 实际负载,提出冷启动优化方案。',           '中', 1, '开放选题', NOW(), 'T010'),
('面向视障用户的网页可访问性增强插件',      '人机交互',   '浏览器插件 + 后端服务,自动改写页面提升可读性。',           '中', 1, '开放选题', NOW(), 'T005');

-- 学生选题申请(部分志愿,体现多对多)
INSERT INTO application (student_id, topic_id, preference_rank, status) VALUES
('2022001', 1, 1, '通过'),     -- 已通过,后面会被事务设置 advisor
('2022001', 9, 2, '失效'),
('2022002', 1, 1, '待审'),
('2022002', 4, 2, '待审'),
('2022003', 2, 1, '通过'),
('2022004', 3, 1, '通过'),
('2022004', 6, 2, '失效'),
('2022005', 5, 1, '待审'),
('2022006', 7, 1, '通过'),
('2022007',12, 1, '通过'),
('2022008', 8, 1, '通过'),
('2022009',11, 1, '通过'),
('2022010', 6, 1, '通过'),
('2022011',12, 1, '通过'),
('2022012', 7, 1, '通过'),
('2022013', 3, 1, '通过'),
('2022014',10, 1, '通过'),
('2022015',11, 2, '拒绝'),
('2022015',14, 1, '通过'),
('2022016', 4, 1, '待审'),
('2022017',10, 2, '失效'),
('2022017',15, 1, '通过'),
('2022018', 5, 2, '失效'),
('2022018',13, 1, '通过'),
('2022019', 8, 2, '通过'),
('2022020',13, 2, '待审');

-- 同步更新:把已通过申请对应学生的 advisor_id 设上
--   生产中这一步由"选题确认事务"完成,seed 阶段直接补
UPDATE student s
   JOIN application a ON a.student_id = s.student_id AND a.status = '通过'
   JOIN topic       t ON t.topic_id   = a.topic_id
   SET s.advisor_id = t.publisher_id;

-- 同步课题 selected_count
UPDATE topic t
   SET selected_count = (
       SELECT COUNT(*) FROM application a
        WHERE a.topic_id = t.topic_id AND a.status = '通过'
   );

-- 过程材料:开题报告 / 中期检查(给一部分学生)
INSERT INTO opening_report (student_id, file_path, review_status, review_comment) VALUES
('2022001','/uploads/opening/2022001.pdf','通过','研究问题清晰,可推进。'),
('2022003','/uploads/opening/2022003.pdf','通过','技术栈合理。'),
('2022004','/uploads/opening/2022004.pdf','通过','数据集已确认。'),
('2022007','/uploads/opening/2022007.pdf','通过','建议补充隐私合规章节。'),
('2022008','/uploads/opening/2022008.pdf','需修改','部署方案细节需补充。'),
('2022009','/uploads/opening/2022009.pdf','通过',NULL),
('2022010','/uploads/opening/2022010.pdf','通过',NULL),
('2022015','/uploads/opening/2022015.pdf','通过',NULL),
('2022017','/uploads/opening/2022017.pdf','通过',NULL);

INSERT INTO midterm_check (student_id, form_path, screenshot_path, grade_level, comment_text) VALUES
('2022001','/uploads/midterm/2022001.pdf','/uploads/midterm/2022001.png','良','进度符合预期。'),
('2022003','/uploads/midterm/2022003.pdf','/uploads/midterm/2022003.png','优','原型已可演示。'),
('2022004','/uploads/midterm/2022004.pdf',NULL,'良','模型准确率待提升。'),
('2022007','/uploads/midterm/2022007.pdf','/uploads/midterm/2022007.png','中','数据采集进度偏慢。'),
('2022009','/uploads/midterm/2022009.pdf',NULL,'不通过','核心算法尚未实现,触发预警。'),
('2022010','/uploads/midterm/2022010.pdf','/uploads/midterm/2022010.png','良',NULL);

-- 论文 + 评阅(给少数已经做完的学生)
INSERT INTO thesis (student_id, paper_pdf_path, defense_ppt_path, plagiarism_report_path, plagiarism_rate) VALUES
('2022001','/uploads/thesis/2022001.pdf','/uploads/thesis/2022001.pptx','/uploads/plag/2022001.pdf', 8.30),
('2022003','/uploads/thesis/2022003.pdf','/uploads/thesis/2022003.pptx','/uploads/plag/2022003.pdf',12.50),
('2022004','/uploads/thesis/2022004.pdf','/uploads/thesis/2022004.pptx','/uploads/plag/2022004.pdf', 5.70);

INSERT INTO review (thesis_id, reviewer_id, review_score, review_comment, review_time) VALUES
(1, 'T009', 88.0, '内容完整,建议讨论章节再展开一些。',     NOW()),
(2, 'T002', 92.0, '工程量大,实验充分。',                     NOW()),
(3, 'T007', 85.0, '模型对比不够全面,但结论可信。',           NOW());

-- 答辩组
INSERT INTO defense_group (location, defense_time) VALUES
('教 3-301','2026-06-15 09:00:00'),
('教 3-302','2026-06-15 09:00:00'),
('教 3-303','2026-06-15 14:00:00');

INSERT INTO group_member (group_id, teacher_id, role) VALUES
(1,'T001','组长'),
(1,'T002','组员'),
(1,'T009','组员'),
(2,'T004','组长'),
(2,'T005','组员'),
(2,'T010','组员'),
(3,'T006','组长'),
(3,'T007','组员'),
(3,'T008','组员');

INSERT INTO student_in_group (student_id, group_id, defense_order, video_path, photo_path) VALUES
('2022001', 1, 1,'/uploads/defense/v2022001.mp4','/uploads/defense/p2022001.jpg'),
('2022003', 1, 2, NULL, NULL),
('2022004', 3, 1, NULL, NULL);

-- 成绩(已答辩学生的初始记录,final_score 留给函数计算)
INSERT INTO grade (student_id, advisor_score, review_score, defense_score) VALUES
('2022001', 90.0, 88.0, 92.0),
('2022003', 95.0, 92.0, 90.0),
('2022004', 87.0, 85.0, 88.0);

-- 完成提示
SELECT 'seed data inserted.' AS msg,
       (SELECT COUNT(*) FROM student)     AS student_count,
       (SELECT COUNT(*) FROM teacher)     AS teacher_count,
       (SELECT COUNT(*) FROM topic)       AS topic_count,
       (SELECT COUNT(*) FROM application) AS application_count;
