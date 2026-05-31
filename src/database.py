"""
数据库操作模块 - DatabaseManager 类封装所有SQLite数据库CRUD操作
"""

import sqlite3
import logging
from config import config

logger = logging.getLogger('test_agent')


class DatabaseManager:
    """SQLite 数据库操作的统一封装"""

    def __init__(self, db_path=None):
        self._db_path = db_path or config.DATABASE_PATH

    def _get_connection(self):
        """获取数据库连接，设置 row_factory"""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """初始化数据库，创建 sessions、messages、reports、session_files 四张表"""
        conn = self._get_connection()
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

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS session_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                file_type TEXT NOT NULL,
                filename TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
            )
        ''')

        conn.commit()
        conn.close()

    @staticmethod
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

    def create_session(self, session_id, name, subject, paper_filename,
                       answer_sheet_filename, answer_info_value):
        """创建新会话记录，并插入初始AI欢迎消息"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO sessions (id, name, subject, paper_file, answer_sheet_file, answer_info)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            session_id, name, subject,
            paper_filename, answer_sheet_filename, answer_info_value
        ))

        cursor.execute(
            'INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)',
            (session_id, 'assistant', self.init_ai_message())
        )

        conn.commit()
        conn.close()

    def session_exists(self, session_id):
        """检查指定会话是否存在"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM sessions WHERE id = ?', (session_id,))
        result = cursor.fetchone()
        conn.close()
        return result is not None

    def get_session_subject(self, session_id):
        """获取会话学科信息，默认为'全部'"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT subject FROM sessions WHERE id = ?', (session_id,))
            result = cursor.fetchone()
            conn.close()
            if result and result['subject']:
                return result['subject']
            logger.info(f"会话{session_id}未设置学科，使用默认值'全部'")
            return '全部'
        except Exception as e:
            logger.error(f"获取会话学科失败: {e}")
            return '全部'

    def get_session_files_info(self, session_id):
        """获取会话中存储的文件名信息"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT paper_file, answer_sheet_file, answer_info FROM sessions WHERE id = ?',
            (session_id,)
        )
        result = cursor.fetchone()
        conn.close()
        return result

    def add_message(self, session_id, role, content):
        """添加一条消息到指定会话"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)',
            (session_id, role, content)
        )
        conn.commit()
        conn.close()

    def get_messages(self, session_id):
        """获取指定会话的所有消息，按时间排序"""
        conn = self._get_connection()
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

    def get_recent_messages(self, session_id, limit=10):
        """获取指定会话的最近 N 条消息"""
        conn = self._get_connection()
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

    def get_all_sessions(self):
        """获取所有会话列表，按创建时间降序"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, created_at FROM sessions ORDER BY created_at DESC LIMIT 20')
        sessions = cursor.fetchall()
        conn.close()
        return [
            {'id': s['id'], 'name': s['name'], 'createdAt': s['created_at']}
            for s in sessions
        ]

    def delete_session(self, session_id):
        """删除会话及其关联的所有消息"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM messages WHERE session_id = ?', (session_id,))
        cursor.execute('DELETE FROM sessions WHERE id = ?', (session_id,))
        conn.commit()
        conn.close()

    def rename_session(self, session_id, new_name):
        """重命名指定会话"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE sessions SET name = ? WHERE id = ?', (new_name, session_id))
        conn.commit()
        conn.close()

    def create_report(self, report_id, session_id, sections):
        """保存结构化报告到数据库"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO reports (id, session_id, knowledge_analysis, error_analysis,
                                improvement_suggestions, conversation_summary)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            report_id, session_id,
            sections['knowledge_analysis'], sections['error_analysis'],
            sections['improvement_suggestions'], sections['conversation_summary']
        ))
        conn.commit()
        conn.close()

    def get_report(self, report_id):
        """获取单个报告详情，关联会话获取学科"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT r.knowledge_analysis, r.error_analysis, r.improvement_suggestions, '
            'r.conversation_summary, r.created_at, s.subject '
            'FROM reports r '
            'JOIN sessions s ON r.session_id = s.id '
            'WHERE r.id = ?',
            (report_id,)
        )
        report = cursor.fetchone()
        conn.close()
        return report

    def get_all_reports(self):
        """获取所有报告列表，关联会话名称和学科"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT r.id, r.session_id, r.created_at, s.name, s.subject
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
                'sessionName': r['name'],
                'subject': r['subject'] or '全部'
            }
            for r in reports
        ]

    def delete_report(self, report_id):
        """删除指定报告"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM reports WHERE id = ?', (report_id,))
        conn.commit()
        conn.close()

    # ======================== 多文件支持方法 ========================

    def add_session_files(self, session_id, files_map):
        """
        批量插入会话的多文件记录。

        :param session_id: 会话 ID
        :param files_map: 文件类型到文件名列表的映射，如 {'paper': ['a.pdf'], 'answer_sheet': ['b.jpg']}
        """
        if not files_map:
            return
        conn = self._get_connection()
        cursor = conn.cursor()
        for file_type, filenames in files_map.items():
            for fname in filenames:
                cursor.execute(
                    'INSERT INTO session_files (session_id, file_type, filename) VALUES (?, ?, ?)',
                    (session_id, file_type, fname)
                )
        conn.commit()
        conn.close()

    def get_session_files(self, session_id):
        """
        获取会话所有多文件记录，按文件类型分组返回。

        :return: 文件类型 -> 文件名列表 的字典
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT file_type, filename FROM session_files WHERE session_id = ?',
            (session_id,)
        )
        rows = cursor.fetchall()
        conn.close()
        result = {}
        for row in rows:
            result.setdefault(row['file_type'], []).append(row['filename'])
        return result

