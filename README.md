# 毕业设计管理系统

数据库系统及应用课程设计 — 工程实现

## 当前进度

- 需求分析与概要设计(`docs/` 见早期产物)
- 数据库 Schema(11 个核心表 + 4 个辅助表,15 张表)
- 必备四件套:存储过程 × 4、函数 × 2、事务、触发器 × 4
- 测试数据(10 教师 + 20 学生 + 15 课题 + 26 申请)
- **第 1 阶段 — 最小可演示闭环**:
  - 三种角色登录(学生 / 教师 / 管理员)
  - 学生:浏览课题广场 → 申请课题 → 查看状态
  - 教师:发布课题 → 审核申请(调用存储过程 `sp_confirm_selection`,事务保证一致性)
  - 管理员:系统概览统计
- **第 2 阶段(A+B) — 过程材料模块**:
  - 学生:上传开题报告(PDF/Word)、上传中期检查表 + 阶段成果截图
  - 教师:审阅开题报告、评定中期检查
  - **触发器 `trg_midterm_warning` 自动入预警**(中期评定为"不通过"时无需后端调用)
  - 通用文件上传模块(扩展名白名单 + 文件名安全重写)
- **第 3 阶段(C) — 论文 + 评阅模块**:
  - 学生:上传论文 PDF + 答辩 PPT + 查重报告 + 查重率
  - 管理员:为每篇论文分配多位评阅教师(M:N,自动避开指导教师)
  - 评阅教师:阅读论文 → 录入评阅成绩 + 意见
  - 多评阅人均值自动写入 `grade.review_score`
  - **触发器 `trg_grade_audit` 自动写流水**,operator 字段精确到评阅教师
- **第 4 阶段(D+E) — 答辩 + 成绩 + 归档**(数据库四件套全部联动):
  - 管理员:答辩组 CRUD、组员管理、**一键调用 `sp_assign_defense` 轮转分配学生**
  - 指导教师:录入指导成绩(operator=`advisor_<工号>` 入流水)
  - 答辩组成员:录入答辩成绩、**上传现场视频和照片(多媒体管理)**
  - 三项成绩齐全后自动调用 **`sp_compute_final_grade` + 函数 `fn_final_grade`** 按 30/30/40 加权
  - 学生成绩单页:四张分项卡 + 评阅明细 + 答辩信息 + 公式展示
  - 管理员一键调用 **`sp_archive_grades`** 归档(事务保证多表一致性)
- **第 5 阶段(G+H) — 统计与个人资料**(收尾):
  - 管理员统计大盘:成绩分布、查重率分布、专业完成率、难度利用率、**教师工作量榜单(调用函数 `fn_teacher_workload`)**、成绩流水审计、预警记录
  - 教师"我的工作量"页:总量 + 指导/评阅/答辩组三个明细
  - 学生 / 教师个人资料页:**头像上传(图片管理)**、基本信息更新、bcrypt 修改密码
  - 学生/教师 dashboard 显示头像

## 目录结构

```
project/
├── app/
│   ├── __init__.py        # Flask 工厂
│   ├── config.py          # 配置(可用环境变量覆盖)
│   ├── db.py              # PyMySQL 连接池 + db_cursor + call_proc
│   ├── auth.py            # bcrypt 密码 + 登录/角色装饰器
│   ├── routes/
│   │   ├── auth_routes.py
│   │   ├── main_routes.py
│   │   └── topic_routes.py
│   ├── templates/         # Jinja2 + Bootstrap 5
│   └── static/vendor/     # 本地 Bootstrap CSS/JS/Icons(无需联网)
├── sql/                   # 数据库脚本(运行顺序 01→05;06 为 demo)
├── uploads/               # 文件存储目录(头像/PDF/视频)
├── screenshots/           # 运行截图(可放进答辩 PPT)
├── e2e_test.py            # 端到端测试脚本
├── init_passwords.py      # 一次性脚本:重置 seed 用户密码
├── requirements.txt
└── run.py
```

## 本地运行步骤

### 1) 装 MySQL(或 MariaDB) + Python 3.10+

确保 MySQL 8.0+ 或 MariaDB 10+ 已启动并能登录。

### 2) 建库 + 灌数据

```bash
cd sql/
mysql -u root -p < 01_schema.sql
mysql -u root -p < 02_seed.sql
mysql -u root -p < 03_functions.sql
mysql -u root -p < 04_triggers.sql
mysql -u root -p < 05_procedures.sql
```

### 3) 装 Python 依赖

```bash
cd ..
pip install -r requirements.txt
```

### 4) 配置数据库连接(环境变量)

```bash
# Linux/macOS
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_USER=root
export DB_PASSWORD=你的密码
export DB_NAME=thesis_mgmt
```

Windows PowerShell:
```powershell
$env:DB_USER = "root"
$env:DB_PASSWORD = "你的密码"
$env:DB_NAME    = "thesis_mgmt"
```

### 5) 重置 seed 用户密码

`02_seed.sql` 灌入的 `password_hash` 是占位字符串(无法验证)。第一次跑前执行:

```bash
python init_passwords.py
```

执行完所有 seed 用户的密码都是 `test1234`。

### 6) 启动 Flask

```bash
python run.py
```

浏览器打开 http://127.0.0.1:5000

## 测试账号

| 角色 | 账号 | 密码 |
|---|---|---|
| 学生 | 2022001 (孙小明) | test1234 |
| 教师 | T001 (张伟) | test1234 |
| 管理员 | admin | test1234 |

