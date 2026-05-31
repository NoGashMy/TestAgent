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

    def save_file(self, file, file_type, counter=None):
        """保存上传文件到 uploads 目录，返回生成的文件名。
        
        :param file: 上传的文件对象
        :param file_type: 文件类型（paper/answer_sheet/answer_info）
        :param counter: 同批次序号（从 1 开始），用于同批次同名文件区分
        """
        if not file or file.filename == '':
            return None

        allowed_types = self.FILE_TYPE_CONFIG.get(file_type, [])
        for allowed_type in allowed_types:
            if self.allowed_file(file.filename, allowed_type):
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                safe_name = secure_filename(file.filename)
                
                # 从原始文件名提取扩展名（secure_filename 可能删除中文字符导致丢失扩展名）
                original_filename = file.filename
                if '.' in original_filename:
                    original_ext = original_filename.rsplit('.', 1)[1].lower()
                else:
                    original_ext = ''
                
                # 解析 safe_name 中的扩展名
                if '.' in safe_name:
                    name_part, ext_part = safe_name.rsplit('.', 1)
                else:
                    name_part, ext_part = safe_name, ''
                
                # 优先使用 safe_name 中的扩展名，如果丢失则用原始扩展名补充
                if not ext_part and original_ext:
                    ext_part = original_ext
                
                # 如果 safe_name 为空（中文全被删除），使用默认名称
                if not name_part:
                    name_part = 'file'
                
                # 同批次同类型多文件用数字序号区分：(1), (2), (3)
                if counter and counter > 1:
                    filename = f"{file_type}_{timestamp}_{name_part}({counter}).{ext_part}" if ext_part else f"{file_type}_{timestamp}_{name_part}({counter})"
                else:
                    filename = f"{file_type}_{timestamp}_{name_part}.{ext_part}" if ext_part else f"{file_type}_{timestamp}_{name_part}"
                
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

    def get_session_materials_content(self, session_id, session_data, session_files=None):
        """
        组装会话材料文本内容（试卷文本、答题情况文本）。
        同时支持旧 sessions 表单文件字段 + 新 session_files 多文件表。

        :param session_id: 会话 ID
        :param session_data: sessions 表查询结果（可能为 None）
        :param session_files: session_files 表多文件映射，如 {'paper': ['a.pdf', 'b.pdf'], 'answer_info': [...]}
        """
        if not session_data and not session_files:
            logger.warning(f"获取会话材料内容失败: 会话不存在 - {session_id}")
            return None

        # 将 sqlite3.Row 转为 dict 以支持 .get() 方法
        if session_data is not None:
            session_data = dict(session_data)

        materials_content = {
            'paper': '',
            'answer_sheet': '',
            'answer_info': ''
        }

        # ---- 收集所有需要读取文本的文件 ----
        # 1. 先处理旧的单文件字段（sessions 表 paper_file）
        if session_data and session_data.get('paper_file'):
            paper_path = config.UPLOAD_FOLDER / session_data['paper_file']
            self._append_text_from_file(paper_path, materials_content, 'paper')

        # 2. 处理旧的 answer_info 字段
        if session_data and session_data.get('answer_info'):
            if session_data['answer_info'].startswith('answer_info_'):
                info_path = config.UPLOAD_FOLDER / session_data['answer_info']
                self._append_text_from_file(info_path, materials_content, 'answer_info')
            else:
                materials_content['answer_info'] = session_data['answer_info']
                logger.info(f"答题情况为文本输入，字符数: {len(materials_content['answer_info'])}")

        # 3. 处理新的多文件表 session_files
        if session_files:
            for file_type, filenames in session_files.items():
                for fname in filenames:
                    filepath = config.UPLOAD_FOLDER / fname
                    self._append_text_from_file(filepath, materials_content, file_type)

        logger.info(
            f"成功获取会话材料内容: session_id={session_id}, "
            f"paper_exists={bool(materials_content['paper'])}, "
            f"answer_info_exists={bool(materials_content['answer_info'])}"
        )
        return materials_content

    def _append_text_from_file(self, filepath, materials_content, file_type):
        """
        根据文件路径读取文本内容并追加到 materials_content 对应类型中。

        :param filepath: Path 对象
        :param materials_content: 材料内容字典
        :param file_type: 材料类型（paper/answer_info/answer_sheet）
        """
        if not filepath.exists():
            logger.warning(f"文件不存在: {filepath}")
            return

        # 确保 file_type 在字典中有 key
        if file_type not in materials_content:
            materials_content[file_type] = ''

        suffix = filepath.suffix.lower()
        if suffix == '.pdf':
            text = self.extract_pdf_text(filepath)
            if text:
                materials_content[file_type] += ('\n\n---\n\n' if materials_content[file_type] else '') + text
        elif suffix == '.txt':
            text = self.read_text_file(str(filepath))
            if text:
                materials_content[file_type] += ('\n\n---\n\n' if materials_content[file_type] else '') + text
        else:
            logger.info(f"文件为图片/非文本格式，将在多模态中处理: {filepath}")

    def get_session_image_files(self, session_data, session_files=None):
        """
        获取会话中所有图片文件路径列表，供多模态分析使用。
        同时支持旧 sessions 表单文件字段 + 新 session_files 多文件表。

        :param session_data: sessions 表查询结果
        :param session_files: session_files 多文件映射
        """
        if not session_data and not session_files:
            return []

        # 将 sqlite3.Row 转为 dict 以支持 .get() 方法
        if session_data is not None:
            session_data = dict(session_data)

        image_files = []
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif'}

        # 旧的单文件字段
        if session_data:
            if session_data.get('answer_sheet_file'):
                self._add_image_if_exists(session_data['answer_sheet_file'], image_files, image_extensions)
            if session_data.get('answer_info') and session_data['answer_info'].startswith('answer_info_'):
                self._add_image_if_exists(session_data['answer_info'], image_files, image_extensions)

        # 新的多文件表
        if session_files:
            for file_type, filenames in session_files.items():
                for fname in filenames:
                    self._add_image_if_exists(fname, image_files, image_extensions)

        return image_files

    def _add_image_if_exists(self, filename, image_list, image_extensions):
        """如果文件存在且为图片格式，添加路径到列表"""
        filepath = config.UPLOAD_FOLDER / filename
        if filepath.exists() and filepath.suffix.lower() in image_extensions:
            image_list.append(str(filepath))
            logger.info(f"找到图片: {filepath}")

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

    def get_session_images_base64(self, session_data, session_files=None):
        """
        获取会话中所有图片文件的 base64 编码字典。
        支持旧 sessions 单文件字段 + 新 session_files 多文件表。
        返回格式: {'answer_sheet': 'data:image/...', 'answer_info': 'data:image/...',
                   'answer_sheet_1': 'data:image/...', ...}

        :param session_data: sessions 表查询结果
        :param session_files: session_files 多文件映射
        :return: dict[str, str]  key -> base64 data URL
        """
        if not session_data and not session_files:
            return {}

        # 将 sqlite3.Row 转为 dict 以支持 .get() 方法
        if session_data is not None:
            session_data = dict(session_data)

        result = {}
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif'}

        # 旧字段：答题卡单图片
        if session_data and session_data.get('answer_sheet_file'):
            self._add_image_base64_if_matches(
                session_data['answer_sheet_file'], 'answer_sheet', result, image_extensions
            )

        # 旧字段：答题情况图片
        if session_data and session_data.get('answer_info') and session_data['answer_info'].startswith('answer_info_'):
            self._add_image_base64_if_matches(
                session_data['answer_info'], 'answer_info', result, image_extensions
            )

        # 新多文件表：遍历所有文件
        if session_files:
            for file_type, filenames in session_files.items():
                for idx, fname in enumerate(filenames):
                    key = file_type if len(filenames) == 1 else f"{file_type}_{idx}"
                    self._add_image_base64_if_matches(fname, key, result, image_extensions)

        logger.info(f"获取会话图片base64: {list(result.keys())}")
        return result

    def _add_image_base64_if_matches(self, filename, key, result_dict, image_extensions):
        """如果文件是图片格式，编码并加入字典"""
        filepath = config.UPLOAD_FOLDER / filename
        if filepath.exists() and filepath.suffix.lower() in image_extensions:
            encoded = self.encode_image_to_base64(str(filepath))
            if encoded:
                result_dict[key] = encoded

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