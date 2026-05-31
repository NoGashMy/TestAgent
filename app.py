"""
智能错题分析助手 - Flask主应用
仅负责请求路由和响应处理，业务逻辑委托到 src/ 模块
"""

import os
import re
import logging
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename

from config import config, create_directories
from src.database import DatabaseManager
from src.local_handler import LocalFileHandler
from src.model import AIModelClient

# 实例化三个业务模块
db = DatabaseManager()
file_handler = LocalFileHandler()
ai_client = AIModelClient()


# ==================== 日志配置 ====================

def setup_logging():
    """配置日志系统"""
    log_dir = Path(__file__).parent / 'log'
    log_dir.mkdir(exist_ok=True)

    log_file = log_dir / f"test_agent_{datetime.now().strftime('%Y%m%d')}.log"

    logger = logging.getLogger('test_agent')
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(console_formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


logger = setup_logging()

# 禁用Flask和Werkzeug的默认日志
logging.getLogger('werkzeug').setLevel(logging.WARNING)
logging.getLogger('flask').setLevel(logging.WARNING)


# ==================== 辅助函数 ====================

# ==================== 全局常量定义 ====================

API_MESSAGES = {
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

create_directories()


# ==================== API路由定义 ====================

@app.route('/')
def index():
    subjects = config.SUBJECT_TEXTBOOKS.keys()
    return render_template('index.html', subjects=subjects)


@app.route('/report')
def report():
    return render_template('report.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """支持多文件上传：paper/answerSheet/answerInfo 每个字段可传多个文件"""
    try:
        session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        subject = request.form.get('subject', '全部')

        # ---- 多文件支持：getlist 获取所有同名字段文件 ----
        paper_files = request.files.getlist('paper')
        sheet_files = request.files.getlist('answerSheet')
        info_files = request.files.getlist('answerInfo')
        answer_info_text = request.form.get('answerInfoText')

        # 保存多文件，同批次同名文件用数字后缀区分
        paper_filenames = []
        paper_name_count = {}
        for f in paper_files:
            safe = secure_filename(f.filename)
            paper_name_count[safe] = paper_name_count.get(safe, 0) + 1
            fn = file_handler.save_file(f, 'paper', counter=paper_name_count[safe])
            if fn:
                paper_filenames.append(fn)
        paper_filename = paper_filenames[0] if paper_filenames else None

        sheet_filenames = []
        sheet_name_count = {}
        for f in sheet_files:
            safe = secure_filename(f.filename)
            sheet_name_count[safe] = sheet_name_count.get(safe, 0) + 1
            fn = file_handler.save_file(f, 'answer_sheet', counter=sheet_name_count[safe])
            if fn:
                sheet_filenames.append(fn)
        answer_sheet_filename = sheet_filenames[0] if sheet_filenames else None

        info_filenames = []
        info_name_count = {}
        for f in info_files:
            safe = secure_filename(f.filename)
            info_name_count[safe] = info_name_count.get(safe, 0) + 1
            fn = file_handler.save_file(f, 'answer_info', counter=info_name_count[safe])
            if fn:
                info_filenames.append(fn)
        answer_info_value = answer_info_text or (info_filenames[0] if info_filenames else None)

        # 创建会话
        db.create_session(
            session_id,
            f"会话 {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            subject,
            paper_filename,
            answer_sheet_filename,
            answer_info_value
        )

        # 写入多文件记录到 session_files 表
        files_map = {}
        if paper_filenames:
            files_map['paper'] = paper_filenames
        if sheet_filenames:
            files_map['answer_sheet'] = sheet_filenames
        if info_filenames:
            files_map['answer_info'] = info_filenames
        db.add_session_files(session_id, files_map)

        return jsonify({
            'success': True,
            'message': API_MESSAGES['UPLOAD_SUCCESS'],
            'data': {
                'sessionId': session_id,
                'files': {
                    'paper': paper_filenames,
                    'answerSheet': sheet_filenames,
                    'answerInfo': info_filenames if info_filenames else ('text_input' if answer_info_text else None)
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
    try:
        logger.info("=== 开始处理对话请求 ===")
        data = request.json
        session_id = data.get('sessionId')
        message = data.get('message')

        logger.info(f"接收对话请求: session_id={session_id}, message={message[:50] if message else ''}...")

        if not session_id or not message:
            logger.warning(f"缺少必要参数: session_id={session_id}, message_exists={bool(message)}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['MISSING_PARAMS']
            }), 400

        # 获取会话文件信息（旧sessions表 + 新session_files多文件表）
        logger.info(f"获取会话文件信息: session_id={session_id}")
        session_data = db.get_session_files_info(session_id)
        session_files = db.get_session_files(session_id)

        # 1. 预读所有文件（传入多文件映射）
        logger.info(f"预读所有材料文件: session_id={session_id}")
        materials_content = file_handler.get_session_materials_content(session_id, session_data, session_files)
        image_files = file_handler.get_session_images_base64(session_data, session_files)
        knowledge_files = file_handler.get_all_knowledge()
        logger.info(f"材料文本键: {list(materials_content.keys()) if materials_content else 'None'}, "
                    f"图片键: {list(image_files.keys())}, "
                    f"教材学科: {list(knowledge_files.keys())}")

        # 2. 获取会话历史
        logger.info(f"获取会话历史: session_id={session_id}")
        raw_messages = db.get_messages(session_id)
        history = [{'role': m['role'], 'content': m['content']} for m in raw_messages]

        # 计算多文件计数
        material_counts = {}
        if session_files:
            for ft, flist in session_files.items():
                material_counts[ft] = len(flist)

        # 3. build_chat_messages 构建消息（同时注入上下文）
        logger.info(f"构建聊天消息, 历史条数={len(history)}, 文件计数={material_counts}")
        ai_client.build_chat_messages(
            history=history,
            material_text=materials_content,
            image_files=image_files,
            knowledge_files=knowledge_files,
            material_counts=material_counts
        )

        # 4. 储存用户消息
        logger.info(f"保存用户消息到数据库: {message[:50]}...")
        db.add_message(session_id, 'user', message)

        # 5. call_with_context 发送消息给 model
        logger.info("调用 call_with_context...")
        ai_response = ai_client.call_with_context(message)
        logger.info(f"AI回复接收完成，字符数: {len(ai_response.get('content', ''))}")

        # 6. 获取并储存AI回复
        response_text = ai_response.get('content', '抱歉，AI未能生成有效回复。')
        logger.info(f"保存AI回复到数据库: {response_text[:50]}...")
        db.add_message(session_id, 'assistant', response_text)

        logger.info("=== 对话处理完成 ===")

        return jsonify({
            'success': True,
            'message': API_MESSAGES['CHAT_SUCCESS'],
            'data': {
                'response': response_text,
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
    try:
        logger.info("=== 开始生成报告 ===")
        data = request.json
        session_id = data.get('sessionId')

        logger.info(f"生成报告请求: session_id={session_id}")

        if not session_id:
            logger.warning(f"缺少必要参数: session_id={session_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['MISSING_PARAMS']
            }), 400

        # 获取会话消息
        logger.info(f"从数据库获取会话消息: session_id={session_id}")
        messages = db.get_messages(session_id)
        logger.info(f"获取到{len(messages)}条会话消息")

        if not messages:
            logger.warning(f"会话中没有消息: session_id={session_id}")
            return jsonify({
                'success': False,
                'message': '会话中没有对话历史，无法生成报告'
            }), 400

        # 构建对话历史
        recent_messages = messages[-10:]
        conversation_text = "\n".join([
            f"{msg['role']}: {msg['content']}" for msg in recent_messages
        ])
        logger.info(f"构建对话历史，字符数: {len(conversation_text)}")

        # 调用AI生成报告
        logger.info("开始调用AI生成报告...")
        report = ai_client.call_report(conversation_text)
        report_content = report.get('content', '')
        logger.info(f"AI报告生成完成，字符数: {len(report_content)}")
        logger.info(f"{report_content[:50]}...")

        # 解析报告内容
        sections = {key: '待分析' for key in REPORT_SECTIONS.keys()}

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

        # 生成报告ID并保存
        report_id = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        logger.info(f"生成报告ID: {report_id}")

        logger.info(f"保存报告到数据库: report_id={report_id}, session_id={session_id}")
        db.create_report(report_id, session_id, sections)

        logger.info("=== 报告生成完成 ===")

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
    try:
        sessions = db.get_all_sessions()
        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_LIST_SUCCESS'],
            'data': sessions
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['SESSION_LIST_FAILED'].format(str(e))
        }), 500


@app.route('/get_reports', methods=['GET'])
def get_reports():
    try:
        reports = db.get_all_reports()
        return jsonify({
            'success': True,
            'message': API_MESSAGES['REPORT_LIST_SUCCESS'],
            'data': reports
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['REPORT_LIST_FAILED'].format(str(e))
        }), 500


@app.route('/get_report/<report_id>', methods=['GET'])
def get_report_detail(report_id):
    try:
        report = db.get_report(report_id)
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
                'createdAt': report['created_at'],
                'subject': report['subject'] or '全部'
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': API_MESSAGES['REPORT_DETAIL_FAILED'].format(str(e))
        }), 500


@app.route('/get_session_messages/<session_id>', methods=['GET'])
def get_session_messages(session_id):
    try:
        if not db.session_exists(session_id):
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404

        messages = db.get_messages(session_id)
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
    try:
        session_data = db.get_session_files_info(session_id)
        session_files = db.get_session_files(session_id)

        if not session_data and not session_files:
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404

        materials = {'files': {}}  # files 包含按类型分组的多文件列表

        def _make_file_entry(fname):
            """生成单个文件的描述 dict"""
            return {
                'filename': fname,
                'url': f'/static/uploads/{fname}',
                'exists': os.path.exists(config.UPLOAD_FOLDER / fname)
            }

        # ---- 优先使用 session_files 多文件表 ----
        if session_files:
            for file_type, filenames in session_files.items():
                materials['files'][file_type] = [_make_file_entry(f) for f in filenames]

        # ---- 兼容旧 sessions 表单文件字段 ----
        # 将 sqlite3.Row 转为 dict 以支持 .get() 方法
        if session_data is not None:
            session_data = dict(session_data)
            # 旧试卷字段（仅当多文件表没有 paper 时补充）
            if session_data.get('paper_file') and 'paper' not in materials['files']:
                materials['files']['paper'] = [_make_file_entry(session_data['paper_file'])]

            # 旧答题卡字段
            if session_data.get('answer_sheet_file') and 'answer_sheet' not in materials['files']:
                materials['files']['answer_sheet'] = [_make_file_entry(session_data['answer_sheet_file'])]

            # 旧答题情况字段
            if session_data.get('answer_info') and 'answer_info' not in materials['files']:
                if session_data['answer_info'].startswith('answer_info_'):
                    materials['files']['answer_info'] = [_make_file_entry(session_data['answer_info'])]
                else:
                    materials['answerInfoText'] = {
                        'content': session_data['answer_info'],
                        'type': 'text'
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
def delete_session_route(session_id):
    try:
        logger.info(f"删除会话请求: session_id={session_id}")

        if not db.session_exists(session_id):
            logger.warning(f"删除会话失败: 会话不存在 - {session_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404

        logger.info(f"删除会话相关消息: session_id={session_id}")
        db.delete_session(session_id)

        logger.info(f"会话删除成功: session_id={session_id}")

        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_DELETE_SUCCESS'],
            'data': {'sessionId': session_id}
        })
    except Exception as e:
        logger.error(f"删除会话异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['DELETE_FAILED'].format(str(e))
        }), 500


@app.route('/rename_session/<session_id>', methods=['PUT'])
def rename_session_route(session_id):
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

        if not db.session_exists(session_id):
            logger.warning(f"重命名会话失败: 会话不存在 - {session_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['SESSION_NOT_FOUND']
            }), 404

        logger.info(f"更新会话名称: session_id={session_id}, new_name={new_name}")
        db.rename_session(session_id, new_name)

        logger.info(f"会话重命名成功: session_id={session_id}, new_name={new_name}")

        return jsonify({
            'success': True,
            'message': API_MESSAGES['SESSION_RENAME_SUCCESS'],
            'data': {'sessionId': session_id, 'newName': new_name}
        })
    except Exception as e:
        logger.error(f"重命名会话异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['RENAME_FAILED'].format(str(e))
        }), 500


@app.route('/delete_report/<report_id>', methods=['DELETE'])
def delete_report_route(report_id):
    try:
        logger.info(f"删除报告请求: report_id={report_id}")

        report = db.get_report(report_id)
        if not report:
            logger.warning(f"删除报告失败: 报告不存在 - {report_id}")
            return jsonify({
                'success': False,
                'message': API_MESSAGES['REPORT_NOT_FOUND']
            }), 404

        logger.info(f"删除报告: report_id={report_id}")
        db.delete_report(report_id)

        logger.info(f"报告删除成功: report_id={report_id}")

        return jsonify({
            'success': True,
            'message': API_MESSAGES['REPORT_DELETE_SUCCESS'],
            'data': {'reportId': report_id}
        })
    except Exception as e:
        logger.error(f"删除报告异常: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'message': API_MESSAGES['DELETE_FAILED'].format(str(e))
        }), 500


@app.route('/static/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# ==================== 应用初始化 ====================

with app.app_context():
    db.init_db()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)