"""
本地文件处理模块 - 负责上传文件保存、PDF/文本提取、图片收集、教材知识库加载
"""

import os
import logging
from datetime import datetime
from pathlib import Path
from werkzeug.utils import secure_filename
from config import config

logger = logging.getLogger('test_agent')

# 文件类型映射（原在 app.py 顶部的全局常量）
FILE_TYPE_CONFIG = {
    'paper': ['documents', 'images'],
    'answer_sheet': ['images'],
    'answer_info': ['images', 'text']
}


def allowed_file(filename, file_type='images'):
    """检查文件扩展名是否允许"""
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in config.ALLOWED_EXTENSIONS.get(file_type, set())


def save_file(file, file_type):
    """保存上传的文件到 uploads 目录，返回保存后的文件名"""
    if not file or file.filename == '':
        return None

    allowed_types = FILE_TYPE_CONFIG.get(file_type, [])

    for allowed_type in allowed_types:
        if allowed_file(file.filename, allowed_type):
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = secure_filename(f"{file_type}_{timestamp}_{file.filename}")
            filepath = config.UPLOAD_FOLDER / filename
            file.save(filepath)
            return filename

    return None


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


def get_session_materials_content(session_id, session_data):
    """获取会话材料的文本内容（试卷文本、答题情况文本）
    
    session_data: database.get_session_files_info() 返回的 Row 对象
    """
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
            materials_content['answer_info'] = session_data['answer_info']
            logger.info(f"答题情况为文本输入，字符数: {len(materials_content['answer_info'])}")

    logger.info(
        f"成功获取会话材料内容: session_id={session_id}, "
        f"paper_exists={bool(materials_content['paper'])}, "
        f"answer_info_exists={bool(materials_content['answer_info'])}"
    )
    return materials_content


def get_session_image_files(session_data):
    """获取会话中的图片文件路径列表（用于多模态分析）
    
    session_data: database.get_session_files_info() 返回的 Row 对象
    """
    if not session_data:
        return []

    image_files = []

    # 检查答题卡图片
    if session_data['answer_sheet_file']:
        answer_sheet_path = config.UPLOAD_FOLDER / session_data['answer_sheet_file']
        if answer_sheet_path.exists() and answer_sheet_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
            image_files.append(str(answer_sheet_path))
            logger.info(f"找到答题卡图片: {answer_sheet_path}")

    # 检查答题情况图片
    if session_data['answer_info'] and session_data['answer_info'].startswith('answer_info_'):
        answer_info_path = config.UPLOAD_FOLDER / session_data['answer_info']
        if answer_info_path.exists() and answer_info_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
            image_files.append(str(answer_info_path))
            logger.info(f"找到答题情况图片: {answer_info_path}")

    return image_files


def should_include_textbook(message):
    """判断是否需要检索教材内容（基于关键词检测）"""
    keywords = ['教材', '教科书', '知识点']
    message_lower = message.lower()
    return any(keyword in message_lower for keyword in keywords)


def load_textbook_content(subject):
    """加载指定学科的教材内容，返回合并后的文本"""
    try:
        if subject == '全部':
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