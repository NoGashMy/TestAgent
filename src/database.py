"""
数据库操作模块 - 封装所有SQLite数据库CRUD操作
"""

import sqlite3
import logging
from config import config

# 使用与app.py相同的日志记录器
logger = logging.getLogger('test_agent')


def get_db_connection():
    """获取数据库连接"""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库，创建会话表、消息表、报告表"""
    conn = get_db_connection()
    cursor = conn.cursor()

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


def create_session(session_id, name, subject, paper_filename,
                   answer_sheet_filename, answer_info_value):
    """创建新会话记录，并插入初始AI欢迎消息"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        INSERT INTO sessions (id, name, subject, paper_file, answer_sheet_file, answer_info)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (
        session_id,
        name,
        subject,
        paper_filename,
        answer_sheet_filename,
        answer_info_value
    ))

    # 添加初始AI消息
    cursor.execute('''
        INSERT INTO messages (session_id, role, content)
        VALUES (?, ?, ?)
    ''', (session_id, 'assistant', init_ai_message()))

    conn.commit()
    conn.close()


def init_ai_message():
    """返回初始AI欢迎消息文本"""
    return (
        "您好！我是智能错题分析助手。我已经收到您上传的材料，可以开始分析您的错题了。\n\n"
        "您可以向我提问关于错题的任何问题，比如：\n"
        "• 这道题为什么错了？\n"
        "• 相关的知识点是什么？\n"
        "• 如何避免类似的错误？\n"
        "• 请给我一些学习建议。"
    )


def session_exists(session_id):
    """检查会话是否存在"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM sessions WHERE id = ?', (session_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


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


def get_session_files_info(session_id):
    """获取会话中存储的文件名信息（paper_file, answer_sheet_file, answer_info）"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT paper_file, answer_sheet_file, answer_info
        FROM sessions WHERE id = ?
    ''', (session_id,))
    session_data = cursor.fetchone()
    conn.close()
    return session_data


def add_message(session_id, role, content):
    """添加一条消息到指定会话"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)',
        (session_id, role, content)
    )
    conn.commit()
    conn.close()


def get_messages(session_id):
    """获取指定会话的所有消息，按时间排序"""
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


def get_recent_messages(session_id, limit=10):
    """获取指定会话的最近N条消息"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT role, content, timestamp FROM messages WHERE session_id = ? ORDER BY timestamp LIMIT ?',
        (session_id, limit)
    )
    messages = cursor.fetchall()
    conn.close()

    return [
        {'role': msg['role'], 'content': msg['content'], 'timestamp': msg['timestamp']}
        for msg in messages
    ]


def get_all_sessions():
    """获取所有会话列表，按创建时间降序"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, created_at FROM sessions ORDER BY created_at DESC LIMIT 20')
    sessions = cursor.fetchall()
    conn.close()

    return [
        {'id': s['id'], 'name': s['name'], 'createdAt': s['created_at']}
        for s in sessions
    ]


def delete_session(session_id):
    """删除会话及其关联的所有消息"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 先删除关联的消息
    cursor.execute('DELETE FROM messages WHERE session_id = ?', (session_id,))
    # 删除会话
    cursor.execute('DELETE FROM sessions WHERE id = ?', (session_id,))

    conn.commit()
    conn.close()


def rename_session(session_id, new_name):
    """重命名会话"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE sessions SET name = ? WHERE id = ?', (new_name, session_id))
    conn.commit()
    conn.close()


def create_report(report_id, session_id, sections):
    """保存报告到数据库"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO reports (id, session_id, knowledge_analysis, error_analysis,
                            improvement_suggestions, conversation_summary)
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


def get_report(report_id):
    """获取单个报告详情"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT knowledge_analysis, error_analysis, improvement_suggestions,
               conversation_summary, created_at
        FROM reports WHERE id = ?
    ''', (report_id,))
    report = cursor.fetchone()
    conn.close()
    return report


def get_all_reports():
    """获取所有报告列表，关联会话名称"""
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

    return [
        {
            'id': r['id'],
            'sessionId': r['session_id'],
            'createdAt': r['created_at'],
            'sessionName': r['name']
        }
        for r in reports
    ]


def delete_report(report_id):
    """删除指定报告"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM reports WHERE id = ?', (report_id,))
    conn.commit()
    conn.close()