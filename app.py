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
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_from_directory
import requests
from werkzeug.utils import secure_filename

from config import config, create_directories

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
    
    # 错误消息模板
    'MISSING_PARAMS': '缺少必要参数',
    'SESSION_NOT_FOUND': '会话不存在',
    'REPORT_NOT_FOUND': '报告不存在',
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
        return text.strip()
    except Exception as e:
        print(f"PDF提取失败: {e}")
        return ""

def read_text_file(filepath):
    """读取文本文件内容"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"文本文件读取失败: {e}")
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
                # 图片文件将在多模态消息中处理
        
        # 处理答题情况
        if session_data['answer_info']:
            if session_data['answer_info'].startswith('answer_info_'):
                answer_info_path = config.UPLOAD_FOLDER / session_data['answer_info']
                if answer_info_path.exists():
                    if answer_info_path.suffix.lower() == '.txt':
                        materials_content['answer_info'] = read_text_file(answer_info_path)
            else:
                # 直接文本
                materials_content['answer_info'] = session_data['answer_info']
        
        return materials_content
        
    except Exception as e:
        print(f"获取会话材料内容失败: {e}")
        return None

# ==================== AI服务工具函数 ====================

def call_qwen_api(messages, images=None):
    """调用Qwen-VL-Max API进行对话分析，支持多模态输入"""
    if not config.QWEN_API_KEY:
        # 如果没有API密钥，返回模拟响应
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
        
        response = requests.post(
            f"{config.QWEN_API_BASE}/chat/completions",
            headers=headers,
            json=data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            return result.get('choices', [{}])[0].get('message', {}).get('content', '')
        else:
            return f"API调用失败: {response.status_code} - {response.text}"
    
    except Exception as e:
        return f"AI服务错误: {str(e)}"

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
            return []
        
        image_files = []
        
        # 检查答题卡图片
        if session_data['answer_sheet_file']:
            answer_sheet_path = config.UPLOAD_FOLDER / session_data['answer_sheet_file']
            if answer_sheet_path.exists() and answer_sheet_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
                image_files.append(str(answer_sheet_path))
        
        # 检查答题情况图片
        if session_data['answer_info'] and session_data['answer_info'].startswith('answer_info_'):
            answer_info_path = config.UPLOAD_FOLDER / session_data['answer_info']
            if answer_info_path.exists() and answer_info_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
                image_files.append(str(answer_info_path))
        
        return image_files
        
    except Exception as e:
        print(f"获取会话文件失败: {e}")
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
        
        paper_filename = save_file(paper_file, 'paper') if paper_file else None
        answer_sheet_filename = save_file(answer_sheet_file, 'answer_sheet') if answer_sheet_file else None
        answer_info_filename = save_file(answer_info_file, 'answer_info') if answer_info_file else None
        
        # 保存到数据库
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO sessions (id, name, paper_file, answer_sheet_file, answer_info)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            session_id,
            f"会话 {datetime.now().strftime('%Y-%m-%d %H:%M')}",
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
        data = request.json
        session_id = data.get('sessionId')
        message = data.get('message')
        
        if not session_id or not message:
            return jsonify({
                'success': False,
                'message': API_MESSAGES['MISSING_PARAMS']
            }), 400
        
        # 获取会话材料内容
        materials_content = get_session_materials_content(session_id)
        
        # 获取图片文件
        image_files = get_session_files(session_id)
        
        # 构建增强的用户消息，包含材料内容
        enhanced_message = message
        
        if materials_content:
            # 添加试卷文本内容
            if materials_content['paper']:
                enhanced_message = f"【试卷内容】\n{materials_content['paper']}\n\n【我的问题】{message}"
            
            # 添加答题情况文本内容
            if materials_content['answer_info']:
                enhanced_message = f"{enhanced_message}\n\n【答题情况】\n{materials_content['answer_info']}"
        
        # 保存用户消息（保存原始消息，不是增强后的）
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO messages (session_id, role, content)
            VALUES (?, ?, ?)
        ''', (session_id, 'user', message))
        
        # 获取最近的会话历史
        cursor.execute('''
            SELECT role, content FROM messages 
            WHERE session_id = ? 
            ORDER BY timestamp 
            LIMIT 10
        ''', (session_id,))
        
        history = cursor.fetchall()
        
        # 构建AI消息
        messages = [{'role': 'system', 'content': AI_PROMPTS['SYSTEM']}]
        for msg in history:
            # 对于最新的用户消息，使用增强版本
            if msg['role'] == 'user' and msg['content'] == message:
                messages.append({
                    'role': 'user',
                    'content': enhanced_message
                })
            else:
                messages.append({
                    'role': 'assistant' if msg['role'] == 'assistant' else 'user',
                    'content': msg['content']
                })
        
        # 处理图片文件为base64编码
        image_data_list = []
        for image_path in image_files:
            try:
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
            except Exception as e:
                print(f"图片处理失败 {image_path}: {e}")
        
        # 调用AI，传入图片数据
        ai_response = call_qwen_api(messages, images=image_data_list if image_data_list else None)
        
        # 保存AI回复
        cursor.execute('''
            INSERT INTO messages (session_id, role, content)
            VALUES (?, ?, ?)
        ''', (session_id, 'assistant', ai_response))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': API_MESSAGES['CHAT_SUCCESS'],
            'data': {
                'response': ai_response,
                'sessionId': session_id
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['CHAT_FAILED'].format(str(e))
        }), 500

@app.route('/generate_report', methods=['POST'])
def generate_report():
    """生成报告接口 - 根据会话内容生成结构化报告"""
    try:
        data = request.json
        session_id = data.get('sessionId')
        
        if not session_id:
            return jsonify({
                'success': False,
                'message': API_MESSAGES['MISSING_PARAMS']
            }), 400
        
        # 获取会话消息
        messages = get_session_messages(session_id)
        
        # 构建报告生成提示词
        conversation_text = "\n".join([
            f"{msg['role']}: {msg['content']}" for msg in messages[-10:]
        ])
        full_prompt = f"{AI_PROMPTS['REPORT']}\n\n对话历史：\n{conversation_text}"
        
        # 调用AI生成报告
        report_content = call_qwen_api([{'role': 'user', 'content': full_prompt}])
        
        # 解析报告内容
        sections = {key: '待分析' for key in REPORT_SECTIONS.keys()}
        sections['conversation_summary'] = conversation_text[:500] + '...' if len(conversation_text) > 500 else conversation_text
        
        # 尝试从AI回复中提取各部分
        lines = report_content.split('\n')
        current_section = None
        for line in lines:
            line_lower = line.lower()
            if '知识点' in line_lower:
                current_section = 'knowledge_analysis'
                sections[current_section] = line
            elif '错因' in line_lower or '原因' in line_lower:
                current_section = 'error_analysis'
                sections[current_section] = line
            elif '改进' in line_lower or '建议' in line_lower:
                current_section = 'improvement_suggestions'
                sections[current_section] = line
            elif current_section and line.strip():
                sections[current_section] += '\n' + line
        
        # 生成报告ID
        report_id = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # 保存报告到数据库
        conn = get_db_connection()
        cursor = conn.cursor()
        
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