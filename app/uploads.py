"""
文件上传通用工具

策略(对应需求文档 §5.5):
  - 文件本体存到服务器文件系统 (UPLOAD_FOLDER)
  - 数据库表只存路径(相对路径,便于迁移)
  - 文件名重写为 "{prefix}_{用户ID}_{时间戳}.{ext}",避免冲突 + 防止恶意文件名
  - 用扩展名白名单校验类型(简单可靠;严苛场景可再加 MIME 检测)
"""
import os
import time
import re
from werkzeug.utils import secure_filename
from .config import Config


def _ext(filename: str) -> str:
    if not filename or '.' not in filename:
        return ''
    return filename.rsplit('.', 1)[1].lower()


def is_allowed(filename: str, kinds=('doc',)) -> bool:
    """kinds 可包含 'image' / 'doc' / 'video'"""
    ext = _ext(filename)
    if not ext:
        return False
    allowed = set()
    if 'image' in kinds: allowed |= Config.ALLOWED_IMAGE_EXT
    if 'doc'   in kinds: allowed |= Config.ALLOWED_DOC_EXT
    if 'video' in kinds: allowed |= Config.ALLOWED_VIDEO_EXT
    return ext in allowed


def save_upload(file_storage, subdir: str, prefix: str, owner_id: str,
                kinds=('doc',)):
    """
    保存上传文件,返回相对路径(写入数据库的值);失败抛 ValueError
    file_storage: werkzeug FileStorage 对象 (request.files['xxx'])
    subdir:      uploads/{subdir}/ 子目录,如 'opening'/'midterm'
    prefix:      文件名前缀,如 'opening'/'midterm_form'
    owner_id:    所属用户 ID,会拼进文件名
    """
    if not file_storage or not file_storage.filename:
        raise ValueError('未选择文件')

    original = file_storage.filename
    if not is_allowed(original, kinds):
        raise ValueError(f'不支持的文件类型:{_ext(original) or "(无扩展名)"}')

    ext = _ext(original)
    # 防注入:owner_id 只允许字母数字
    safe_owner = re.sub(r'[^a-zA-Z0-9]', '', str(owner_id)) or 'anon'
    ts = int(time.time() * 1000)
    new_name = f'{prefix}_{safe_owner}_{ts}.{ext}'

    target_dir = os.path.join(Config.UPLOAD_FOLDER, subdir)
    os.makedirs(target_dir, exist_ok=True)
    target_path = os.path.join(target_dir, secure_filename(new_name))

    file_storage.save(target_path)

    # 写库的相对路径(便于迁移)
    rel = f'/uploads/{subdir}/{secure_filename(new_name)}'
    return rel


def abs_path_of(rel: str) -> str:
    """把数据库里的相对路径 (/uploads/xxx) 翻译成本地绝对路径"""
    if not rel:
        return None
    # 去掉前导 /uploads/
    if rel.startswith('/uploads/'):
        rel = rel[len('/uploads/'):]
    return os.path.join(Config.UPLOAD_FOLDER, rel)