## 端到端测试

`e2e_test.py` 模拟"学生申请 → 教师审核"的完整链路,跑通后会输出 18 。在 Flask 服务运行时执行:

```bash
python e2e_test.py
```

## 已实现路由

| 路径 | 角色 | 功能 |
|---|---|---|
| `/auth/login` `/auth/logout` | 公开 | 登录/注销 |
| `/dashboard/student` | 学生 | 我的信息 + 选题申请记录 |
| `/dashboard/teacher` | 教师 | 我的信息 + 待审申请 + 我的课题 + 我指导的学生 |
| `/dashboard/admin` | 管理员 | 系统统计概览 |
| `/topic/` | 所有 | 课题广场(关键词+方向筛选) |
| `/topic/<id>` | 所有 | 课题详情;学生可看到申请按钮 |
| `/topic/<id>/apply` | 学生 | 提交申请 |
| `/topic/applications/<id>/approve` | 教师 | **通过申请(调用存储过程 sp_confirm_selection)** |
| `/topic/applications/<id>/reject` | 教师 | 拒绝申请 |
| `/topic/new` | 教师 | 发布新课题 |
| `/opening/my` | 学生 | 我的开题报告(查看 + 上传) |
| `/opening/upload` | 学生 | 提交开题 PDF |
| `/opening/review` | 教师 | 审阅我指导学生的开题报告 |
| `/opening/review/<id>` | 教师 | 提交审核(通过 / 需修改) |
| `/opening/file/<...>` | 登录 | 下载开题报告 |
| `/midterm/my` | 学生 | 我的中期检查 |
| `/midterm/upload` | 学生 | 上传检查表 + 截图 |
| `/midterm/review` | 教师 | 评定中期等级(触发器自动入预警) |
| `/midterm/file/<...>` | 登录 | 下载中期材料 |
| `/thesis/my` | 学生 | 我的论文(查看 + 提交) |
| `/thesis/upload` | 学生 | 上传论文 + PPT + 查重报告 |
| `/thesis/admin/list` | 管理员 | 所有论文列表 |
| `/thesis/admin/<id>/assign` | 管理员 | 分配评阅教师 |
| `/thesis/review` | 教师 | 我的评阅任务列表 |
| `/thesis/review/<id>` | 教师 | **提交评阅成绩(触发 grade_audit)** |
| `/thesis/file/<...>` | 登录 | 下载论文/PPT/查重报告 |
| `/defense/admin/groups` | 管理员 | 答辩组列表 |
| `/defense/admin/groups/new` | 管理员 | 新建答辩组 |
| `/defense/admin/groups/<id>` | 管理员 | 答辩组详情(组员+学生) |
| `/defense/admin/auto-assign` | 管理员 | **调用 sp_assign_defense 自动分配** |
| `/defense/admin/archive` | 管理员 | **调用 sp_archive_grades 归档** |
| `/defense/advisor-grade` | 教师 | 录入指导成绩(触 grade_audit) |
| `/defense/defense-grade` | 教师 | 录入答辩成绩(触发 sp_compute_final_grade) |
| `/defense/defense-media/<sid>` | 教师 | 上传答辩视频/照片 |
| `/defense/my-grade` | 学生 | 我的成绩单(分项+最终+公式) |
| `/defense/file/<...>` | 登录 | 下载答辩视频/照片 |
| `/stats/admin` | 管理员 | 统计大盘(成绩/查重/工作量/审计/预警) |
| `/stats/teacher` | 教师 | 我的工作量(用 fn_teacher_workload) |
| `/account/profile` | 学生/教师 | 个人资料(查看+修改) |
| `/account/avatar` | 学生/教师 | 上传头像 |
| `/account/password` | 学生/教师 | 修改密码(bcrypt) |
| `/account/avatar/<...>` | 登录 | 下载/显示头像 |

## 阶段完成度

- **A. 开题报告**(PDF 上传 + 教师审核)
- **B. 中期检查**(PDF + 截图 + 评定,触发器自动入预警)
- **C. 论文 + 评阅**(论文/答辩 PPT/查重报告上传,管理员分配评阅人,M:N 关系)
- **D. 答辩组分配**(调用存储过程 `sp_assign_defense`)
- **E. 成绩录入与查看**(指导/答辩成绩录入,函数 `fn_final_grade` 算最终成绩)
- **F. 归档**(调用存储过程 `sp_archive_grades`)
- **G. 统计页面**(选题率 / 通过率 / 教师工作量 `fn_teacher_workload`)
- **H. 头像上传 + 个人资料**

**全部功能已实现,100+ 项端到端断言通过。**

## 要点

- **架构**:B/S 三层(Bootstrap UI / Flask / MySQL),解释清楚每一层的职责。
- **必备条件四件套**:每个对象在系统里都有具体的调用入口,不是空摆设。
  - 函数 `fn_final_grade` → 成绩计算
  - 存储过程 `sp_confirm_selection` → 选题确认按钮
  - 触发器 `trg_grade_audit` → 成绩流水审计
  - 事务 → 选题确认时的并发安全(`FOR UPDATE` 行锁)
- **设计权衡**:踩过的 MySQL 限制(触发器不能更新自身表 ERROR 1442)直接成为答辩亮点。
- **3NF**:关系模式逐个论证非主属性的完全函数依赖。
