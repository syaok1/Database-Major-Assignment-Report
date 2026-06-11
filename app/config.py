"""
应用配置
"""
import os

class Config:
    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-prod')

    # MySQL / MariaDB 连接
    # 优先用 TCP(host+port);本机调试也支持 unix_socket
    DB_HOST     = os.environ.get('DB_HOST', '127.0.0.1')
    DB_PORT     = int(os.environ.get('DB_PORT', 3306))
    DB_USER     = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
    DB_NAME     = os.environ.get('DB_NAME', 'thesis_mgmt')
    DB_SOCKET   = os.environ.get('DB_SOCKET')  # 设了就用 socket,否则用 TCP

    # 文件上传
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER',
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads'))
    MAX_CONTENT_LENGTH = 64 * 1024 * 1024  # 64 MB

    # 文件类型允许列表(用扩展名校验)
    ALLOWED_IMAGE_EXT = {'png','jpg','jpeg','gif','webp'}
    ALLOWED_DOC_EXT   = {'pdf','doc','docx','pptx','ppt'}
    ALLOWED_VIDEO_EXT = {'mp4','mov','webm'}
