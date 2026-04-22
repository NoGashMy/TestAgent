"""
智能错题分析助手 - Flask主应用
所有后端逻辑集中在此文件

重构版本特点：
1. 提取全局常量，提高代码可读性
2. 增加获取会话材料信息的API接口
3. 删除冗余代码，优化数据库操作
4. 增加详细注释，便于维护
"""

import os
import re
import json
import sqlite3
import logging
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_from_directory
import requests
from werkzeug.utils import secure_filename

from config import config, create_directories

# ==================== 日志配置 ====================

def setup_logging():
    """配置日志系统"""
    log_dir = Path(__file__).parent / 'log'
    log_dir.mkdir(exist_ok=True)
    
    log_file = log_dir / f"test_agent_{datetime.now().strftime('%Y%m%d')}.log"
    
    # 配置根日志记录器
    logger = logging.getLogger('test_agent')
    logger.setLevel(logging.INFO)
    
    # 清除已有的处理器
    logger.handlers.clear()
    
    # 文件处理器
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)
    
    # 控制台处理器（仅INFO级别）
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(console_formatter)
    
    # 添加处理器
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger

# 创建应用日志记录器
logger = setup_logging()

# 禁用Flask和Werkzeug的默认日志（防止它们写入我们的日志文件）
logging.getLogger('werkzeug').setLevel(logging.WARNING)
logging.getLogger('flask').setLevel(logging.WARNING)

# ==================== 全局常量定义 ====================

# API响应消息常量
API_MESSAGES = {
    # 成功消息
    'UPLOAD_SUCCESS': '文件上传成功',
    'CHAT_SUCCESS': '对话成功',
    'REPORT_GENERATE_SUCCESS': '报告生成成功',
    'SESSION_LIST_SUCCESS': '获取会话列表成功',
    'REPORT_LIST_SUCCESS': '获取报告列表成功',
    'REPORT_DETAIL_SUCCESS': '获取报告详情成功',
    'SESSION_MESSAGES_SUCCESS': '获取会话消息成功',
    'SESSION_MATERIALS_SUCCESS': '获取会话材料成功',
    'SESSION_DELETE_SUCCESS': '删除会话成功',
    'SESSION_RENAME_SUCCESS': '重命名会话成功',
    'REPORT_DELETE_SUCCESS': '删除报告成功',
    
    # 错误消息模板
    'MISSING_PARAMS': '缺少必要参数',
    'SESSION_NOT_FOUND': '会话不存在',
    'REPORT_NOT_FOUND': '报告不存在',
    'DELETE_FAILED': '删除失败: {}',
    'RENAME_FAILED': '重命名失败: {}',
    'UPLOAD_FAILED': '上传失败: {}',
    'CHAT_FAILED': '对话失败: {}',
    'REPORT_GENERATE_FAILED': '报告生成失败: {}',
    'SESSION_LIST_FAILED': '获取会话列表失败: {}',
    'REPORT_LIST_FAILED': '获取报告列表失败: {}',
    'REPORT_DETAIL_FAILED': '获取报告详情失败: {}',
    'SESSION_MESSAGES_FAILED': '获取会话消息失败: {}',
    'SESSION_MATERIALS_FAILED': '获取会话材料失败: {}',
}

# AI提示词常量
AI_PROMPTS = {
    'SYSTEM': """你是一个智能错题分析助手，专门帮助中学生分析错题。
你的任务是根据学生上传的试卷、答题卡和答题情况，分析错题原因，定位知识点，提供改进建议。
请用专业但友好的语言回答，帮助学生学习进步。""",
    
    'INITIAL': """您好！我是智能错题分析助手。我已经收到您上传的材料，可以开始分析您的错题了。

您可以向我提问关于错题的任何问题，比如：
• 这道题为什么错了？
• 相关的知识点是什么？
• 如何避免类似的错误？
• 请给我一些学习建议。""",
    
    'REPORT': """请基于以下对话历史，生成一份结构化的错题分析报告。报告应包括以下四个部分：

1. 知识点分析：分析错题涉及的核心知识点
2. 错因分析：分析出错的具体原因
3. 改进建议：提供针对性的学习建议
4. 对话摘要：总结对话中的关键点

报告的格式必须严格遵守以下结构：

# 知识点分析
（在这里详细分析错题涉及的知识点，解释相关概念和原理）

# 错因分析
（在这里分析学生出错的具体原因，基于学生与智能体的对话生成）

# 改进建议
（在这里提供针对性的学习建议，帮助学生改进，必须给出可执行的，具体的建议）

# 对话摘要
（在这里总结对话中的关键点，突出重要信息，可以摘抄部分对话原文，但不能将整个对话照抄）

必须严格按照上述格式生成报告，确保每个部分内容清晰明确。

请用专业但易懂的语言撰写报告，适合中学生理解。""",
}

