"""
配置文件 - 智能错题分析助手
"""

import os
from pathlib import Path

# 基础路径
BASE_DIR = Path(__file__).parent

# Flask配置
class Config:
    # Flask配置
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    UPLOAD_FOLDER = BASE_DIR / 'static' / 'uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    
    # 允许上传的文件扩展名
    ALLOWED_EXTENSIONS = {
        'images': {'png', 'jpg', 'jpeg', 'gif'},
        'documents': {'pdf', 'doc', 'docx'},
        'text': {'txt'}
    }
    
    # 数据库配置
    DATABASE_PATH = BASE_DIR / 'data' / 'database.db'
    
    # AI配置
    QWEN_API_KEY = os.environ.get('QWEN_API_KEY') or ''
    QWEN_API_BASE = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    QWEN_MODEL = 'qwen3-vl-flash'
    
    # 知识库路径
    KNOWLEDGE_DIR = BASE_DIR / 'knowledge'
    
    # 学科-教材文件映射表
    # 格式: {'学科名称': ['教材文件1.md', '教材文件2.md', ...]}
    SUBJECT_TEXTBOOKS = {
        '化学': ['MinerU_markdown_鲁科版_选必3_2046824535412764672.md'],
        "物理": ["MinerU_markdown_物理必修3_2061018992584962048.md", "MinerU_markdown_物理选修1_2061018957256335360.md"]
    }

# 创建必要目录
def create_directories():
    """创建必要的目录结构"""
    directories = [
        Config.UPLOAD_FOLDER,
        Config.KNOWLEDGE_DIR,
        BASE_DIR / 'data'
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)

# 初始化配置
config = Config()