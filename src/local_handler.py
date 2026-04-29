"""
本地文件处理模块 - LocalFileHandler 类封装本地资料文件的交互
"""

import os
import logging
from datetime import datetime
from pathlib import Path
from werkzeug.utils import secure_filename
from config import config

logger = logging.getLogger('test_agent')


class LocalFileHandler:
    """本地文件交互统一封装：上传保存、PDF/文本提取、图片收集、教材加载"""

    FILE_TYPE_CONFIG = {
        'paper': ['documents', 'images'],
        'answer_sheet': ['images'],
        'answer_info': ['images', 'text']
    }

    @staticmethod
    def allowed_file(filename, file_type='images'):
        """检查文件扩展名是否在允许列表中"""
        if '.' not in filename:
            return False
        ext = filename.rsplit('.', 1)[1].lower()
        return ext in config.ALLOWED_EXTENSIONS.get(file_type, set())

    def save_file(self, file, file_type):
        """保存上传文件到 uploads 目录，返回生成的文件名"""
        if not file or file.filename == '':
            return None

        allowed_types = self.FILE_TYPE_CONFIG.get(file_type, [])
        for allowed_type in allowed_types:
            if self.allowed_file(file.filename, allowed_type):
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = secure_filename(f"{file_type}_{timestamp}_{file.filename}")
                filepath = config.UPLOAD_FOLDER / filename
                file.save(filepath)
                return filename

        return None

    @staticmethod
    def extract_pdf_text(filepath):
        """提取 PDF 文件文本内容"""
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

    @staticmethod
    def read_text_file(filepath):
        """读取文本文件的全部内容"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
                logger.info(f"文本文件读取成功: {filepath}, 字符数: {len(content)}")
                return content
        except Exception as e:
            logger.error(f"文本文件读取失败: {e}")
            return ""

    def get_session_materials_content(self, session_id, session_data):
        """组装会话材料文本内容（试卷文本、答题情况文本）"""
        if not session_data:
            logger.warning(f"获取会话材料内容失败: 会话不存在 - {session_id}")
            return None

        materials_content = {
            'paper': '',
            'answer_sheet': '',
            'answer_info': ''
        }

        if session_data['paper_file']:
            paper_path = config.UPLOAD_FOLDER / session_data['paper_file']
            if paper_path.exists():
                suffix = paper_path.suffix.lower()
                if suffix == '.pdf':
                    materials_content['paper'] = self.extract_pdf_text(paper_path)
                elif suffix == '.txt':
                    materials_content['paper'] = self.read_text_file(paper_path)
                else:
                    logger.info(f"试卷文件为图片格式，将在多模态中处理: {paper_path}")
            else:
                logger.warning(f"试卷文件不存在: {paper_path}")

        if session_data['answer_info']:
            if session_data['answer_info'].startswith('answer_info_'):
                info_path = config.UPLOAD_FOLDER / session_data['answer_info']
                if info_path.exists():
                    if info_path.suffix.lower() == '.txt':
                        materials_content['answer_info'] = self.read_text_file(info_path)
                    else:
                        logger.info(f"答题情况文件为图片格式，将在多模态中处理: {info_path}")
                else:
                    logger.warning(f"答题情况文件不存在: {info_path}")
            else:
                materials_content['answer_info'] = session_data['answer_info']
                logger.info(f"答题情况为文本输入，字符数: {len(materials_content['answer_info'])}")

        logger.info(
            f"成功获取会话材料内容: session_id={session_id}, "
            f"paper_exists={bool(materials_content['paper'])}, "
            f"answer_info_exists={bool(materials_content['answer_info'])}"
        )
        return materials_content

    def get_session_image_files(self, session_data):
        """获取会话中所有图片文件路径列表，供多模态分析使用"""
        if not session_data:
            return []

        image_files = []
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif'}

        if session_data['answer_sheet_file']:
            sheet_path = config.UPLOAD_FOLDER / session_data['answer_sheet_file']
            if sheet_path.exists() and sheet_path.suffix.lower() in image_extensions:
                image_files.append(str(sheet_path))
                logger.info(f"找到答题卡图片: {sheet_path}")

        if session_data['answer_info'] and session_data['answer_info'].startswith('answer_info_'):
            info_path = config.UPLOAD_FOLDER / session_data['answer_info']
            if info_path.exists() and info_path.suffix.lower() in image_extensions:
                image_files.append(str(info_path))
                logger.info(f"找到答题情况图片: {info_path}")

        return image_files

    @staticmethod
    def should_include_textbook(message):
        """通过关键词匹配判断是否需要检索教材"""
        keywords = ['教材', '教科书', '知识点']
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in keywords)

    def load_textbook_content(self, subject):
        """加载指定学科的教材内容并合并返回"""
        try:
            if subject == '全部':
                all_content = []
                for subject_name, textbook_files in config.SUBJECT_TEXTBOOKS.items():
                    for textbook_file in textbook_files:
                        textbook_path = config.KNOWLEDGE_DIR / textbook_file
                        if textbook_path.exists():
                            content = self.read_text_file(textbook_path)
                            all_content.append(f"=== {subject_name}教材内容 ===\n{content}")
                        else:
                            logger.warning(f"教材文件不存在: {textbook_path}")
                return "\n\n".join(all_content) if all_content else ""

            if subject in config.SUBJECT_TEXTBOOKS:
                textbook_contents = []
                for textbook_file in config.SUBJECT_TEXTBOOKS[subject]:
                    textbook_path = config.KNOWLEDGE_DIR / textbook_file
                    if textbook_path.exists():
                        content = self.read_text_file(textbook_path)
                        textbook_contents.append(content)
                        logger.info(f"加载教材文件: {textbook_path}, 字符数: {len(content)}")
                    else:
                        logger.warning(f"教材文件不存在: {textbook_path}")
                return "\n\n".join(textbook_contents) if textbook_contents else ""

            logger.warning(f"未知学科: {subject}")
            return ""
        except Exception as e:
            logger.error(f"加载教材内容失败: {e}")
            return ""