# 文件类型映射
FILE_TYPE_CONFIG = {
    'paper': ['documents', 'images'],
    'answer_sheet': ['images'],
    'answer_info': ['images', 'text']
}

# 报告章节名称
REPORT_SECTIONS = {
    'knowledge_analysis': '知识点分析',
    'error_analysis': '错因分析',
    'improvement_suggestions': '改进建议',
    'conversation_summary': '对话摘要'
}

# ==================== Flask应用初始化 ====================

app = Flask(__name__)
app.config.from_object(config)
app.config['SECRET_KEY'] = config.SECRET_KEY

# 创建必要目录
create_directories()

# ==================== 数据库工具函数 ====================

def get_db_connection():
    """获取数据库连接"""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化数据库"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 创建会话表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            subject TEXT DEFAULT '全部',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            paper_file TEXT,
            answer_sheet_file TEXT,
            answer_info TEXT
        )
    ''')
    
    # 创建消息表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions (id)
        )
    ''')
    
    # 创建报告表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            knowledge_analysis TEXT,
            error_analysis TEXT,
            improvement_suggestions TEXT,
            conversation_summary TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions (id)
        )
    ''')
    
    conn.commit()
    conn.close()

# ==================== 文件处理工具函数 ====================

def allowed_file(filename, file_type='images'):
    """检查文件扩展名是否允许"""
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in config.ALLOWED_EXTENSIONS.get(file_type, set())

def save_file(file, file_type):
    """保存上传的文件到指定目录"""
    if not file or file.filename == '':
        return None
    
    # 根据文件类型确定允许的扩展名
    allowed_types = FILE_TYPE_CONFIG.get(file_type, [])
    
    for allowed_type in allowed_types:
        if allowed_file(file.filename, allowed_type):
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = secure_filename(f"{file_type}_{timestamp}_{file.filename}")
            filepath = config.UPLOAD_FOLDER / filename
            file.save(filepath)
            return filename
    
    return None

# ==================== 文件内容提取工具函数 ====================

def extract_pdf_text(filepath):
    """提取PDF文件中的文本内容"""
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(filepath)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n\n"
        logger.info(f"PDF文件提取成功: {filepath}, 提取字符数: {len(text)}")
        return text.strip()
    except Exception as e:
        logger.error(f"PDF提取失败: {e}")
        return ""

def read_text_file(filepath):
    """读取文本文件内容"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            logger.info(f"文本文件读取成功: {filepath}, 字符数: {len(content)}")
            return content
    except Exception as e:
        logger.error(f"文本文件读取失败: {e}")
        return ""

def get_session_materials_content(session_id):
    """获取会话材料内容（文本形式）"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT paper_file, answer_sheet_file, answer_info
            FROM sessions WHERE id = ?
        ''', (session_id,))
        
        session_data = cursor.fetchone()
        conn.close()
        
        if not session_data:
            logger.warning(f"获取会话材料内容失败: 会话不存在 - {session_id}")
            return None
        
        materials_content = {
            'paper': '',
            'answer_sheet': '',
            'answer_info': ''
        }
        
        # 处理试卷文件
        if session_data['paper_file']:
            paper_path = config.UPLOAD_FOLDER / session_data['paper_file']
            if paper_path.exists():
                if paper_path.suffix.lower() == '.pdf':
                    materials_content['paper'] = extract_pdf_text(paper_path)
                elif paper_path.suffix.lower() == '.txt':
                    materials_content['paper'] = read_text_file(paper_path)
                else:
                    logger.info(f"试卷文件为图片格式，将在多模态中处理: {paper_path}")
                # 图片文件将在多模态消息中处理
            else:
                logger.warning(f"试卷文件不存在: {paper_path}")
        
        # 处理答题情况
        if session_data['answer_info']:
            if session_data['answer_info'].startswith('answer_info_'):
                answer_info_path = config.UPLOAD_FOLDER / session_data['answer_info']
                if answer_info_path.exists():
                    if answer_info_path.suffix.lower() == '.txt':
                        materials_content['answer_info'] = read_text_file(answer_info_path)
                    else:
                        logger.info(f"答题情况文件为图片格式，将在多模态中处理: {answer_info_path}")
                else:
                    logger.warning(f"答题情况文件不存在: {answer_info_path}")
            else:
                # 直接文本
                materials_content['answer_info'] = session_data['answer_info']
                logger.info(f"答题情况为文本输入，字符数: {len(materials_content['answer_info'])}")
        
        logger.info(f"成功获取会话材料内容: session_id={session_id}, paper_exists={bool(materials_content['paper'])}, answer_info_exists={bool(materials_content['answer_info'])}")
        return materials_content
        
    except Exception as e:
        logger.error(f"获取会话材料内容失败: {e}")
        return None

