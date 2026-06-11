# 毕业设计管理系统 — 数据库部分

> 课程设计 / 数据库实现的第一阶段产物
> 包含建库脚本、测试数据、必备四件套(函数 / 存储过程 / 事务 / 触发器)及完整 demo。

## 文件清单

| 文件 | 作用 | 必备条件 |
|---|---|---|
| `01_schema.sql` | 建库 + 15 张表 + 约束 + 索引 | — |
| `02_seed.sql` | 测试数据(10 师 + 20 生 + 15 题等) | — |
| `03_functions.sql` | 函数 × 2 | **函数** ✅ |
| `04_triggers.sql` | 触发器 × 4 | **触发器** ✅ |
| `05_procedures.sql` | 存储过程 × 4(含选题确认事务) | **存储过程** + **事务** ✅ |
| `06_demo.sql` | 10 段行为演示,可直接作为答辩 demo | — |

四件套必备条件:

- **存储过程**:`sp_confirm_selection`(选题确认,核心事务)、`sp_compute_final_grade`、`sp_assign_defense`、`sp_archive_grades`
- **函数**:`fn_final_grade`、`fn_teacher_workload`
- **事务**:封装在 `sp_confirm_selection` / `sp_archive_grades` / `sp_assign_defense` 中,含 `START TRANSACTION` / `COMMIT` / `ROLLBACK` / `EXIT HANDLER` / `SELECT ... FOR UPDATE` 行锁
- **触发器**:`trg_grade_audit`(成绩流水审计)、`trg_midterm_warning_ins/upd`(预警自动入库)、`trg_application_pass`(选题级联)

文件管理(图片/视频/文件):所有 `*_path` 字段(头像、附件、报告 PDF、答辩视频等)都已就位,后端只存路径,文件本体走文件系统/对象存储。

## 运行方法

### MySQL 8 / MariaDB 10 通用

```bash
# 1) 进入 MySQL
mysql -u root -p

# 2) 按顺序执行
source 01_schema.sql
source 02_seed.sql
source 03_functions.sql
source 04_triggers.sql
source 05_procedures.sql

# 3)(可选)运行 demo
source 06_demo.sql
```

或者命令行一键:

```bash
for f in 01_schema.sql 02_seed.sql 03_functions.sql 04_triggers.sql 05_procedures.sql; do
  mysql -u root -p < $f
done
```

### MySQL Workbench

`File → Open SQL Script` 依次打开 01–05,每个文件 `Ctrl+Shift+Enter` 执行即可。

## 设计要点(答辩可讲)

1. **3NF**:每张表非主属性都完全函数依赖于主键,无传递依赖。多对多关系(`application` / `review` / `group_member`)拆为独立表。
2. **并发安全**:`sp_confirm_selection` 用 `SELECT ... FOR UPDATE` 行锁锁住课题行,杜绝两个教师同时点击通过导致 `selected_count` 超出 `capacity`。
3. **职责分离**:
   - 触发器只做"无法被绕过的不变量"(advisor_id 同步、selected_count 维护、流水审计、预警)
   - 存储过程做"业务流程"(校验 → 决策 → 多步原子更新)
   - 函数做"纯计算"(成绩加权、工作量统计)
4. **NULL-safe 比较**:触发器中用 `<=>` 而非 `=`,精确捕获 `NULL → 值` 的变化。
5. **触发器自更新限制**:MySQL 不允许触发器更新触发它的同一张表,这就是为什么"其他志愿置失效"放在存储过程而不是触发器里 —— 这是工程上踩过的真实坑,答辩可主动讲。

## 默认密码

测试账号统一密码哈希(对应明文 `test1234`)是 bcrypt 占位串,生产环境注册时由后端动态生成。

## 下一步

- 后端 API(Flask/Express)
- 前端界面(学生/教师/管理员三套入口)
- 文件上传接口
- 联调 + 截图 + 报告整合
