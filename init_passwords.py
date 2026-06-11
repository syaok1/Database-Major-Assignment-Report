"""
一次性脚本:把 seed 阶段所有占位的 password_hash 替换为
对应明文 'test1234' 的真实 bcrypt hash。
跑一次即可。
"""
from app.db import db_cursor
from app.auth import hash_password

DEFAULT_PWD = 'test1234'

def main():
    h = hash_password(DEFAULT_PWD)
    print(f'新密码哈希: {h}')
    with db_cursor() as cur:
        cur.execute("UPDATE teacher SET password_hash=%s", (h,))
        cur.execute("UPDATE student SET password_hash=%s", (h,))
        cur.execute("UPDATE admin   SET password_hash=%s", (h,))
    print('已重置所有教师/学生/管理员的密码为 test1234')

if __name__ == '__main__':
    main()