# ==================== AI服务工具函数 ====================

def should_include_textbook(message):
    """判断是否需要调取教材内容 - 基于关键词检测"""
    keywords = ['教材', '教科书', '知识点']
    message_lower = message.lower()
    return any(keyword in message_lower for keyword in keywords)

def load_textbook_content(subject):
    """加载指定学科的教材内容"""
    try:
        if subject == '全部':
            # 加载所有学科的教材
            all_content = []
            for subject_name, textbook_files in config.SUBJECT_TEXTBOOKS.items():
                for textbook_file in textbook_files:
                    textbook_path = config.KNOWLEDGE_DIR / textbook_file
                    if textbook_path.exists():
                        content = read_text_file(textbook_path)
                        all_content.append(f"=== {subject_name}教材内容 ===\n{content}")
                    else:
                        logger.warning(f"教材文件不存在: {textbook_path}")
            
            if all_content:
                return "\n\n".join(all_content)
            else:
                logger.warning("未找到任何教材内容")
                return ""
        elif subject in config.SUBJECT_TEXTBOOKS:
            # 加载指定学科的教材
            textbook_contents = []
            for textbook_file in config.SUBJECT_TEXTBOOKS[subject]:
                textbook_path = config.KNOWLEDGE_DIR / textbook_file
                if textbook_path.exists():
                    content = read_text_file(textbook_path)
                    textbook_contents.append(content)
                    logger.info(f"加载教材文件: {textbook_path}, 字符数: {len(content)}")
                else:
                    logger.warning(f"教材文件不存在: {textbook_path}")
            
            if textbook_contents:
                return "\n\n".join(textbook_contents)
            else:
                logger.warning(f"未找到{subject}学科的教材内容")
                return ""
        else:
            logger.warning(f"未知学科: {subject}")
            return ""
    except Exception as e:
        logger.error(f"加载教材内容失败: {e}")
        return ""

def get_session_subject(session_id):
    """获取会话的学科信息"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT subject FROM sessions WHERE id = ?', (session_id,))
        result = cursor.fetchone()
        conn.close()
        
        if result and result['subject']:
            return result['subject']
        else:
            logger.info(f"会话{session_id}未设置学科，使用默认值'全部'")
            return '全部'
    except Exception as e:
        logger.error(f"获取会话学科失败: {e}")
        return '全部'

def call_qwen_api(messages, images=None):
    """调用Qwen-VL-Max API进行对话分析，支持多模态输入"""
    if not config.QWEN_API_KEY:
        # 如果没有API密钥，返回模拟响应
        logger.info("使用模拟AI回复: 未配置API密钥")
        return "这是模拟的AI回复。要使用真实的AI分析，请在配置文件中设置QWEN_API_KEY。"

    try:
        headers = {
            'Authorization': f'Bearer {config.QWEN_API_KEY}',
            'Content-Type': 'application/json'
        }
        
        # 构建消息，支持多模态
        api_messages = []
        for msg in messages:
            if images and msg.get('role') == 'user':
                # 用户消息可能包含图片
                user_message = {
                    'role': 'user',
                    'content': []
                }
                # 添加文本内容
                if msg.get('content'):
                    user_message['content'].append({
                        'type': 'text',
                        'text': msg['content']
                    })
                # 添加图片内容
                for image_data in images:
                    user_message['content'].append({
                        'type': 'image_url',
                        'image_url': {
                            'url': image_data
                        }
                    })
                api_messages.append(user_message)
            else:
                api_messages.append(msg)
        
        data = {
            'model': config.QWEN_MODEL,
            'messages': api_messages
        }
        
        # 记录发送到API的消息结构
        logger.info(f"调用Qwen-VL-Max API: model={config.QWEN_MODEL}, 消息数量={len(api_messages)}")
        for i, msg in enumerate(api_messages):
            logger.info(f"消息{i}: role={msg.get('role')}, 内容类型={'多模态' if isinstance(msg.get('content'), list) else '文本'}")
            if isinstance(msg.get('content'), list):
                for j, content in enumerate(msg.get('content')):
                    if content.get('type') == 'text':
                        logger.info(f"  文本内容{j}: {content.get('text', '')[:100]}...")
                    else:
                        logger.info(f"  图片内容{j}: {content.get('image_url', {}).get('url', '')[:50]}...")
            else:
                logger.info(f"  文本内容: {msg.get('content', '')[:100]}...")
        
        if images:
            logger.info(f"发送多模态请求: 包含{len(images)}张图片")
        
        response = requests.post(
            f"{config.QWEN_API_BASE}/chat/completions",
            headers=headers,
            json=data,
            timeout=300
        )
        
        logger.info(f"API响应状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            ai_response = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            logger.info(f"AI回复成功: {ai_response[:100]}...")
            
            # 记录完整的模型思考过程（API返回的完整响应）
            logger.info(f"完整API响应: {json.dumps(result, ensure_ascii=False)[:500]}...")
            
            return ai_response
        else:
            error_msg = f"API调用失败: {response.status_code} - {response.text}"
            logger.error(error_msg)
            return error_msg
    
    except Exception as e:
        error_msg = f"AI服务错误: {str(e)}"
        logger.error(error_msg)
        return error_msg

def get_session_messages(session_id):
    """获取指定会话的所有消息"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT role, content, timestamp FROM messages WHERE session_id = ? ORDER BY timestamp',
        (session_id,)
    )
    messages = cursor.fetchall()
    conn.close()
    
    return [
        {'role': msg['role'], 'content': msg['content'], 'timestamp': msg['timestamp']}
        for msg in messages
    ]

