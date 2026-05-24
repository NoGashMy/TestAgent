"""
本地文件处理模块 - LocalFileHandler 类封装本地资料文件的交互
"""

import os
import base64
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
    def encode_image_to_base64(image_path):
        """将单个图片文件编码为 base64 data URL 字符串"""
        try:
            with open(image_path, 'rb') as image_file:
                image_bytes = image_file.read()
                image_base64 = base64.b64encode(image_bytes).decode('utf-8')

                lower_path = image_path.lower()
                if lower_path.endswith('.png'):
                    mime_type = 'image/png'
                elif lower_path.endswith('.jpg') or lower_path.endswith('.jpeg'):
                    mime_type = 'image/jpeg'
                elif lower_path.endswith('.gif'):
                    mime_type = 'image/gif'
                else:
                    mime_type = 'image/jpeg'

                image_data = f"data:{mime_type};base64,{image_base64}"
                logger.info(f"图片编码成功: {image_path}, base64长度: {len(image_data)}")
                return image_data
        except Exception as e:
            logger.error(f"图片编码失败 {image_path}: {e}")
            return ""

    def get_session_images_base64(self, session_data):
        """
        获取会话中所有图片文件的 base64 编码字典。
        返回格式: {'answer_sheet': 'data:image/...', 'answer_info': 'data:image/...'}

        :param session_data: 数据库返回的会话文件信息
        :return: dict[str, str]  图片类型 -> base64 data URL
        """
        if not session_data:
            return {}

        result = {}
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif'}

        # 答题卡图片
        if session_data.get('answer_sheet_file'):
            sheet_path = config.UPLOAD_FOLDER / session_data['answer_sheet_file']
            if sheet_path.exists() and sheet_path.suffix.lower() in image_extensions:
                encoded = self.encode_image_to_base64(str(sheet_path))
                if encoded:
                    result['answer_sheet'] = encoded

        # 答题情况图片（仅当是文件名而非文本时）
        if session_data.get('answer_info') and session_data['answer_info'].startswith('answer_info_'):
            info_path = config.UPLOAD_FOLDER / session_data['answer_info']
            if info_path.exists() and info_path.suffix.lower() in image_extensions:
                encoded = self.encode_image_to_base64(str(info_path))
                if encoded:
                    result['answer_info'] = encoded

        logger.info(f"获取会话图片base64: {list(result.keys())}")
        return result

    @staticmethod
    def should_include_textbook(message):
        """通过关键词匹配判断是否需要检索教材"""
        keywords = ['教材', '教科书', '知识点']
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in keywords)

    def get_all_knowledge(self):
        """
        预读所有学科的教材文件，返回学科->教材文本的字典。
        遍历 SUBJECT_TEXTBOOKS 配置，读取每个文件并合并。

        :return: dict[str, str]  学科名称 -> 合并后的教材文本
        """
        result = {}
        for subject_name, textbook_files in config.SUBJECT_TEXTBOOKS.items():
            contents = []
            for textbook_file in textbook_files:
                textbook_path = config.KNOWLEDGE_DIR / textbook_file
                if textbook_path.exists():
                    content = self.read_text_file(str(textbook_path))
                    contents.append(content)
                    logger.info(f"加载教材文件: {textbook_path}, 字符数: {len(content)}")
                else:
                    logger.warning(f"教材文件不存在: {textbook_path}")
            if contents:
                result[subject_name] = "\n\n".join(contents)
                logger.info(f"学科'{subject_name}'教材加载完成，总字符数: {len(result[subject_name])}")
            else:
                logger.warning(f"学科'{subject_name}'无可用教材文件")
        return result

    def load_textbook_content(self, subject):
        """加载指定学科的教材内容并合并返回"""
        try:
            if subject == '全部':
                all_content = []
                for subject_name, textbook_files in config.SUBJECT_TEXTBOOKS.items():
                    for textbook_file in textbook_files:
                        textbook_path = config.KNOWLEDGE_DIR / textbook_file
                        if textbook_path.exists():
                            content = self.read_text_file(str(textbook_path))
                            all_content.append(f"=== {subject_name}教材内容 ===\n{content}")
                        else:
                            logger.warning(f"教材文件不存在: {textbook_path}")
                return "\n\n".join(all_content) if all_content else ""

            if subject in config.SUBJECT_TEXTBOOKS:
                textbook_contents = []
                for textbook_file in config.SUBJECT_TEXTBOOKS[subject]:
                    textbook_path = config.KNOWLEDGE_DIR / textbook_file
                    if textbook_path.exists():
                        content = self.read_text_file(str(textbook_path))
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