def get_session_files(session_id):
    """获取会话中的图片文件（用于多模态分析）"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT paper_file, answer_sheet_file, answer_info
            FROM sessions WHERE id = ?
        ''', (session_id,))
        
        session_data = cursor.fetchone()
        conn.close()
        
        if not session_data:
            logger.info(f"获取会话文件: 会话不存在 - {session_id}")
            return []
        
        image_files = []
        
        # 检查答题卡图片
        if session_data['answer_sheet_file']:
            answer_sheet_path = config.UPLOAD_FOLDER / session_data['answer_sheet_file']
            if answer_sheet_path.exists() and answer_sheet_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
                image_files.append(str(answer_sheet_path))
                logger.info(f"找到答题卡图片: {answer_sheet_path}")
            else:
                logger.info(f"答题卡文件不存在或不是图片格式: {answer_sheet_path}")
        
        # 检查答题情况图片
        if session_data['answer_info'] and session_data['answer_info'].startswith('answer_info_'):
            answer_info_path = config.UPLOAD_FOLDER / session_data['answer_info']
            if answer_info_path.exists() and answer_info_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
                image_files.append(str(answer_info_path))
                logger.info(f"找到答题情况图片: {answer_info_path}")
            else:
                logger.info(f"答题情况文件不存在或不是图片格式: {answer_info_path}")
        
        logger.info(f"获取会话文件成功: session_id={session_id}, 找到{len(image_files)}个图片文件")
        return image_files
        
    except Exception as e:
        logger.error(f"获取会话文件失败: {e}")
        return []

# ==================== API路由定义 ====================

@app.route('/')
def index():
    """主页面"""
    return render_template('index.html')

@app.route('/report')
def report():
    """报告页面"""
    return render_template('report.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    """文件上传接口 - 创建新会话并上传材料"""
    try:
        # 生成会话ID
        session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # 保存上传的文件
        paper_file = request.files.get('paper')
        answer_sheet_file = request.files.get('answerSheet')
        answer_info_file = request.files.get('answerInfo')
        answer_info_text = request.form.get('answerInfoText')
        subject = request.form.get('subject', '全部')
        
        paper_filename = save_file(paper_file, 'paper') if paper_file else None
        answer_sheet_filename = save_file(answer_sheet_file, 'answer_sheet') if answer_sheet_file else None
        answer_info_filename = save_file(answer_info_file, 'answer_info') if answer_info_file else None
        
        # 保存到数据库
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO sessions (id, name, subject, paper_file, answer_sheet_file, answer_info)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            session_id,
            f"会话 {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            subject,
            paper_filename,
            answer_sheet_filename,
            answer_info_text or (answer_info_filename if answer_info_filename else None)
        ))
        
        # 添加初始AI消息
        cursor.execute('''
            INSERT INTO messages (session_id, role, content)
            VALUES (?, ?, ?)
        ''', (session_id, 'assistant', AI_PROMPTS['INITIAL']))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['UPLOAD_SUCCESS'],
            'data': {
                'sessionId': session_id,
                'files': {
                    'paper': paper_filename,
                    'answerSheet': answer_sheet_filename,
                    'answerInfo': answer_info_filename or (answer_info_text and 'text_input')
                }
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['UPLOAD_FAILED'].format(str(e))
        }), 500

@app.route('/chat', methods=['POST'])
def chat():
    """对话接口 - 向AI发送消息并获取回复，支持多模态文件分析"""
    try:
        logger.info(f"=== 开始处理对话请求 ===")
        data = request.json
        session_id = data.get('sessionId')
        message = data.get('message')
        
        logger.info(f"接收对话请求: session_id={session_id}, message={message[:50]}...")
        
        if not session_id or not message:
            logger.warning(f"缺少必要参数: session_id={session_id}, message_exists={bool(message)}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['MISSING_PARAMS']
            }), 400
        
        # 获取会话材料内容
        logger.info(f"获取会话材料内容: session_id={session_id}")
        materials_content = get_session_materials_content(session_id)
        
        # 获取图片文件
        logger.info(f"获取会话图片文件: session_id={session_id}")
        image_files = get_session_files(session_id)
        
        # 构建增强的用户消息，包含材料内容
        enhanced_message = message
        
        if materials_content:
            logger.info(f"找到材料内容: paper_exists={bool(materials_content['paper'])}, answer_info_exists={bool(materials_content['answer_info'])}")
            
            # 添加试卷文本内容
            if materials_content['paper']:
                logger.info(f"添加试卷文本内容，字符数: {len(materials_content['paper'])}")
                enhanced_message = f"【试卷内容】\n{materials_content['paper']}\n\n【我的问题】{message}"
            
            # 添加答题情况文本内容
            if materials_content['answer_info']:
                logger.info(f"添加答题情况文本内容，字符数: {len(materials_content['answer_info'])}")
                enhanced_message = f"{enhanced_message}\n\n【答题情况】\n{materials_content['answer_info']}"
        else:
            logger.info("未找到材料内容")


        # 检查是否需要添加教材内容
        if should_include_textbook(message):
            logger.info("检测到教材关键词，准备添加教材内容")
            subject = get_session_subject(session_id)
            textbook_content = load_textbook_content(subject)
            if textbook_content:
                logger.info(f"成功加载教材内容，字符数: {len(textbook_content)}")
                # 将教材内容添加到增强消息中
                enhanced_message = f"{enhanced_message}\n\n【教材参考内容】\n{textbook_content}"
            else:
                logger.info("未找到相关教材内容")
        else:
            logger.info("未检测到教材关键词，跳过教材内容")
        
        # 保存用户消息（保存原始消息，不是增强后的）
        conn = get_db_connection()
        cursor = conn.cursor()
        
        logger.info(f"保存用户消息到数据库: session_id={session_id}, message={message[:50]}...")
        cursor.execute('''
            INSERT INTO messages (session_id, role, content)
            VALUES (?, ?, ?)
        ''', (session_id, 'user', message))
        
        # 获取最近的会话历史
        logger.info(f"获取会话历史: session_id={session_id}")
        cursor.execute('''
            SELECT role, content FROM messages 
            WHERE session_id = ? 
            ORDER BY timestamp 
            LIMIT 10
        ''', (session_id,))
        
        history = cursor.fetchall()
        logger.info(f"获取到{len(history)}条历史消息")
        
        # 构建AI消息
        messages = [{'role': 'system', 'content': AI_PROMPTS['SYSTEM']}]
        logger.info("添加系统提示词到消息列表")
        
        for i, msg in enumerate(history):
            logger.info(f"处理历史消息{i}: role={msg['role']}, content={msg['content'][:50]}...")
            # 对于最新的用户消息，使用增强版本
            if msg['role'] == 'user' and msg['content'] == message:
                messages.append({
                    'role': 'user',
                    'content': enhanced_message
                })
                logger.info(f"使用增强消息替换原始用户消息，增强消息长度: {len(enhanced_message)}")
            else:
                messages.append({
                    'role': 'assistant' if msg['role'] == 'assistant' else 'user',
                    'content': msg['content']
                })
        
        logger.info(f"构建完成的消息列表: {len(messages)}条消息")
        
        # 处理图片文件为base64编码
        image_data_list = []
        logger.info(f"开始处理图片文件: {len(image_files)}个文件")
        
        for j, image_path in enumerate(image_files):
            try:
                logger.info(f"处理图片文件{j+1}/{len(image_files)}: {image_path}")
                # 读取图片文件并转换为base64
                import base64
                with open(image_path, 'rb') as image_file:
                    image_bytes = image_file.read()
                    image_base64 = base64.b64encode(image_bytes).decode('utf-8')
                    
                    # 根据文件类型确定MIME类型
                    if image_path.lower().endswith('.png'):
                        mime_type = 'image/png'
                    elif image_path.lower().endswith('.jpg') or image_path.lower().endswith('.jpeg'):
                        mime_type = 'image/jpeg'
                    elif image_path.lower().endswith('.gif'):
                        mime_type = 'image/gif'
                    else:
                        mime_type = 'image/jpeg'
                    
                    # Qwen-VL-Max API格式：data:image/png;base64,{base64_data}
                    image_data = f"data:{mime_type};base64,{image_base64}"
                    image_data_list.append(image_data)
                    logger.info(f"图片处理成功: {image_path}, base64长度: {len(image_data)}")
            except Exception as e:
                logger.error(f"图片处理失败 {image_path}: {e}")
        
        logger.info(f"图片处理完成: 成功{len(image_data_list)}个，失败{len(image_files)-len(image_data_list)}个")

        # 调用AI，传入图片数据
        logger.info("开始调用Qwen-VL-Max API...")
        ai_response = call_qwen_api(messages, images=image_data_list if image_data_list else None)
        logger.info(f"AI回复接收完成，字符数: {len(ai_response)}")
        
        # 保存AI回复
        logger.info(f"保存AI回复到数据库: session_id={session_id}, response={ai_response[:50]}...")
        cursor.execute('''
            INSERT INTO messages (session_id, role, content)
            VALUES (?, ?, ?)
        ''', (session_id, 'assistant', ai_response))
        
        conn.commit()
        conn.close()
        logger.info(f"数据库提交完成，关闭连接")
        
        logger.info(f"=== 对话处理完成 ===")
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['CHAT_SUCCESS'],
            'data': {
                'response': ai_response,
                'sessionId': session_id
            }
        })
    
    except Exception as e:
        logger.error(f"对话处理异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['CHAT_FAILED'].format(str(e))
        }), 500

@app.route('/generate_report', methods=['POST'])
def generate_report():
    """生成报告接口 - 根据会话内容生成结构化报告"""
    try:
        logger.info(f"=== 开始生成报告 ===")
        data = request.json
        session_id = data.get('sessionId')
        
        logger.info(f"生成报告请求: session_id={session_id}")
        
        if not session_id:
            logger.warning(f"缺少必要参数: session_id={session_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['MISSING_PARAMS']
            }), 400
        
        # 直接使用数据库查询获取会话消息（避免函数名冲突问题）
        logger.info(f"从数据库获取会话消息: session_id={session_id}")
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT role, content, timestamp FROM messages WHERE session_id = ? ORDER BY timestamp',
            (session_id,)
        )
        db_messages = cursor.fetchall()
        conn.close()
        
        # 转换为与之前兼容的格式
        messages = [
            {'role': msg['role'], 'content': msg['content'], 'timestamp': msg['timestamp']}
            for msg in db_messages
        ]
        
        logger.info(f"获取到{len(messages)}条会话消息")
        
        if not messages:
            logger.warning(f"会话中没有消息: session_id={session_id}")
            return jsonify({
                'success': False,
                'message': '会话中没有对话历史，无法生成报告'
            }), 400
        
        # 构建报告生成提示词
        recent_messages = messages[-10:]  # 使用最近10条消息
        conversation_text = "\n".join([
            f"{msg['role']}: {msg['content']}" for msg in recent_messages
        ])
        
        logger.info(f"构建对话历史，字符数: {len(conversation_text)}")
        full_prompt = f"{AI_PROMPTS['REPORT']}\n\n对话历史：\n{conversation_text}"
        
        logger.info("开始调用AI生成报告...")
        # 调用AI生成报告
        report_content = call_qwen_api([{'role': 'user', 'content': full_prompt}])
        logger.info(f"AI报告生成完成，字符数: {len(report_content)}")
        
        # 解析报告内容
        sections = {key: '待分析' for key in REPORT_SECTIONS.keys()}
        
        # # 尝试从AI回复中提取各部分
        # 我们老式的正则匹配完全超越了先进的逐行对比
        # 之前的AI生成格式就是无\n的，但现在规范了结构后，有了
        # 所以原先靠\n分割的那套没法用了，但因为格式规范，所以可以用正则匹配了
        match_string = r'# 知识点分析\s*(.*?)\s*# 错因分析\s*(.*?)\s*# 改进建议\s*(.*?)\s*# 对话摘要\s*(.*)'
        match = re.search(match_string, report_content, re.DOTALL)
        if match and len(match.groups()) == 4:
            sections['knowledge_analysis'] = match.group(1).strip()
            sections['error_analysis'] = match.group(2).strip()
            sections['improvement_suggestions'] = match.group(3).strip()
            sections['conversation_summary'] = match.group(4).strip()
            logger.info("成功从AI回复中提取报告各部分内容")
        else:
            logger.warning("未能从AI回复中提取报告内容，使用默认占位文本")
            sections['conversation_summary'] = conversation_text[:500] + '...' if len(
                conversation_text) > 500 else conversation_text
        
        # 生成报告ID
        report_id = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        logger.info(f"生成报告ID: {report_id}")
        
        # 保存报告到数据库
        conn = get_db_connection()
        cursor = conn.cursor()
        
        logger.info(f"保存报告到数据库: report_id={report_id}, session_id={session_id}")
        cursor.execute('''
            INSERT INTO reports (id, session_id, knowledge_analysis, error_analysis, improvement_suggestions, conversation_summary)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            report_id,
            session_id,
            sections['knowledge_analysis'],
            sections['error_analysis'],
            sections['improvement_suggestions'],
            sections['conversation_summary']
        ))
        
        conn.commit()
        conn.close()
        logger.info(f"报告保存完成")
        
        logger.info(f"=== 报告生成完成 ===")
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['REPORT_GENERATE_SUCCESS'],
            'data': {
                'reportId': report_id,
                'report': sections,
                'sessionId': session_id
            }
        })
    
    except Exception as e:
        logger.error(f"生成报告异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['REPORT_GENERATE_FAILED'].format(str(e))
        }), 500

@app.route('/get_sessions', methods=['GET'])
def get_sessions():
    """获取会话列表接口"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, created_at FROM sessions ORDER BY created_at DESC LIMIT 20')
        sessions = cursor.fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_LIST_SUCCESS'],
            'data': [{
                'id': session['id'],
                'name': session['name'],
                'createdAt': session['created_at']
            } for session in sessions]
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['SESSION_LIST_FAILED'].format(str(e))
        }), 500

@app.route('/get_reports', methods=['GET'])
def get_reports():
    """获取报告列表接口"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT r.id, r.session_id, r.created_at, s.name 
            FROM reports r 
            JOIN sessions s ON r.session_id = s.id 
            ORDER BY r.created_at DESC 
            LIMIT 20
        ''')
        reports = cursor.fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['REPORT_LIST_SUCCESS'],
            'data': [{
                'id': report['id'],
                'sessionId': report['session_id'],
                'createdAt': report['created_at'],
                'sessionName': report['name']
            } for report in reports]
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['REPORT_LIST_FAILED'].format(str(e))
        }), 500

@app.route('/get_report/<report_id>', methods=['GET'])
def get_report(report_id):
    """获取报告详情接口"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT knowledge_analysis, error_analysis, improvement_suggestions, conversation_summary, created_at
            FROM reports WHERE id = ?
        ''', (report_id,))
        
        report = cursor.fetchone()
        conn.close()
        
        if not report:
            return jsonify({
                'success': False,
                'message': API_MESSAGES['REPORT_NOT_FOUND']
            }), 404
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['REPORT_DETAIL_SUCCESS'],
            'data': {
                'knowledgeAnalysis': report['knowledge_analysis'],
                'errorAnalysis': report['error_analysis'],
                'improvementSuggestions': report['improvement_suggestions'],
                'conversationSummary': report['conversation_summary'],
                'createdAt': report['created_at']
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['REPORT_DETAIL_FAILED'].format(str(e))
        }), 500

@app.route('/get_session_messages/<session_id>', methods=['GET'])
def get_session_messages(session_id):
    """获取会话消息历史接口"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 验证会话是否存在
        cursor.execute('SELECT id FROM sessions WHERE id = ?', (session_id,))
        if not cursor.fetchone():
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404
        
        # 获取消息历史
        cursor.execute('''
            SELECT role, content, timestamp 
            FROM messages 
            WHERE session_id = ? 
            ORDER BY timestamp ASC
        ''', (session_id,))
        
        messages = cursor.fetchall()
        conn.close()
        
        # 格式化消息数据
        formatted_messages = [
            {
                'type': 'ai' if msg['role'] == 'assistant' else 'user',
                'role': msg['role'],
                'content': msg['content'],
                'timestamp': msg['timestamp']
            }
            for msg in messages
        ]
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_MESSAGES_SUCCESS'],
            'data': {
                'sessionId': session_id,
                'messages': formatted_messages
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['SESSION_MESSAGES_FAILED'].format(str(e))
        }), 500

@app.route('/get_session_materials/<session_id>', methods=['GET'])
def get_session_materials(session_id):
    """获取会话材料信息接口 - 修复材料预览侧边栏无法显示材料的bug"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 验证会话是否存在
        cursor.execute('SELECT id FROM sessions WHERE id = ?', (session_id,))
        if not cursor.fetchone():
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404
        
        # 获取会话材料信息
        cursor.execute('''
            SELECT paper_file, answer_sheet_file, answer_info
            FROM sessions WHERE id = ?
        ''', (session_id,))
        
        session_data = cursor.fetchone()
        conn.close()
        
        if not session_data:
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404
        
        # 构建材料信息
        materials = {}
        
        # 试卷材料
        if session_data['paper_file']:
            materials['paper'] = {
                'filename': session_data['paper_file'],
                'url': f'/static/uploads/{session_data["paper_file"]}',
                'type': 'file',
                'exists': os.path.exists(config.UPLOAD_FOLDER / session_data['paper_file'])
            }
        
        # 答题卡材料
        if session_data['answer_sheet_file']:
            materials['answerSheet'] = {
                'filename': session_data['answer_sheet_file'],
                'url': f'/static/uploads/{session_data["answer_sheet_file"]}',
                'type': 'file',
                'exists': os.path.exists(config.UPLOAD_FOLDER / session_data['answer_sheet_file'])
            }
        
        # 答题情况材料
        if session_data['answer_info']:
            # 判断是文件还是文本
            if session_data['answer_info'].startswith('answer_info_'):
                materials['answerInfo'] = {
                    'filename': session_data['answer_info'],
                    'url': f'/static/uploads/{session_data["answer_info"]}',
                    'type': 'file',
                    'exists': os.path.exists(config.UPLOAD_FOLDER / session_data['answer_info'])
                }
            else:
                materials['answerInfo'] = {
                    'content': session_data['answer_info'],
                    'type': 'text',
                    'exists': True
                }
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_MATERIALS_SUCCESS'],
            'data': {
                'sessionId': session_id,
                'materials': materials
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['SESSION_MATERIALS_FAILED'].format(str(e))
        }), 500

@app.route('/delete_session/<session_id>', methods=['DELETE'])
def delete_session(session_id):
    """删除会话接口"""
    try:
        logger.info(f"删除会话请求: session_id={session_id}")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 验证会话是否存在
        cursor.execute('SELECT id FROM sessions WHERE id = ?', (session_id,))
        if not cursor.fetchone():
            logger.warning(f"删除会话失败: 会话不存在 - {session_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404
        
        # 先删除关联的消息
        logger.info(f"删除会话相关消息: session_id={session_id}")
        cursor.execute('DELETE FROM messages WHERE session_id = ?', (session_id,))
        
        # 删除会话
        logger.info(f"删除会话: session_id={session_id}")
        cursor.execute('DELETE FROM sessions WHERE id = ?', (session_id,))
        
        conn.commit()
        conn.close()
        
        logger.info(f"会话删除成功: session_id={session_id}")
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_DELETE_SUCCESS'],
            'data': {
                'sessionId': session_id
            }
        })
    
    except Exception as e:
        logger.error(f"删除会话异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['DELETE_FAILED'].format(str(e))
        }), 500

@app.route('/rename_session/<session_id>', methods=['PUT'])
def rename_session(session_id):
    """重命名会话接口"""
    try:
        logger.info(f"重命名会话请求: session_id={session_id}")
        
        data = request.json
        new_name = data.get('newName')
        
        if not new_name:
            logger.warning(f"重命名会话失败: 缺少新名称 - session_id={session_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['MISSING_PARAMS']
            }), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 验证会话是否存在
        cursor.execute('SELECT id FROM sessions WHERE id = ?', (session_id,))
        if not cursor.fetchone():
            logger.warning(f"重命名会话失败: 会话不存在 - {session_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404
        
        # 更新会话名称
        logger.info(f"更新会话名称: session_id={session_id}, new_name={new_name}")
        cursor.execute('UPDATE sessions SET name = ? WHERE id = ?', (new_name, session_id))
        
        conn.commit()
        conn.close()
        
        logger.info(f"会话重命名成功: session_id={session_id}, new_name={new_name}")
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_RENAME_SUCCESS'],
            'data': {
                'sessionId': session_id,
                'newName': new_name
            }
        })
    
    except Exception as e:
        logger.error(f"重命名会话异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['RENAME_FAILED'].format(str(e))
        }), 500

@app.route('/delete_report/<report_id>', methods=['DELETE'])
def delete_report(report_id):
    """删除报告接口"""
    try:
        logger.info(f"删除报告请求: report_id={report_id}")
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 验证报告是否存在
        cursor.execute('SELECT id FROM reports WHERE id = ?', (report_id,))
        if not cursor.fetchone():
            logger.warning(f"删除报告失败: 报告不存在 - {report_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['REPORT_NOT_FOUND']
            }), 404
        
        # 删除报告
        logger.info(f"删除报告: report_id={report_id}")
        cursor.execute('DELETE FROM reports WHERE id = ?', (report_id,))
        
        conn.commit()
        conn.close()
        
        logger.info(f"报告删除成功: report_id={report_id}")
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['REPORT_DELETE_SUCCESS'],
            'data': {
                'reportId': report_id
            }
        })
    
    except Exception as e:
        logger.error(f"删除报告异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['DELETE_FAILED'].format(str(e))
        }), 500

@app.route('/static/uploads/<filename>')
def uploaded_file(filename):
    """访问上传的文件接口 - 提供静态文件访问"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ==================== 应用初始化 ====================

# 应用启动时初始化数据库
with app.app_context():
    init_db()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)